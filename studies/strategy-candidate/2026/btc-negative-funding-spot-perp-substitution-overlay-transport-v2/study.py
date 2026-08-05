from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import io
import json
import os
import platform
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, getcontext
from pathlib import Path, PurePosixPath
from typing import Any, Iterable, Iterator, Sequence


getcontext().prec = 80
getcontext().rounding = ROUND_HALF_EVEN

HERE = Path(__file__).resolve().parent
CHECKPOINT_PATH = HERE / "checkpoint.json"
SEAL_PATH = HERE / "seal.json"
EVIDENCE_PATH = HERE / "evidence"
SOURCE_MANIFEST_PATH = EVIDENCE_PATH / "source_manifest.json"
PREFLIGHT_PATH = EVIDENCE_PATH / "preflight.json"
LOCK_PATH = EVIDENCE_PATH / "pre_result_lock.json"
ANALYSIS_PATH = EVIDENCE_PATH / "analysis.json"
REPLAY_PATH = EVIDENCE_PATH / "replay.json"
GATE_PATH = EVIDENCE_PATH / "gate_decision.json"
DEFAULT_DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-negative-funding-spot-perp-substitution-overlay-transport-v2/2026-07-24-v1-monthly-terminal"

UTC = timezone.utc
HOUR = timedelta(hours=1)
BASE_URL = "https://data.binance.vision/data"
SYMBOL = "BTCUSDT"
INTERVAL = "1h"
FIRST_MONTH = "2021-01"
LAST_MONTH = "2026-06"
FULL_START = datetime(2021, 1, 1, 1, tzinfo=UTC)
FULL_END = datetime(2026, 6, 30, 17, tzinfo=UTC)
FINAL_FUNDING_KEY = datetime(2026, 6, 30, 16, tzinfo=UTC)
SEMANTIC_FILES = ("README.md", "sources.md", "preregistration.md", "study.py")
EXPECTED_CHECKPOINT_SEMANTIC_DIGEST = (
    "2c981adb54fd4ce60d8fdec89ed1ad37284d2bced4ac7cf6c81116efe0db4b4a"
)
USER_AGENT = "Halpha-research/1.0"
OFFICIAL_GET_THROTTLE_SECONDS = 0.5
HEX64 = re.compile(r"^[0-9a-f]{64}$")
UTC_HOUR_TEXT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:00:00Z$")
ZERO = Decimal("0")
ONE = Decimal("1")
MINIMUM_LOW_RATIO = Decimal("0.75")
ROOT_TOLERANCE = Decimal("1e-60")

PERIOD_TEXT = {
    "full": ("2021-01-01T01:00:00Z", "2026-06-30T17:00:00Z"),
    "development_context": (
        "2021-01-01T01:00:00Z",
        "2024-01-01T01:00:00Z",
    ),
    "evaluation_context": (
        "2024-01-01T01:00:00Z",
        "2026-01-01T01:00:00Z",
    ),
    "recent_context": (
        "2026-01-01T01:00:00Z",
        "2026-06-30T17:00:00Z",
    ),
}

ECONOMIC_GATE_NAMES = (
    "full_base_strictly_above_bh",
    "full_stress_strictly_above_bh",
    "full_stress_relative_min_inclusive",
    "full_base_hourly_mdd_not_worse",
    "full_stress_hourly_mdd_not_worse",
    "development_stress_relative_strictly_positive",
    "evaluation_stress_relative_strictly_positive",
    "recent_base_relative_nonnegative",
    "full_stress_episode_increment_median_strictly_positive",
    "full_stress_positive_episode_fraction_min_inclusive",
)


class StudyError(RuntimeError):
    pass


class SourceContractError(StudyError):
    def __init__(self, message: str, report: dict[str, Any]):
        super().__init__(message)
        self.report = report


class LedgerPrerequisiteError(StudyError):
    def __init__(self, message: str, report: dict[str, Any]):
        super().__init__(message)
        self.report = report


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def canonical_bytes(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest_object(value: object) -> str:
    return digest_bytes(canonical_bytes(value))


def digest_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def without_digest(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if key != "canonical_digest"}


def checkpoint_semantics(value: dict[str, Any]) -> dict[str, Any]:
    return {
        key: item
        for key, item in value.items()
        if key not in {"status", "sealed_at_utc", "canonical_digest"}
    }


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for key, value in pairs:
        if key in output:
            raise StudyError(f"DUPLICATE_JSON_KEY:{key}")
        output[key] = value
    return output


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink():
        raise StudyError(f"REGULAR_JSON_FILE_REQUIRED:{path}")
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle, object_pairs_hook=unique_object)
    if not isinstance(value, dict):
        raise StudyError(f"JSON_OBJECT_REQUIRED:{path}")
    return value


def verify_artifact(value: dict[str, Any], label: str) -> None:
    if value.get("canonical_digest") != digest_object(without_digest(value)):
        raise StudyError(f"CANONICAL_DIGEST_MISMATCH:{label}")


def atomic_write_bytes(path: Path, raw: bytes, *, replace: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not replace:
        raise StudyError(f"IMMUTABLE_ARTIFACT_EXISTS:{path}")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists() and not replace:
            raise StudyError(f"IMMUTABLE_ARTIFACT_EXISTS:{path}")
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def atomic_write_json(
    path: Path, value: dict[str, Any], *, replace: bool = False
) -> dict[str, Any]:
    payload = dict(value)
    payload["canonical_digest"] = digest_object(without_digest(payload))
    raw = (
        json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    atomic_write_bytes(path, raw, replace=replace)
    return payload


def environment_identity() -> dict[str, str]:
    return {
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "python_executable_name": Path(sys.executable).name,
        "platform": platform.platform(),
        "decimal_precision": str(getcontext().prec),
        "decimal_rounding": getcontext().rounding,
    }


def decimal_text(value: Decimal) -> str:
    if not value.is_finite():
        raise StudyError("NONFINITE_DECIMAL")
    if value == ZERO:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def decimal_value(
    raw: object,
    label: str,
    *,
    positive: bool = False,
    nonnegative: bool = False,
) -> Decimal:
    if not isinstance(raw, str):
        raise StudyError(f"DECIMAL_STRING_REQUIRED:{label}")
    try:
        value = Decimal(raw)
    except InvalidOperation as error:
        raise StudyError(f"INVALID_DECIMAL:{label}") from error
    if not value.is_finite():
        raise StudyError(f"NONFINITE_DECIMAL:{label}")
    if positive and value <= ZERO:
        raise StudyError(f"POSITIVE_DECIMAL_REQUIRED:{label}")
    if nonnegative and value < ZERO:
        raise StudyError(f"NONNEGATIVE_DECIMAL_REQUIRED:{label}")
    return value


def require_finite(value: Decimal, label: str) -> Decimal:
    if not value.is_finite():
        raise LedgerPrerequisiteError(
            f"non-finite ledger value: {label}",
            {"label": label, "value": str(value)},
        )
    return value


def require_positive(value: Decimal, label: str) -> Decimal:
    require_finite(value, label)
    if value <= ZERO:
        raise LedgerPrerequisiteError(
            f"non-positive ledger value: {label}",
            {"label": label, "value": decimal_text(value)},
        )
    return value


def require_nonnegative(value: Decimal, label: str) -> Decimal:
    require_finite(value, label)
    if value < ZERO:
        raise LedgerPrerequisiteError(
            f"negative ledger cost: {label}",
            {"label": label, "value": decimal_text(value)},
        )
    return value


def strict_utc_hour(raw: str) -> datetime:
    if UTC_HOUR_TEXT.fullmatch(raw) is None:
        raise StudyError(f"STRICT_UTC_HOUR_REQUIRED:{raw}")
    parsed = datetime.fromisoformat(raw[:-1] + "+00:00")
    if parsed.tzinfo != UTC or parsed.microsecond:
        raise StudyError(f"EXACT_UTC_HOUR_REQUIRED:{raw}")
    return parsed


def strict_utc_instant(raw: str) -> datetime:
    if not isinstance(raw, str) or not raw.endswith("Z"):
        raise StudyError(f"STRICT_UTC_INSTANT_REQUIRED:{raw}")
    try:
        parsed = datetime.fromisoformat(raw[:-1] + "+00:00")
    except ValueError as error:
        raise StudyError(f"STRICT_UTC_INSTANT_REQUIRED:{raw}") from error
    if parsed.tzinfo != UTC:
        raise StudyError(f"STRICT_UTC_INSTANT_REQUIRED:{raw}")
    return parsed


def hour_grid(start: datetime, end: datetime) -> tuple[datetime, ...]:
    if (
        start.tzinfo != UTC
        or end.tzinfo != UTC
        or start.minute
        or start.second
        or start.microsecond
        or end.minute
        or end.second
        or end.microsecond
        or end < start
    ):
        raise StudyError("INVALID_HOUR_GRID_BOUNDARY")
    count = int((end - start) / HOUR)
    return tuple(start + index * HOUR for index in range(count + 1))


def month_range(first: str, last: str) -> tuple[str, ...]:
    first_date = date.fromisoformat(f"{first}-01")
    last_date = date.fromisoformat(f"{last}-01")
    if last_date < first_date:
        raise StudyError("INVALID_MONTH_RANGE")
    values: list[str] = []
    cursor = first_date
    while cursor <= last_date:
        values.append(cursor.strftime("%Y-%m"))
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(values)


MONTHS = month_range(FIRST_MONTH, LAST_MONTH)
PERIODS = {
    name: (strict_utc_hour(bounds[0]), strict_utc_hour(bounds[1]))
    for name, bounds in PERIOD_TEXT.items()
}


@dataclass(frozen=True)
class SourceSpec:
    kind: str
    remote_category: str
    filename_label: str

    def archive_name(self, period: str) -> str:
        if self.filename_label == "kline":
            return f"{SYMBOL}-{INTERVAL}-{period}.zip"
        return f"{SYMBOL}-fundingRate-{period}.zip"

    def remote_directory(self, cadence: str) -> str:
        if self.kind == "spot":
            return f"spot/{cadence}/klines/{SYMBOL}/{INTERVAL}"
        if self.kind == "contract":
            return f"futures/um/{cadence}/klines/{SYMBOL}/{INTERVAL}"
        if self.kind == "mark":
            return f"futures/um/{cadence}/markPriceKlines/{SYMBOL}/{INTERVAL}"
        if self.kind == "funding":
            return f"futures/um/{cadence}/fundingRate/{SYMBOL}"
        raise StudyError(f"UNKNOWN_SOURCE_KIND:{self.kind}")


SOURCE_SPECS = (
    SourceSpec("spot", "spot_klines", "kline"),
    SourceSpec("contract", "usdm_contract_klines", "kline"),
    SourceSpec("mark", "usdm_mark_price_klines", "kline"),
    SourceSpec("funding", "usdm_funding_rate", "funding"),
)
SOURCE_BY_KIND = {item.kind: item for item in SOURCE_SPECS}


def expected_source_objects() -> tuple[dict[str, str], ...]:
    objects: list[dict[str, str]] = []
    for spec in SOURCE_SPECS:
        cadence = "monthly"
        for period in MONTHS:
            archive_name = spec.archive_name(period)
            remote = f"{spec.remote_directory(cadence)}/{archive_name}"
            relative = f"raw/{spec.kind}/{cadence}/{archive_name}"
            objects.append(
                {
                    "kind": spec.kind,
                    "remote_category": spec.remote_category,
                    "cadence": cadence,
                    "period": period,
                    "archive_name": archive_name,
                    "relative_path": relative,
                    "archive_url": f"{BASE_URL}/{remote}",
                    "checksum_relative_path": f"{relative}.CHECKSUM",
                    "checksum_url": f"{BASE_URL}/{remote}.CHECKSUM",
                }
            )
    return tuple(
        sorted(
            objects,
            key=lambda item: (
                item["kind"],
                item["cadence"],
                item["period"],
            ),
        )
    )


EXPECTED_SOURCE_OBJECTS = expected_source_objects()
EXPECTED_OBJECT_BY_RELATIVE = {
    item["relative_path"]: item for item in EXPECTED_SOURCE_OBJECTS
}
EXPECTED_SOURCE_CONTRACT_DIGEST = digest_object(EXPECTED_SOURCE_OBJECTS)


def expected_object_for_key(kind: str, key: datetime) -> str:
    if kind not in SOURCE_BY_KIND:
        raise StudyError(f"UNKNOWN_SOURCE_KIND:{kind}")
    if not FULL_START.date() <= key.date() <= FULL_END.date():
        raise StudyError(f"KEY_OUTSIDE_SOURCE_CONTRACT:{kind}:{key.isoformat()}")
    cadence = "monthly"
    period = key.strftime("%Y-%m")
    spec = SOURCE_BY_KIND[kind]
    return f"raw/{kind}/{cadence}/{spec.archive_name(period)}"


def expected_price_keys(kind: str) -> dict[datetime, str]:
    return {
        key: expected_object_for_key(kind, key)
        for key in hour_grid(FULL_START, FULL_END)
    }


def expected_price_binding_digest() -> str:
    rows = [
        {
            "kind": kind,
            "utc_key": key.isoformat().replace("+00:00", "Z"),
            "source_object": source,
        }
        for kind in ("spot", "contract", "mark")
        for key, source in expected_price_keys(kind).items()
    ]
    return digest_object(rows)


def validate_https_url(url: str) -> None:
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "data.binance.vision"
        or parsed.port is not None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or not parsed.path.startswith("/data/")
    ):
        raise StudyError(f"UNSAFE_SOURCE_URL:{url}")


def validate_checkpoint(checkpoint: dict[str, Any], *, draft: bool | None) -> None:
    semantic_digest = digest_object(checkpoint_semantics(checkpoint))
    if semantic_digest != EXPECTED_CHECKPOINT_SEMANTIC_DIGEST:
        raise StudyError(f"CHECKPOINT_SEMANTIC_DIGEST_MISMATCH:{semantic_digest}")
    if draft is True:
        if checkpoint.get("status") != (
            "DESIGN_DRAFT_BEFORE_CODE_SEAL_SOURCE_PREFLIGHT_OR_OUTCOME"
        ):
            raise StudyError("CHECKPOINT_NOT_DRAFT")
        if "sealed_at_utc" in checkpoint or "canonical_digest" in checkpoint:
            raise StudyError("DRAFT_CHECKPOINT_HAS_SEAL_FIELDS")
    elif draft is False:
        if checkpoint.get("status") != (
            "SEALED_BEFORE_SOURCE_PREFLIGHT_OR_OUTCOME_READ"
        ):
            raise StudyError("CHECKPOINT_NOT_SEALED")
        sealed_at = checkpoint.get("sealed_at_utc")
        if not isinstance(sealed_at, str):
            raise StudyError("SEALED_TIME_MISSING")
        strict_utc_instant(sealed_at)
        if checkpoint.get("canonical_digest") != digest_object(
            without_digest(checkpoint)
        ):
            raise StudyError("CHECKPOINT_CANONICAL_DIGEST_MISMATCH")

    if checkpoint.get("research_type") != "STRATEGY_CANDIDATE":
        raise StudyError("RESEARCH_TYPE_CHANGED")
    if checkpoint.get("mechanism_family_id") != (
        "BTC_NEGATIVE_FUNDING_SUBSTITUTION_CARRY_2026"
    ):
        raise StudyError("MECHANISM_FAMILY_CHANGED")
    if checkpoint.get("candidate_id") != (
        "BTC_NEGATIVE_FUNDING_SPOT_PERP_SUBSTITUTION_TRANSPORT_V2_2026"
    ):
        raise StudyError("CANDIDATE_ID_CHANGED")
    if checkpoint.get("baseline_commit") != (
        "60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92"
    ):
        raise StudyError("BASELINE_COMMIT_CHANGED")
    if checkpoint.get("product_effects") != "NONE":
        raise StudyError("PRODUCT_EFFECT_CHANGED")
    if checkpoint.get("economic_gate_count") != len(ECONOMIC_GATE_NAMES):
        raise StudyError("ECONOMIC_GATE_COUNT_CHANGED")

    periods = checkpoint.get("periods")
    if not isinstance(periods, dict):
        raise StudyError("PERIOD_CONTRACT_MISSING")
    for name, bounds in PERIOD_TEXT.items():
        if periods.get(name) != list(bounds):
            raise StudyError(f"PERIOD_CONTRACT_CHANGED:{name}")

    source = checkpoint.get("source_contract")
    if not isinstance(source, dict) or source.get("root") != BASE_URL:
        raise StudyError("SOURCE_ROOT_CHANGED")
    if source.get("months") != f"{FIRST_MONTH}..{LAST_MONTH}":
        raise StudyError("SOURCE_MONTHS_CHANGED")
    if source.get("terminal") != (
        "2026-06-30T17:00:00Z, one hour after the final "
        "2026-06-30T16:00:00Z monthly funding settlement"
    ):
        raise StudyError("SOURCE_TERMINAL_CHANGED")
    if source.get("zip_count") != 264 or source.get("checksum_count") != 264:
        raise StudyError("SOURCE_OBJECT_COUNTS_CHANGED")
    if checkpoint.get("costs_per_order") != {
        "base": 0.0016,
        "stress": 0.0026,
    }:
        raise StudyError("COST_CONTRACT_CHANGED")
    if len(EXPECTED_SOURCE_OBJECTS) != 264:
        raise StudyError("EXPECTED_ARCHIVE_COUNT_CHANGED")
    if len(EXPECTED_OBJECT_BY_RELATIVE) != len(EXPECTED_SOURCE_OBJECTS):
        raise StudyError("DUPLICATE_EXPECTED_SOURCE_OBJECT")
    for item in EXPECTED_SOURCE_OBJECTS:
        validate_https_url(item["archive_url"])
        validate_https_url(item["checksum_url"])


def semantic_identity(checkpoint: dict[str, Any]) -> dict[str, Any]:
    semantic_files: dict[str, str] = {}
    for name in SEMANTIC_FILES:
        path = HERE / name
        if not path.is_file() or path.is_symlink():
            raise StudyError(f"SEMANTIC_FILE_REQUIRED:{name}")
        semantic_files[name] = digest_path(path)
    payload = {
        "checkpoint_semantic_digest": digest_object(checkpoint_semantics(checkpoint)),
        "semantic_file_sha256": semantic_files,
    }
    return {**payload, "semantic_digest": digest_object(payload)}


def reject_preseal_pollution() -> None:
    allowed = {CHECKPOINT_PATH.name, *SEMANTIC_FILES}
    entries = list(HERE.iterdir())
    names = {entry.name for entry in entries}
    if names != allowed:
        raise StudyError(f"PRESEAL_FILE_SET_CHANGED:{sorted(names - allowed)}")
    if any(not entry.is_file() or entry.is_symlink() for entry in entries):
        raise StudyError("PRESEAL_NONREGULAR_ENTRY")


def command_seal(_: argparse.Namespace) -> None:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint(checkpoint, draft=True)
    reject_preseal_pollution()
    identity = semantic_identity(checkpoint)
    sealed = dict(checkpoint)
    sealed["status"] = "SEALED_BEFORE_SOURCE_PREFLIGHT_OR_OUTCOME_READ"
    sealed["sealed_at_utc"] = utc_now()
    sealed["canonical_digest"] = digest_object(without_digest(sealed))
    raw = (
        json.dumps(
            sealed,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    atomic_write_bytes(CHECKPOINT_PATH, raw, replace=True)
    atomic_write_json(
        SEAL_PATH,
        {
            "artifact": "semantic_seal",
            "sealed_at_utc": sealed["sealed_at_utc"],
            "checkpoint_sha256": digest_bytes(raw),
            "checkpoint_canonical_digest": sealed["canonical_digest"],
            **identity,
            "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
            "expected_price_binding_digest": (expected_price_binding_digest()),
            "environment": environment_identity(),
            "source_preflight_or_outcome_read_before_seal": False,
        },
    )
    print("SEALED_BEFORE_SOURCE_PREFLIGHT_OR_OUTCOME_READ")


def verify_seal() -> tuple[dict[str, Any], dict[str, Any]]:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint(checkpoint, draft=False)
    seal = read_json(SEAL_PATH)
    verify_artifact(seal, "seal")
    if seal.get("artifact") != "semantic_seal":
        raise StudyError("SEAL_ARTIFACT_CHANGED")
    if seal.get("checkpoint_sha256") != digest_path(CHECKPOINT_PATH):
        raise StudyError("SEALED_CHECKPOINT_FILE_CHANGED")
    if seal.get("checkpoint_canonical_digest") != checkpoint.get("canonical_digest"):
        raise StudyError("SEALED_CHECKPOINT_CANONICAL_CHANGED")
    identity = semantic_identity(checkpoint)
    for key, value in identity.items():
        if seal.get(key) != value:
            raise StudyError(f"SEALED_SEMANTICS_CHANGED:{key}")
    if seal.get("source_contract_digest") != (EXPECTED_SOURCE_CONTRACT_DIGEST):
        raise StudyError("SEALED_SOURCE_CONTRACT_CHANGED")
    if seal.get("expected_price_binding_digest") != (expected_price_binding_digest()):
        raise StudyError("SEALED_PRICE_BINDING_CONTRACT_CHANGED")
    return checkpoint, seal


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


def request_bytes(url: str, attempts: int = 5) -> tuple[bytes, dict[str, Any]]:
    validate_https_url(url)
    opener = urllib.request.build_opener(NoRedirect())
    last_error: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/octet-stream",
                "User-Agent": USER_AGENT,
            },
            method="GET",
        )
        try:
            time.sleep(OFFICIAL_GET_THROTTLE_SECONDS)
            with opener.open(request, timeout=90) as response:
                status = int(response.status)
                final_url = response.geturl()
                if not 200 <= status < 300:
                    raise StudyError(f"HTTP_STATUS_NOT_SUCCESS:{status}")
                if final_url != url:
                    raise StudyError("HTTP_REDIRECT_NOT_ALLOWED")
                raw = response.read()
                if not raw:
                    raise StudyError("EMPTY_HTTP_BODY")
                return raw, {
                    "http_status": status,
                    "final_url": final_url,
                    "response_headers": sorted(
                        [
                            [key.lower(), value]
                            for key, value in response.headers.items()
                        ]
                    ),
                    "acquired_at_utc": utc_now(),
                    "size": len(raw),
                    "sha256": digest_bytes(raw),
                }
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            TimeoutError,
            http.client.RemoteDisconnected,
            http.client.IncompleteRead,
            ConnectionResetError,
        ) as error:
            last_error = error
            if attempt + 1 < attempts:
                time.sleep(min(2**attempt, 8))
    raise StudyError(f"DOWNLOAD_FAILED:{url}") from last_error


def checksum_value(raw: bytes, archive_name: str) -> str:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise StudyError("CHECKSUM_NOT_UTF8") from error
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) != 1:
        raise StudyError("CHECKSUM_SINGLE_LINE_REQUIRED")
    parts = lines[0].split()
    if len(parts) != 2:
        raise StudyError("CHECKSUM_TWO_FIELDS_REQUIRED")
    expected_hash = parts[0].lower()
    expected_name = parts[1].lstrip("*")
    if HEX64.fullmatch(expected_hash) is None:
        raise StudyError("CHECKSUM_SHA256_REQUIRED")
    if expected_name != archive_name:
        raise StudyError(f"CHECKSUM_FILENAME_MISMATCH:{expected_name}:{archive_name}")
    return expected_hash


def safe_destination(root: Path, relative: str) -> Path:
    pure = PurePosixPath(relative)
    if pure.is_absolute() or ".." in pure.parts:
        raise StudyError(f"UNSAFE_RELATIVE_PATH:{relative}")
    destination = root.joinpath(*pure.parts)
    if root.resolve() not in destination.resolve().parents:
        raise StudyError(f"DESTINATION_ESCAPES_ROOT:{relative}")
    return destination


def remove_temporary_tree(path: Path, parent: Path) -> None:
    resolved = path.resolve()
    if parent.resolve() not in resolved.parents or not path.name.startswith(".fetch-"):
        raise StudyError(f"REFUSE_TEMP_CLEANUP:{path}")
    shutil.rmtree(path)


def manifest_identity(semantic_digest: str, objects: list[dict[str, Any]]) -> str:
    return digest_object(
        {
            "semantic_digest": semantic_digest,
            "objects": objects,
        }
    )


def current_manifest_entries(
    root: Path, *, verify_checksums: bool
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for expected in EXPECTED_SOURCE_OBJECTS:
        archive_path = safe_destination(root, expected["relative_path"])
        checksum_path = safe_destination(root, expected["checksum_relative_path"])
        for path, relative, url in (
            (
                archive_path,
                expected["relative_path"],
                expected["archive_url"],
            ),
            (
                checksum_path,
                expected["checksum_relative_path"],
                expected["checksum_url"],
            ),
        ):
            if not path.is_file() or path.is_symlink():
                raise SourceContractError(
                    "source object missing or not a regular file",
                    {"path": relative},
                )
            rows.append(
                {
                    "path": relative,
                    "url": url,
                    "size": path.stat().st_size,
                    "sha256": digest_path(path),
                }
            )
        if verify_checksums:
            official = checksum_value(
                checksum_path.read_bytes(), expected["archive_name"]
            )
            actual = digest_path(archive_path)
            if actual != official:
                raise SourceContractError(
                    "official archive checksum mismatch",
                    {
                        "path": expected["relative_path"],
                        "official_sha256": official,
                        "current_sha256": actual,
                    },
                )
    rows.sort(key=lambda item: item["path"])
    if len(rows) != 528 or len({item["path"] for item in rows}) != 528:
        raise StudyError("SOURCE_MANIFEST_OBJECT_SET_CHANGED")
    return rows


def fetch_manifest_path(root: Path) -> Path:
    return root / "fetch_manifest.json"


def command_fetch(args: argparse.Namespace) -> None:
    _, seal = verify_seal()
    root = Path(args.data_root).resolve()
    if root.exists():
        raise StudyError(f"DATA_ROOT_ALREADY_EXISTS:{root}")
    root.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".fetch-", dir=str(root.parent))).resolve()
    try:
        acquisition: list[dict[str, Any]] = []
        for expected in EXPECTED_SOURCE_OBJECTS:
            checksum_raw, checksum_http = request_bytes(expected["checksum_url"])
            official = checksum_value(checksum_raw, expected["archive_name"])
            archive_raw, archive_http = request_bytes(expected["archive_url"])
            if digest_bytes(archive_raw) != official:
                raise StudyError(
                    f"ARCHIVE_CHECKSUM_MISMATCH:{expected['relative_path']}"
                )
            archive_path = safe_destination(temporary, expected["relative_path"])
            checksum_path = safe_destination(
                temporary, expected["checksum_relative_path"]
            )
            atomic_write_bytes(archive_path, archive_raw)
            atomic_write_bytes(checksum_path, checksum_raw)
            acquisition.append(
                {
                    "archive_path": expected["relative_path"],
                    "archive_http": archive_http,
                    "checksum_path": expected["checksum_relative_path"],
                    "checksum_http": checksum_http,
                    "official_archive_sha256": official,
                }
            )
        objects = current_manifest_entries(temporary, verify_checksums=True)
        source_identity = manifest_identity(seal["semantic_digest"], objects)
        atomic_write_json(
            fetch_manifest_path(temporary),
            {
                "artifact": "fetch_manifest",
                "semantic_digest": seal["semantic_digest"],
                "source_contract_digest": (EXPECTED_SOURCE_CONTRACT_DIGEST),
                "archive_count": len(EXPECTED_SOURCE_OBJECTS),
                "object_count": len(objects),
                "objects": objects,
                "source_identity": source_identity,
                "acquisition": acquisition,
                "market_outcome_calculation_performed": False,
            },
        )
        temporary.replace(root)
    except Exception:
        if temporary.exists():
            remove_temporary_tree(temporary, root.parent)
        raise
    print(f"FETCHED_VERIFIED_ARCHIVES={len(EXPECTED_SOURCE_OBJECTS)}")


def verify_current_source(root: Path) -> dict[str, Any]:
    checkpoint, seal = verify_seal()
    manifest_path = fetch_manifest_path(root)
    manifest = read_json(manifest_path)
    verify_artifact(manifest, "fetch_manifest")
    objects = current_manifest_entries(root, verify_checksums=True)
    source_identity = manifest_identity(seal["semantic_digest"], objects)
    if manifest.get("artifact") != "fetch_manifest":
        raise StudyError("FETCH_MANIFEST_ARTIFACT_CHANGED")
    if manifest.get("semantic_digest") != seal["semantic_digest"]:
        raise StudyError("FETCH_MANIFEST_SEMANTIC_DIGEST_CHANGED")
    if manifest.get("source_contract_digest") != (EXPECTED_SOURCE_CONTRACT_DIGEST):
        raise StudyError("FETCH_MANIFEST_SOURCE_CONTRACT_CHANGED")
    if manifest.get("archive_count") != len(EXPECTED_SOURCE_OBJECTS):
        raise StudyError("FETCH_MANIFEST_ARCHIVE_COUNT_CHANGED")
    if manifest.get("object_count") != len(objects):
        raise StudyError("FETCH_MANIFEST_OBJECT_COUNT_CHANGED")
    if manifest.get("objects") != objects:
        raise SourceContractError(
            "current source bytes differ from the canonical fetch manifest",
            {
                "manifest_source_identity": manifest.get("source_identity"),
                "current_source_identity": source_identity,
            },
        )
    if manifest.get("source_identity") != source_identity:
        raise StudyError("FETCH_MANIFEST_SOURCE_IDENTITY_CHANGED")
    return {
        "checkpoint": checkpoint,
        "seal": seal,
        "manifest": manifest,
        "manifest_sha256": digest_path(manifest_path),
        "objects": objects,
        "source_identity": source_identity,
    }


@dataclass(frozen=True)
class EpochValue:
    raw: int
    units_per_second: int
    instant: datetime


def parse_epoch(raw: str) -> EpochValue:
    stripped = raw.strip()
    if not stripped.isdigit() or len(stripped) not in {13, 16}:
        raise StudyError(f"MILLI_OR_MICROSECOND_EPOCH_REQUIRED:{raw!r}")
    value = int(stripped)
    units = 1_000 if len(stripped) == 13 else 1_000_000
    seconds, remainder = divmod(value, units)
    microseconds = remainder * 1_000 if units == 1_000 else remainder
    try:
        instant = datetime.fromtimestamp(seconds, tz=UTC) + timedelta(
            microseconds=microseconds
        )
    except (OverflowError, OSError, ValueError) as error:
        raise StudyError(f"EPOCH_OUT_OF_RANGE:{raw!r}") from error
    return EpochValue(value, units, instant)


def is_exact_hour(value: datetime) -> bool:
    return value.minute == 0 and value.second == 0 and value.microsecond == 0


def archive_csv_rows(
    archive: Path, archive_name: str
) -> Iterator[tuple[int, list[str]]]:
    expected_member = f"{archive_name[:-4]}.csv"
    try:
        with zipfile.ZipFile(archive, "r") as bundle:
            matches = [
                item
                for item in bundle.infolist()
                if not item.is_dir() and item.filename == expected_member
            ]
            if len(matches) != 1:
                raise SourceContractError(
                    "archive must expose exactly one consumable same-basename CSV",
                    {
                        "archive": archive_name,
                        "expected_member": expected_member,
                        "matching_member_count": len(matches),
                    },
                )
            member = matches[0]
            if member.flag_bits & 0x1:
                raise SourceContractError(
                    "encrypted archive member is forbidden",
                    {
                        "archive": archive_name,
                        "member": member.filename,
                    },
                )
            with bundle.open(member, "r") as raw:
                text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
                yield from enumerate(csv.reader(text), start=1)
    except zipfile.BadZipFile as error:
        raise SourceContractError(
            "invalid ZIP archive",
            {"archive": archive_name, "error": str(error)},
        ) from error


@dataclass(frozen=True)
class Bar:
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal


def parse_bar(row: Sequence[str], opened: EpochValue) -> tuple[Bar | None, str | None]:
    if len(row) < 7:
        return None, "short_kline_row"
    values: list[Decimal] = []
    for index, label in (
        (1, "open"),
        (2, "high"),
        (3, "low"),
        (4, "close"),
    ):
        try:
            value = Decimal(row[index].strip())
        except InvalidOperation:
            return None, f"invalid_{label}"
        if not value.is_finite() or value <= ZERO:
            return None, f"nonpositive_or_nonfinite_{label}"
        values.append(value)
    opened_price, high, low, close = values
    if low > opened_price or low > close or high < opened_price or high < close:
        return None, "invalid_ohlc_order"
    try:
        close_raw = int(row[6].strip())
    except ValueError:
        return None, "invalid_close_time"
    expected_close = opened.raw + 3600 * opened.units_per_second - 1
    if close_raw != expected_close:
        return None, "invalid_close_time"
    return Bar(opened_price, high, low, close), None


@dataclass
class KlineDiagnostics:
    total_rows: int = 0
    consumed_rows: int = 0
    nonconsumed_rows: int = 0
    diagnostic_issue_count: int = 0
    samples: list[dict[str, str]] | None = None

    def __post_init__(self) -> None:
        if self.samples is None:
            self.samples = []

    def diagnostic(self, kind: str, source: str, detail: str) -> None:
        self.diagnostic_issue_count += 1
        assert self.samples is not None
        if len(self.samples) < 30:
            self.samples.append({"kind": kind, "source": source, "detail": detail})

    def payload(self) -> dict[str, Any]:
        return {
            "total_rows": self.total_rows,
            "consumed_rows": self.consumed_rows,
            "nonconsumed_rows": self.nonconsumed_rows,
            "diagnostic_issue_count": self.diagnostic_issue_count,
            "diagnostic_issue_samples": list(self.samples or []),
        }


class KlineScanner:
    def __init__(self, kind: str, expected: dict[datetime, str]):
        self.kind = kind
        self.expected = expected
        self.hits = {key: 0 for key in expected}
        self.hit_sources: dict[datetime, list[str]] = {key: [] for key in expected}
        self.values: dict[datetime, Bar] = {}
        self.strict_issue_count = 0
        self.strict_issues: list[dict[str, str]] = []
        self.diagnostics = KlineDiagnostics()

    def strict(self, kind: str, key: datetime, source: str, detail: str) -> None:
        self.strict_issue_count += 1
        if len(self.strict_issues) < 50:
            self.strict_issues.append(
                {
                    "kind": kind,
                    "utc_key": key.isoformat().replace("+00:00", "Z"),
                    "source": source,
                    "detail": detail,
                }
            )

    def consume(self, row: list[str], source_object: str, row_label: str) -> None:
        self.diagnostics.total_rows += 1
        if not row or not row[0].strip().isdigit():
            self.diagnostics.nonconsumed_rows += 1
            self.diagnostics.diagnostic(
                "nondata_or_invalid_timestamp_row",
                row_label,
                repr(row[:2]),
            )
            return
        try:
            opened = parse_epoch(row[0])
        except StudyError as error:
            self.diagnostics.nonconsumed_rows += 1
            self.diagnostics.diagnostic(
                "unparseable_nonconsumed_timestamp",
                row_label,
                str(error),
            )
            return
        key = opened.instant
        if not is_exact_hour(key) or key not in self.expected:
            self.diagnostics.nonconsumed_rows += 1
            _, error = parse_bar(row, opened)
            detail = (
                error if error is not None else key.isoformat().replace("+00:00", "Z")
            )
            self.diagnostics.diagnostic(
                "nonconsumed_kline_anomaly"
                if error is not None or not is_exact_hour(key)
                else "valid_unconsumed_kline",
                row_label,
                detail,
            )
            return

        self.diagnostics.consumed_rows += 1
        self.hits[key] += 1
        self.hit_sources[key].append(source_object)
        expected_source = self.expected[key]
        if source_object != expected_source:
            self.strict(
                "consumed_key_source_mismatch",
                key,
                source_object,
                f"expected={expected_source}",
            )
        if self.hits[key] > 1:
            self.strict(
                "duplicate_consumed_key",
                key,
                source_object,
                f"hit_count={self.hits[key]}",
            )
        bar, error = parse_bar(row, opened)
        if error is not None:
            self.strict(error, key, source_object, row_label)
        elif self.hits[key] == 1:
            assert bar is not None
            self.values[key] = bar

    def report(self) -> dict[str, Any]:
        missing = [
            {
                "kind": "missing_consumed_key",
                "utc_key": key.isoformat().replace("+00:00", "Z"),
                "source": self.expected[key],
                "detail": "no valid or invalid row hit the exact key",
            }
            for key, count in self.hits.items()
            if count == 0
        ]
        binding_rows = [
            {
                "kind": self.kind,
                "utc_key": key.isoformat().replace("+00:00", "Z"),
                "source_object": sources[0],
            }
            for key, sources in sorted(self.hit_sources.items())
            if len(sources) == 1
        ]
        terminal_source = expected_object_for_key(self.kind, FULL_END)
        terminal_verified = self.hits.get(FULL_END) == 1 and self.hit_sources.get(
            FULL_END
        ) == [terminal_source]
        return {
            "kind": self.kind,
            "expected_unique_keys": len(self.expected),
            "matched_unique_keys": sum(count == 1 for count in self.hits.values()),
            "terminal_monthly_key_verified": terminal_verified,
            "terminal_monthly_key": FULL_END.isoformat().replace("+00:00", "Z"),
            "terminal_monthly_source_object": terminal_source,
            "strict_issue_count": self.strict_issue_count + len(missing),
            "strict_issue_samples": (self.strict_issues + missing)[:50],
            "actual_binding_digest": digest_object(binding_rows),
            "diagnostics": self.diagnostics.payload(),
        }

    def require_pass(self) -> dict[str, Any]:
        report = self.report()
        if report["strict_issue_count"]:
            raise SourceContractError(
                f"consumed {self.kind} keys violate the frozen contract",
                report,
            )
        return report


@dataclass(frozen=True)
class FundingEvent:
    timestamp: datetime
    interval_hours: int
    rate: Decimal
    source_object: str


class FundingScanner:
    HEADER = (
        "calc_time",
        "funding_interval_hours",
        "last_funding_rate",
    )

    def __init__(
        self,
        periods: dict[str, tuple[datetime, datetime]],
        consumption_start: datetime,
        consumption_end: datetime,
    ):
        self.periods = periods
        self.consumption_start = consumption_start
        self.consumption_end = consumption_end
        self.events: dict[datetime, FundingEvent] = {}
        self.strict_issue_count = 0
        self.strict_issues: list[dict[str, str]] = []
        self.diagnostic_issue_count = 0
        self.diagnostic_issues: list[dict[str, str]] = []
        self.total_rows = 0
        self.archive_count = 0
        self._coverage_checked = False

    def strict(self, kind: str, source: str, detail: str) -> None:
        self.strict_issue_count += 1
        if len(self.strict_issues) < 50:
            self.strict_issues.append(
                {"kind": kind, "source": source, "detail": detail}
            )

    def diagnostic(self, kind: str, source: str, detail: str) -> None:
        self.diagnostic_issue_count += 1
        if len(self.diagnostic_issues) < 30:
            self.diagnostic_issues.append(
                {"kind": kind, "source": source, "detail": detail}
            )

    def consume_archive(self, archive: Path, expected: dict[str, str]) -> None:
        rows = iter(archive_csv_rows(archive, expected["archive_name"]))
        self.archive_count += 1
        try:
            row_number, header = next(rows)
        except StopIteration:
            self.strict(
                "empty_funding_archive",
                expected["relative_path"],
                "no CSV rows",
            )
            return
        if tuple(header) != self.HEADER:
            self.strict(
                "unexpected_funding_header",
                f"{expected['relative_path']}:{row_number}",
                repr(header),
            )
            return
        for row_number, row in rows:
            self.consume(
                row,
                expected["relative_path"],
                f"{expected['relative_path']}:{row_number}",
            )

    def consume(self, row: list[str], source_object: str, row_label: str) -> None:
        self.total_rows += 1
        if len(row) != 3:
            self.strict("invalid_funding_field_count", row_label, repr(row))
            return
        try:
            epoch = parse_epoch(row[0])
        except StudyError as error:
            self.strict("invalid_funding_timestamp", row_label, str(error))
            return
        timestamp = epoch.instant
        if not is_exact_hour(timestamp):
            self.strict(
                "non_exact_funding_timestamp",
                row_label,
                timestamp.isoformat(),
            )
            return
        try:
            interval_decimal = Decimal(row[1].strip())
            rate = Decimal(row[2].strip())
        except InvalidOperation as error:
            self.strict("invalid_funding_numeric", row_label, str(error))
            return
        if (
            not interval_decimal.is_finite()
            or interval_decimal != interval_decimal.to_integral_value()
            or not ZERO < interval_decimal <= Decimal("24")
        ):
            self.strict(
                "invalid_funding_interval",
                row_label,
                str(interval_decimal),
            )
            return
        if not rate.is_finite():
            self.strict("nonfinite_funding_rate", row_label, str(rate))
            return
        if not self.consumption_start < timestamp < self.consumption_end:
            self.diagnostic(
                "valid_unconsumed_funding_row",
                row_label,
                timestamp.isoformat(),
            )
            return
        try:
            expected_source = expected_object_for_key("funding", timestamp)
        except StudyError as error:
            self.strict("funding_key_outside_frozen_source", row_label, str(error))
            return
        if source_object != expected_source:
            self.strict(
                "funding_source_mismatch",
                row_label,
                f"expected={expected_source}",
            )
        if timestamp in self.events:
            self.strict(
                "duplicate_consumed_funding_key",
                row_label,
                timestamp.isoformat(),
            )
            return
        self.events[timestamp] = FundingEvent(
            timestamp,
            int(interval_decimal),
            rate,
            source_object,
        )

    def period_events(self, start: datetime, end: datetime) -> list[FundingEvent]:
        return [
            event
            for timestamp, event in sorted(self.events.items())
            if start < timestamp < end
        ]

    def validate_coverage(self, name: str, start: datetime, end: datetime) -> None:
        events = self.period_events(start, end)
        if not events:
            self.strict(
                "missing_consumed_funding_events",
                name,
                f"{start.isoformat()}..{end.isoformat()}",
            )
            return
        first = events[0]
        last = events[-1]
        first_gap = (first.timestamp - start) / HOUR
        if first_gap > first.interval_hours:
            self.strict(
                "funding_start_coverage_gap",
                name,
                first.timestamp.isoformat(),
            )
        last_gap = (end - last.timestamp) / HOUR
        if last_gap >= last.interval_hours:
            self.strict(
                "funding_end_coverage_gap",
                name,
                last.timestamp.isoformat(),
            )
        for previous, current in zip(events, events[1:]):
            gap = (current.timestamp - previous.timestamp) / HOUR
            if gap not in {
                previous.interval_hours,
                current.interval_hours,
            }:
                self.strict(
                    "unexplained_funding_interval_gap",
                    name,
                    (
                        f"{previous.timestamp.isoformat()}->"
                        f"{current.timestamp.isoformat()};gap={gap};"
                        f"previous={previous.interval_hours};"
                        f"current={current.interval_hours}"
                    ),
                )

    def report(self) -> dict[str, Any]:
        if not self._coverage_checked:
            for name, (start, end) in self.periods.items():
                self.validate_coverage(name, start, end)
            self._coverage_checked = True
        bindings = [
            {
                "kind": "funding",
                "utc_key": event.timestamp.isoformat().replace("+00:00", "Z"),
                "source_object": event.source_object,
            }
            for event in sorted(self.events.values(), key=lambda item: item.timestamp)
        ]
        counts = {
            name: len(self.period_events(start, end))
            for name, (start, end) in self.periods.items()
        }
        final_event = self.events.get(FINAL_FUNDING_KEY)
        terminal_source = expected_object_for_key("funding", FINAL_FUNDING_KEY)
        terminal_verified = (
            final_event is not None and final_event.source_object == terminal_source
        )
        return {
            "kind": "funding",
            "archive_count": self.archive_count,
            "total_rows": self.total_rows,
            "unique_consumed_events": len(self.events),
            "period_event_counts": counts,
            "terminal_monthly_key_verified": terminal_verified,
            "terminal_monthly_key": FINAL_FUNDING_KEY.isoformat().replace(
                "+00:00", "Z"
            ),
            "terminal_monthly_source_object": terminal_source,
            "strict_issue_count": self.strict_issue_count,
            "strict_issue_samples": list(self.strict_issues),
            "diagnostic_issue_count": self.diagnostic_issue_count,
            "diagnostic_issue_samples": list(self.diagnostic_issues),
            "actual_binding_digest": digest_object(bindings),
            "schema": list(self.HEADER),
        }

    def require_pass(self) -> dict[str, Any]:
        report = self.report()
        if report["strict_issue_count"]:
            raise SourceContractError(
                "funding rows violate the frozen source contract",
                report,
            )
        return report


@dataclass(frozen=True)
class MarketData:
    spot: dict[datetime, Bar]
    contract: dict[datetime, Bar]
    mark: dict[datetime, Bar]
    funding: dict[datetime, FundingEvent]
    source_identity: str
    actual_binding_digest: str
    source_reports: dict[str, Any]


def kind_archives(root: Path, kind: str) -> Iterable[tuple[Path, dict[str, str]]]:
    for expected in EXPECTED_SOURCE_OBJECTS:
        if expected["kind"] == kind:
            yield (
                safe_destination(root, expected["relative_path"]),
                expected,
            )


def scan_kline_kind(
    root: Path, kind: str
) -> tuple[dict[datetime, Bar], dict[str, Any]]:
    scanner = KlineScanner(kind, expected_price_keys(kind))
    for archive, expected in kind_archives(root, kind):
        for row_number, row in archive_csv_rows(archive, expected["archive_name"]):
            scanner.consume(
                row,
                expected["relative_path"],
                f"{expected['relative_path']}:{row_number}",
            )
    return scanner.values, scanner.require_pass()


def scan_source(root: Path, source_identity: str) -> MarketData:
    spot, spot_report = scan_kline_kind(root, "spot")
    contract, contract_report = scan_kline_kind(root, "contract")
    mark, mark_report = scan_kline_kind(root, "mark")
    funding_scanner = FundingScanner(PERIODS, FULL_START, FULL_END)
    for archive, expected in kind_archives(root, "funding"):
        funding_scanner.consume_archive(archive, expected)
    funding_report = funding_scanner.require_pass()
    reports = {
        "spot": spot_report,
        "contract": contract_report,
        "mark": mark_report,
        "funding": funding_report,
    }
    terminal = {
        kind: report["terminal_monthly_key_verified"]
        for kind, report in reports.items()
    }
    if not all(terminal.values()):
        raise SourceContractError(
            "June monthly objects did not supply every frozen terminal key",
            {
                "terminal_monthly_key_verified": terminal,
                "price_terminal": FULL_END.isoformat(),
                "funding_terminal": FINAL_FUNDING_KEY.isoformat(),
            },
        )
    binding_digest = digest_object(
        {kind: report["actual_binding_digest"] for kind, report in reports.items()}
    )
    return MarketData(
        spot=spot,
        contract=contract,
        mark=mark,
        funding=dict(funding_scanner.events),
        source_identity=source_identity,
        actual_binding_digest=binding_digest,
        source_reports=reports,
    )


def source_manifest_payload(
    current: dict[str, Any], market: MarketData
) -> dict[str, Any]:
    return {
        "artifact": "source_manifest",
        "semantic_digest": current["seal"]["semantic_digest"],
        "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
        "fetch_manifest_sha256": current["manifest_sha256"],
        "source_identity": current["source_identity"],
        "objects": current["objects"],
        "actual_binding_digest": market.actual_binding_digest,
        "source_reports": market.source_reports,
        "terminal_monthly_consumption_verified": True,
        "raw_values_committed": False,
        "market_outcome_calculation_performed": False,
    }


def command_preflight(args: argparse.Namespace) -> None:
    root = Path(args.data_root).resolve()
    current = verify_current_source(root)
    try:
        market = scan_source(root, current["source_identity"])
    except SourceContractError as error:
        atomic_write_json(
            PREFLIGHT_PATH,
            {
                "artifact": "source_preflight",
                "status": "FAIL",
                "semantic_digest": current["seal"]["semantic_digest"],
                "source_identity": current["source_identity"],
                "error": str(error),
                "source_contract_report": error.report,
                "market_outcome_calculation_performed": False,
            },
        )
        raise
    source_manifest = atomic_write_json(
        SOURCE_MANIFEST_PATH,
        source_manifest_payload(current, market),
    )
    payload = atomic_write_json(
        PREFLIGHT_PATH,
        {
            "artifact": "source_preflight",
            "status": "PASS",
            "semantic_digest": current["seal"]["semantic_digest"],
            "source_identity": current["source_identity"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "actual_binding_digest": market.actual_binding_digest,
            "source_reports": market.source_reports,
            "market_outcome_calculation_performed": False,
        },
    )
    print(
        json.dumps(
            {
                "status": payload["status"],
                "source_identity": current["source_identity"],
                "actual_binding_digest": market.actual_binding_digest,
            },
            ensure_ascii=False,
        )
    )


def verify_evidence_source_manifest(current: dict[str, Any]) -> dict[str, Any]:
    source_manifest = read_json(SOURCE_MANIFEST_PATH)
    verify_artifact(source_manifest, "source_manifest")
    expected = {
        "semantic_digest": current["seal"]["semantic_digest"],
        "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
        "fetch_manifest_sha256": current["manifest_sha256"],
        "source_identity": current["source_identity"],
        "objects": current["objects"],
    }
    for key, value in expected.items():
        if source_manifest.get(key) != value:
            raise StudyError(f"SOURCE_MANIFEST_CHAIN_CHANGED:{key}")
    if source_manifest.get("terminal_monthly_consumption_verified") is not True:
        raise StudyError("TERMINAL_MONTHLY_CONSUMPTION_NOT_VERIFIED")
    return source_manifest


def require_preflight(
    root: Path, current: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    verified_current = current or verify_current_source(root)
    source_manifest = verify_evidence_source_manifest(verified_current)
    preflight = read_json(PREFLIGHT_PATH)
    verify_artifact(preflight, "preflight")
    if preflight.get("artifact") != "source_preflight":
        raise StudyError("PREFLIGHT_ARTIFACT_CHANGED")
    if preflight.get("status") != "PASS":
        raise StudyError("PREFLIGHT_NOT_PASS")
    for key, value in (
        (
            "semantic_digest",
            verified_current["seal"]["semantic_digest"],
        ),
        ("source_identity", verified_current["source_identity"]),
        (
            "source_manifest_digest",
            source_manifest["canonical_digest"],
        ),
        (
            "actual_binding_digest",
            source_manifest["actual_binding_digest"],
        ),
    ):
        if preflight.get(key) != value:
            raise StudyError(f"PREFLIGHT_CHAIN_CHANGED:{key}")
    return verified_current, source_manifest, preflight


def command_lock(args: argparse.Namespace) -> None:
    root = Path(args.data_root).resolve()
    current, source_manifest, preflight = require_preflight(root)
    payload = atomic_write_json(
        LOCK_PATH,
        {
            "artifact": "pre_result_lock",
            "locked_at_utc": utc_now(),
            "semantic_digest": current["seal"]["semantic_digest"],
            "source_identity": current["source_identity"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "preflight_digest": preflight["canonical_digest"],
            "checkpoint_semantic_digest": (EXPECTED_CHECKPOINT_SEMANTIC_DIGEST),
            "configuration_digest": digest_object(
                {
                    "checkpoint_semantic_digest": (EXPECTED_CHECKPOINT_SEMANTIC_DIGEST),
                    "source_contract_digest": (EXPECTED_SOURCE_CONTRACT_DIGEST),
                    "expected_price_binding_digest": (expected_price_binding_digest()),
                }
            ),
            "market_outcome_calculation_performed": False,
        },
    )
    print(
        json.dumps(
            {
                "status": "PRE_RESULT_LOCKED",
                "canonical_digest": payload["canonical_digest"],
            }
        )
    )


def require_lock(
    root: Path,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    current, source_manifest, preflight = require_preflight(root)
    lock = read_json(LOCK_PATH)
    verify_artifact(lock, "pre_result_lock")
    expected = {
        "artifact": "pre_result_lock",
        "semantic_digest": current["seal"]["semantic_digest"],
        "source_identity": current["source_identity"],
        "source_manifest_digest": source_manifest["canonical_digest"],
        "preflight_digest": preflight["canonical_digest"],
        "checkpoint_semantic_digest": (EXPECTED_CHECKPOINT_SEMANTIC_DIGEST),
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise StudyError(f"PRE_RESULT_LOCK_CHAIN_CHANGED:{key}")
    return current, source_manifest, preflight, lock


@dataclass(frozen=True)
class ScheduledAction:
    timestamp: datetime
    kind: str
    reason: str
    trigger_time: datetime | None

    def payload(self) -> dict[str, str | None]:
        return {
            "timestamp": self.timestamp.isoformat().replace("+00:00", "Z"),
            "kind": self.kind,
            "reason": self.reason,
            "trigger_time": (
                self.trigger_time.isoformat().replace("+00:00", "Z")
                if self.trigger_time is not None
                else None
            ),
        }


@dataclass(frozen=True)
class Schedule:
    actions: tuple[ScheduledAction, ...]
    discarded_same_hour_triggers: int
    ignored_terminal_entries: int

    def by_time(self) -> dict[datetime, ScheduledAction]:
        output = {action.timestamp: action for action in self.actions}
        if len(output) != len(self.actions):
            raise StudyError("DUPLICATE_SCHEDULED_ACTION_TIME")
        return output

    def payload(self) -> dict[str, Any]:
        actions = [action.payload() for action in self.actions]
        return {
            "actions": actions,
            "action_count": len(actions),
            "entry_count": sum(action.kind == "ENTER_PERP" for action in self.actions),
            "exit_count": sum(action.kind == "EXIT_PERP" for action in self.actions),
            "terminal_forced_exit_count": sum(
                action.reason == "terminal_forced" for action in self.actions
            ),
            "discarded_same_hour_triggers": (self.discarded_same_hour_triggers),
            "ignored_terminal_entries": self.ignored_terminal_entries,
            "action_digest": digest_object(actions),
        }


def build_schedule(
    funding: dict[datetime, FundingEvent],
    start: datetime,
    end: datetime,
) -> Schedule:
    state = "SPOT"
    negative_count = 0
    nonnegative_count = 0
    pending: ScheduledAction | None = None
    actions: list[ScheduledAction] = []
    discarded = 0
    ignored_terminal_entries = 0

    for timestamp in hour_grid(start, end):
        event = funding.get(timestamp) if start < timestamp < end else None
        trigger_kind: str | None = None
        trigger_time: datetime | None = None
        if event is not None:
            if state == "SPOT":
                negative_count = negative_count + 1 if event.rate < ZERO else 0
                nonnegative_count = 0
                if negative_count >= 2:
                    trigger_kind = "ENTER_PERP"
                    trigger_time = timestamp
            elif state == "PERP":
                nonnegative_count = nonnegative_count + 1 if event.rate >= ZERO else 0
                negative_count = 0
                if nonnegative_count >= 2:
                    trigger_kind = "EXIT_PERP"
                    trigger_time = timestamp
            else:
                raise StudyError(f"UNKNOWN_STATE:{state}")

        old_pending = (
            pending if pending is not None and pending.timestamp == timestamp else None
        )
        if old_pending is not None:
            if trigger_kind is not None:
                discarded += 1
            if old_pending.kind == "ENTER_PERP":
                if timestamp >= end:
                    ignored_terminal_entries += 1
                else:
                    if state != "SPOT":
                        raise StudyError("ENTER_PENDING_STATE_MISMATCH")
                    actions.append(old_pending)
                    state = "PERP"
            elif old_pending.kind == "EXIT_PERP":
                if state != "PERP":
                    raise StudyError("EXIT_PENDING_STATE_MISMATCH")
                actions.append(old_pending)
                state = "SPOT"
            else:
                raise StudyError(f"UNKNOWN_PENDING_ACTION:{old_pending.kind}")
            pending = None
            negative_count = 0
            nonnegative_count = 0
            continue

        if pending is not None:
            if pending.timestamp < timestamp:
                raise StudyError("STALE_PENDING_ACTION")
            if trigger_kind is not None:
                raise StudyError("MULTIPLE_PENDING_ACTIONS")
            continue

        if trigger_kind is not None:
            action_time = timestamp + HOUR
            if action_time == end and trigger_kind == "ENTER_PERP":
                ignored_terminal_entries += 1
                continue
            if action_time > end:
                continue
            pending = ScheduledAction(
                timestamp=action_time,
                kind=trigger_kind,
                reason=(
                    "two_negative_funding_confirmations"
                    if trigger_kind == "ENTER_PERP"
                    else "two_nonnegative_funding_confirmations"
                ),
                trigger_time=trigger_time,
            )

    if state == "PERP":
        if actions and actions[-1].timestamp == end:
            raise StudyError("TERMINAL_DOUBLE_EXIT_RISK")
        actions.append(
            ScheduledAction(
                timestamp=end,
                kind="EXIT_PERP",
                reason="terminal_forced",
                trigger_time=None,
            )
        )
        state = "SPOT"
    if state != "SPOT":
        raise StudyError("SCHEDULE_DID_NOT_END_IN_SPOT")
    if pending is not None and pending.timestamp <= end:
        raise StudyError("UNRESOLVED_PENDING_ACTION")
    return Schedule(
        actions=tuple(actions),
        discarded_same_hour_triggers=discarded,
        ignored_terminal_entries=ignored_terminal_entries,
    )


@dataclass(frozen=True)
class Scenario:
    name: str
    cost_rate: Decimal


SCENARIOS = (
    Scenario("base", Decimal("0.0016")),
    Scenario("stress", Decimal("0.0026")),
)


def root_matches(left: Decimal, right: Decimal) -> bool:
    residual = abs(left - right)
    scale = max(ONE, abs(left), abs(right))
    return residual <= ROOT_TOLERANCE * scale


def maximum_drawdown(values: Sequence[Decimal]) -> Decimal:
    if not values:
        raise LedgerPrerequisiteError("empty equity path", {"path_length": 0})
    peak = require_positive(values[0], "mdd_path[0]")
    worst = ZERO
    for index, value in enumerate(values):
        require_positive(value, f"mdd_path[{index}]")
        peak = max(peak, value)
        drawdown = value / peak - ONE
        if drawdown > ZERO:
            raise StudyError("POSITIVE_DRAWDOWN_CONVENTION_BREACH")
        worst = min(worst, drawdown)
    if worst > ZERO:
        raise StudyError("MDD_MUST_BE_NONPOSITIVE")
    return worst


def standard_median(values: Sequence[Decimal]) -> Decimal | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[middle]
    return (ordered[middle - 1] + ordered[middle]) / Decimal("2")


def benchmark_result(
    market: MarketData,
    scenario: Scenario,
    start: datetime,
    end: datetime,
) -> dict[str, Any]:
    start_price = require_positive(market.spot[start].open, "benchmark_start_spot_open")
    quantity = require_positive(
        ONE / (start_price * (ONE + scenario.cost_rate)),
        "benchmark_initial_quantity",
    )
    post_cost_equity = require_positive(
        quantity * start_price, "benchmark_post_cost_equity"
    )
    expected_post_cost = ONE / (ONE + scenario.cost_rate)
    if not root_matches(post_cost_equity, expected_post_cost):
        raise LedgerPrerequisiteError(
            "benchmark initial spot root mismatch",
            {
                "actual": decimal_text(post_cost_equity),
                "expected": decimal_text(expected_post_cost),
            },
        )
    path = [ONE, post_cost_equity]
    for timestamp in hour_grid(start, end):
        path.append(
            require_positive(
                quantity * market.spot[timestamp].open,
                f"benchmark_equity:{timestamp.isoformat()}",
            )
        )
    path.append(path[-1])
    return {
        "terminal": decimal_text(path[-1]),
        "maximum_drawdown": decimal_text(maximum_drawdown(path)),
        "initial_quantity": decimal_text(quantity),
        "initial_cost": decimal_text(ONE - post_cost_equity),
        "equity_path_count": len(path),
        "equity_path_digest": digest_object([decimal_text(value) for value in path]),
    }


def simulate_period(
    market: MarketData,
    schedule: Schedule,
    scenario: Scenario,
    start: datetime,
    end: datetime,
) -> dict[str, Any]:
    cost_rate = scenario.cost_rate
    require_nonnegative(cost_rate, f"{scenario.name}_cost_rate")
    start_spot = require_positive(market.spot[start].open, "strategy_start_spot_open")
    spot_quantity = require_positive(
        ONE / (start_spot * (ONE + cost_rate)),
        "strategy_initial_spot_quantity",
    )
    initial_equity = require_positive(
        spot_quantity * start_spot,
        "strategy_initial_post_cost_equity",
    )
    expected_initial = ONE / (ONE + cost_rate)
    if not root_matches(initial_equity, expected_initial):
        raise LedgerPrerequisiteError(
            "strategy initial spot root mismatch",
            {
                "actual": decimal_text(initial_equity),
                "expected": decimal_text(expected_initial),
            },
        )
    initial_cost = require_nonnegative(ONE - initial_equity, "initial_spot_cost")
    transaction_cost_total = initial_cost
    funding_total = ZERO
    entry_mark_minus_contract_total = ZERO
    exit_contract_minus_mark_total = ZERO
    contract_price_pnl_total = ZERO
    state = "SPOT"
    perp_quantity: Decimal | None = None
    wallet: Decimal | None = None
    entry_contract: Decimal | None = None
    entry_spot_quantity: Decimal | None = None
    entry_time: datetime | None = None
    episode_funding = ZERO
    episode_transition_cost = ZERO
    episode_entry_basis = ZERO
    episodes: list[dict[str, Any]] = []
    equity_path: list[Decimal] = [ONE, initial_equity]
    minimum_low_ratio: Decimal | None = None
    funding_event_count = 0
    paid_funding_event_count = 0
    action_by_time = schedule.by_time()

    for timestamp in hour_grid(start, end):
        spot_open = require_positive(
            market.spot[timestamp].open,
            f"spot_open:{timestamp.isoformat()}",
        )
        contract_open = require_positive(
            market.contract[timestamp].open,
            f"contract_open:{timestamp.isoformat()}",
        )
        mark_open = require_positive(
            market.mark[timestamp].open,
            f"mark_open:{timestamp.isoformat()}",
        )
        mark_low = require_positive(
            market.mark[timestamp].low,
            f"mark_low:{timestamp.isoformat()}",
        )

        if state == "PERP":
            assert (
                wallet is not None
                and perp_quantity is not None
                and entry_contract is not None
            )
            require_positive(
                wallet + perp_quantity * (mark_open - entry_contract),
                f"pre_action_mark_equity:{timestamp.isoformat()}",
            )
        else:
            require_positive(
                spot_quantity * spot_open,
                f"pre_action_spot_equity:{timestamp.isoformat()}",
            )

        event = market.funding.get(timestamp) if start < timestamp < end else None
        if event is not None:
            funding_event_count += 1
            require_finite(event.rate, f"funding_rate:{timestamp.isoformat()}")
            if state == "PERP":
                assert wallet is not None and perp_quantity is not None
                cashflow = require_finite(
                    -perp_quantity * mark_open * event.rate,
                    f"funding_cashflow:{timestamp.isoformat()}",
                )
                wallet = require_positive(
                    wallet + cashflow,
                    f"wallet_after_funding:{timestamp.isoformat()}",
                )
                funding_total += cashflow
                episode_funding += cashflow
                paid_funding_event_count += 1
                require_positive(
                    wallet + perp_quantity * (mark_open - entry_contract),
                    f"post_funding_mark_equity:{timestamp.isoformat()}",
                )

        action = action_by_time.get(timestamp)
        exited_this_hour = False
        if action is not None and action.kind == "ENTER_PERP":
            if state != "SPOT" or timestamp >= end:
                raise LedgerPrerequisiteError(
                    "infeasible enter action",
                    {
                        "timestamp": timestamp.isoformat(),
                        "state": state,
                    },
                )
            entry_spot_quantity = spot_quantity
            entry_time = timestamp
            spot_sale_notional = require_positive(
                spot_quantity * spot_open,
                "entry_spot_sale_notional",
            )
            spot_sale_cost = require_nonnegative(
                spot_sale_notional * cost_rate,
                "entry_spot_sale_cost",
            )
            cash_after_spot_sale = require_positive(
                spot_sale_notional * (ONE - cost_rate),
                "entry_cash_after_spot_sale",
            )
            perp_quantity = require_positive(
                cash_after_spot_sale / (contract_open * (ONE + cost_rate)),
                "entry_perp_quantity",
            )
            perp_notional = require_positive(
                perp_quantity * contract_open,
                "entry_perp_contract_notional",
            )
            perp_entry_cost = require_nonnegative(
                perp_notional * cost_rate,
                "entry_perp_cost",
            )
            wallet = require_positive(
                cash_after_spot_sale - perp_entry_cost,
                "entry_wallet",
            )
            entry_contract = contract_open
            entry_equity = require_positive(
                wallet + perp_quantity * (mark_open - entry_contract),
                "entry_mark_equity",
            )
            target_notional = require_positive(
                perp_quantity * mark_open,
                "entry_target_mark_notional",
            )
            if not root_matches(entry_equity, target_notional):
                raise LedgerPrerequisiteError(
                    "entry unique positive root failed exact 1x target",
                    {
                        "entry_equity": decimal_text(entry_equity),
                        "target_notional": decimal_text(target_notional),
                    },
                )
            entry_basis = require_finite(
                perp_quantity * (mark_open - contract_open),
                "entry_mark_minus_contract_basis",
            )
            transition_cost = spot_sale_cost + perp_entry_cost
            transaction_cost_total += transition_cost
            entry_mark_minus_contract_total += entry_basis
            episode_funding = ZERO
            episode_transition_cost = transition_cost
            episode_entry_basis = entry_basis
            state = "PERP"
            spot_quantity = ZERO

        elif action is not None and action.kind == "EXIT_PERP":
            if state != "PERP":
                raise LedgerPrerequisiteError(
                    "infeasible exit action",
                    {
                        "timestamp": timestamp.isoformat(),
                        "state": state,
                        "reason": action.reason,
                    },
                )
            assert (
                wallet is not None
                and perp_quantity is not None
                and entry_contract is not None
                and entry_spot_quantity is not None
                and entry_time is not None
            )
            mark_equity = require_positive(
                wallet + perp_quantity * (mark_open - entry_contract),
                "exit_pre_action_mark_equity",
            )
            exit_basis = require_finite(
                perp_quantity * (contract_open - mark_open),
                "exit_contract_minus_mark_basis",
            )
            perp_exit_notional = require_positive(
                perp_quantity * contract_open,
                "exit_perp_contract_notional",
            )
            perp_exit_cost = require_nonnegative(
                perp_exit_notional * cost_rate,
                "exit_perp_cost",
            )
            cash_after_perp = require_positive(
                mark_equity + exit_basis - perp_exit_cost,
                "exit_cash_after_perp",
            )
            new_spot_quantity = require_positive(
                cash_after_perp / (spot_open * (ONE + cost_rate)),
                "exit_new_spot_quantity",
            )
            spot_buy_notional = require_positive(
                new_spot_quantity * spot_open,
                "exit_spot_buy_notional",
            )
            spot_buy_cost = require_nonnegative(
                spot_buy_notional * cost_rate,
                "exit_spot_buy_cost",
            )
            ending_equity = require_positive(
                new_spot_quantity * spot_open,
                "exit_ending_spot_equity",
            )
            episode_increment = require_finite(
                ending_equity / (entry_spot_quantity * spot_open) - ONE,
                "episode_increment",
            )
            contract_pnl = require_finite(
                perp_quantity * (contract_open - entry_contract),
                "episode_contract_price_pnl",
            )
            exit_transition_cost = perp_exit_cost + spot_buy_cost
            episode_transition_cost += exit_transition_cost
            transaction_cost_total += exit_transition_cost
            exit_contract_minus_mark_total += exit_basis
            contract_price_pnl_total += contract_pnl
            episodes.append(
                {
                    "entry_time": entry_time.isoformat().replace("+00:00", "Z"),
                    "exit_time": timestamp.isoformat().replace("+00:00", "Z"),
                    "exit_reason": action.reason,
                    "entry_pre_action_spot_quantity": decimal_text(entry_spot_quantity),
                    "ending_spot_quantity": decimal_text(new_spot_quantity),
                    "exit_spot_open": decimal_text(spot_open),
                    "increment": decimal_text(episode_increment),
                    "funding_cashflow": decimal_text(episode_funding),
                    "entry_mark_minus_contract_basis": decimal_text(
                        episode_entry_basis
                    ),
                    "exit_contract_minus_mark_basis": decimal_text(exit_basis),
                    "contract_price_pnl": decimal_text(contract_pnl),
                    "transition_cost": decimal_text(episode_transition_cost),
                }
            )
            spot_quantity = new_spot_quantity
            state = "SPOT"
            perp_quantity = None
            wallet = None
            entry_contract = None
            entry_spot_quantity = None
            entry_time = None
            episode_funding = ZERO
            episode_transition_cost = ZERO
            episode_entry_basis = ZERO
            exited_this_hour = True
        elif action is not None:
            raise StudyError(f"UNKNOWN_SCHEDULE_ACTION:{action.kind}")

        if state == "PERP":
            assert (
                wallet is not None
                and perp_quantity is not None
                and entry_contract is not None
            )
            if exited_this_hour:
                raise StudyError("EXITED_HOUR_REMAINED_PERP")
            equity_at_low = require_positive(
                wallet + perp_quantity * (mark_low - entry_contract),
                f"equity_at_mark_low:{timestamp.isoformat()}",
            )
            low_notional = require_positive(
                perp_quantity * mark_low,
                f"mark_low_notional:{timestamp.isoformat()}",
            )
            low_ratio = require_finite(
                equity_at_low / low_notional,
                f"mark_low_ratio:{timestamp.isoformat()}",
            )
            minimum_low_ratio = (
                low_ratio
                if minimum_low_ratio is None
                else min(minimum_low_ratio, low_ratio)
            )
            if low_ratio < MINIMUM_LOW_RATIO:
                raise LedgerPrerequisiteError(
                    "hourly mark-low solvency buffer failed",
                    {
                        "timestamp": timestamp.isoformat(),
                        "ratio": decimal_text(low_ratio),
                        "minimum": decimal_text(MINIMUM_LOW_RATIO),
                    },
                )
            hourly_equity = require_positive(
                wallet + perp_quantity * (mark_open - entry_contract),
                f"hourly_perp_equity:{timestamp.isoformat()}",
            )
        else:
            hourly_equity = require_positive(
                spot_quantity * spot_open,
                f"hourly_spot_equity:{timestamp.isoformat()}",
            )
        equity_path.append(hourly_equity)

    if state != "SPOT" or entry_time is not None:
        raise LedgerPrerequisiteError(
            "terminal state did not return exactly once to spot",
            {"state": state, "open_episode": entry_time is not None},
        )
    terminal_equity = require_positive(
        spot_quantity * market.spot[end].open,
        "post_terminal_conversion_equity",
    )
    equity_path.append(terminal_equity)
    benchmark = benchmark_result(market, scenario, start, end)
    bh_terminal = decimal_value(
        benchmark["terminal"], "benchmark_terminal", positive=True
    )
    relative = require_finite(
        terminal_equity / bh_terminal - ONE, "relative_to_benchmark"
    )
    increments = [
        decimal_value(item["increment"], "episode_increment") for item in episodes
    ]
    median = standard_median(increments)
    positive_fraction = (
        Decimal(sum(value > ZERO for value in increments)) / Decimal(len(increments))
        if increments
        else None
    )
    result = {
        "strategy_terminal": decimal_text(terminal_equity),
        "strategy_maximum_drawdown": decimal_text(maximum_drawdown(equity_path)),
        "bh_terminal": benchmark["terminal"],
        "bh_maximum_drawdown": benchmark["maximum_drawdown"],
        "relative_to_bh": decimal_text(relative),
        "initial_spot_quantity": decimal_text(ONE / (start_spot * (ONE + cost_rate))),
        "initial_post_cost_equity": decimal_text(initial_equity),
        "closed_episodes": len(episodes),
        "episodes": episodes,
        "episode_increment_median": (
            decimal_text(median) if median is not None else None
        ),
        "positive_episode_fraction": (
            decimal_text(positive_fraction) if positive_fraction is not None else None
        ),
        "funding_cashflow_total": decimal_text(funding_total),
        "entry_mark_minus_contract_basis_total": decimal_text(
            entry_mark_minus_contract_total
        ),
        "exit_contract_minus_mark_basis_total": decimal_text(
            exit_contract_minus_mark_total
        ),
        "contract_price_pnl_total": decimal_text(contract_price_pnl_total),
        "transaction_cost_total": decimal_text(transaction_cost_total),
        "funding_event_count": funding_event_count,
        "paid_funding_event_count": paid_funding_event_count,
        "minimum_mark_low_ratio": (
            decimal_text(minimum_low_ratio) if minimum_low_ratio is not None else None
        ),
        "equity_path_count": len(equity_path),
        "equity_path_digest": digest_object(
            [decimal_text(value) for value in equity_path]
        ),
        "benchmark": benchmark,
        "action_digest": schedule.payload()["action_digest"],
    }
    return result


def calculate_core(market: MarketData) -> dict[str, Any]:
    period_results: dict[str, Any] = {}
    try:
        for period_name, (start, end) in PERIODS.items():
            schedule = build_schedule(market.funding, start, end)
            schedule_payload = schedule.payload()
            scenarios: dict[str, Any] = {}
            for scenario in SCENARIOS:
                scenarios[scenario.name] = simulate_period(
                    market,
                    schedule,
                    scenario,
                    start,
                    end,
                )
            action_digests = {value["action_digest"] for value in scenarios.values()}
            if action_digests != {schedule_payload["action_digest"]}:
                raise StudyError(f"SCENARIO_ACTION_TIMES_DIVERGED:{period_name}")
            period_results[period_name] = {
                "start": start.isoformat().replace("+00:00", "Z"),
                "end": end.isoformat().replace("+00:00", "Z"),
                "schedule": schedule_payload,
                "scenarios": scenarios,
            }
    except LedgerPrerequisiteError as error:
        return {
            "source_identity": market.source_identity,
            "actual_binding_digest": market.actual_binding_digest,
            "ledger_and_solvency_status": "FAIL",
            "ledger_failure": {
                "error": str(error),
                "report": error.report,
            },
            "periods": {},
        }
    return {
        "source_identity": market.source_identity,
        "actual_binding_digest": market.actual_binding_digest,
        "ledger_and_solvency_status": "PASS",
        "ledger_failure": None,
        "periods": period_results,
    }


def command_analyze(args: argparse.Namespace) -> None:
    root = Path(args.data_root).resolve()
    current, source_manifest, _, lock = require_lock(root)
    market = scan_source(root, current["source_identity"])
    if market.actual_binding_digest != source_manifest.get("actual_binding_digest"):
        raise StudyError("ANALYZE_ACTUAL_BINDING_CHANGED")
    core = calculate_core(market)
    payload = atomic_write_json(
        ANALYSIS_PATH,
        {
            "artifact": "analysis",
            "status": "ANALYZED_NOT_YET_QUALIFIED",
            "semantic_digest": current["seal"]["semantic_digest"],
            "source_identity": current["source_identity"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "pre_result_lock_digest": lock["canonical_digest"],
            "core": core,
            "core_digest": digest_object(core),
        },
    )
    print(
        json.dumps(
            {
                "status": payload["status"],
                "ledger_and_solvency_status": core["ledger_and_solvency_status"],
                "core_digest": payload["core_digest"],
            },
            ensure_ascii=False,
        )
    )


def require_analysis(
    current: dict[str, Any],
    source_manifest: dict[str, Any],
    lock: dict[str, Any],
) -> dict[str, Any]:
    analysis = read_json(ANALYSIS_PATH)
    verify_artifact(analysis, "analysis")
    expected = {
        "artifact": "analysis",
        "status": "ANALYZED_NOT_YET_QUALIFIED",
        "semantic_digest": current["seal"]["semantic_digest"],
        "source_identity": current["source_identity"],
        "source_manifest_digest": source_manifest["canonical_digest"],
        "pre_result_lock_digest": lock["canonical_digest"],
    }
    for key, value in expected.items():
        if analysis.get(key) != value:
            raise StudyError(f"ANALYSIS_CHAIN_CHANGED:{key}")
    core = analysis.get("core")
    if not isinstance(core, dict):
        raise StudyError("ANALYSIS_CORE_MISSING")
    if analysis.get("core_digest") != digest_object(core):
        raise StudyError("ANALYSIS_CORE_DIGEST_CHANGED")
    return analysis


def command_replay(args: argparse.Namespace) -> None:
    root = Path(args.data_root).resolve()
    current, source_manifest, _, lock = require_lock(root)
    analysis = require_analysis(current, source_manifest, lock)
    market = scan_source(root, current["source_identity"])
    if market.actual_binding_digest != source_manifest.get("actual_binding_digest"):
        raise StudyError("REPLAY_ACTUAL_BINDING_CHANGED")
    recomputed = calculate_core(market)
    exact = (
        recomputed == analysis["core"]
        and digest_object(recomputed) == analysis["core_digest"]
    )
    payload = atomic_write_json(
        REPLAY_PATH,
        {
            "artifact": "deterministic_replay",
            "status": "PASS" if exact else "FAIL",
            "semantic_digest": current["seal"]["semantic_digest"],
            "source_identity": current["source_identity"],
            "analysis_digest": analysis["canonical_digest"],
            "analysis_core_digest": analysis["core_digest"],
            "recomputed_core_digest": digest_object(recomputed),
            "exact_core_equality": exact,
            "raw_objects_reopened": True,
            "current_bytes_reverified": True,
        },
    )
    if not exact:
        raise StudyError("DETERMINISTIC_RAW_OBJECT_REPLAY_MISMATCH")
    print(
        json.dumps(
            {
                "status": payload["status"],
                "recomputed_core_digest": payload["recomputed_core_digest"],
            }
        )
    )


def require_replay(current: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
    replay = read_json(REPLAY_PATH)
    verify_artifact(replay, "replay")
    expected = {
        "artifact": "deterministic_replay",
        "status": "PASS",
        "semantic_digest": current["seal"]["semantic_digest"],
        "source_identity": current["source_identity"],
        "analysis_digest": analysis["canonical_digest"],
        "analysis_core_digest": analysis["core_digest"],
        "recomputed_core_digest": analysis["core_digest"],
        "exact_core_equality": True,
        "raw_objects_reopened": True,
        "current_bytes_reverified": True,
    }
    for key, value in expected.items():
        if replay.get(key) != value:
            raise StudyError(f"REPLAY_CHAIN_CHANGED:{key}")
    return replay


def result_decimal(
    core: dict[str, Any],
    period: str,
    scenario: str,
    field: str,
) -> Decimal:
    try:
        raw = core["periods"][period]["scenarios"][scenario][field]
    except (KeyError, TypeError) as error:
        raise StudyError(
            f"MISSING_ECONOMIC_RESULT:{period}:{scenario}:{field}"
        ) from error
    return decimal_value(raw, f"{period}:{scenario}:{field}")


def closed_episodes(core: dict[str, Any], period: str, scenario: str = "base") -> int:
    try:
        value = core["periods"][period]["scenarios"][scenario]["closed_episodes"]
    except (KeyError, TypeError) as error:
        raise StudyError(f"MISSING_EPISODE_COUNT:{period}:{scenario}") from error
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise StudyError(f"INVALID_EPISODE_COUNT:{period}:{scenario}")
    return value


def economic_gates(core: dict[str, Any]) -> dict[str, bool]:
    gates = {
        "full_base_strictly_above_bh": (
            result_decimal(core, "full", "base", "strategy_terminal")
            > result_decimal(core, "full", "base", "bh_terminal")
        ),
        "full_stress_strictly_above_bh": (
            result_decimal(core, "full", "stress", "strategy_terminal")
            > result_decimal(core, "full", "stress", "bh_terminal")
        ),
        "full_stress_relative_min_inclusive": (
            result_decimal(core, "full", "stress", "relative_to_bh") >= Decimal("0.05")
        ),
        "full_base_hourly_mdd_not_worse": (
            result_decimal(core, "full", "base", "strategy_maximum_drawdown")
            >= result_decimal(core, "full", "base", "bh_maximum_drawdown")
        ),
        "full_stress_hourly_mdd_not_worse": (
            result_decimal(core, "full", "stress", "strategy_maximum_drawdown")
            >= result_decimal(core, "full", "stress", "bh_maximum_drawdown")
        ),
        "development_stress_relative_strictly_positive": (
            result_decimal(
                core,
                "development_context",
                "stress",
                "relative_to_bh",
            )
            > ZERO
        ),
        "evaluation_stress_relative_strictly_positive": (
            result_decimal(
                core,
                "evaluation_context",
                "stress",
                "relative_to_bh",
            )
            > ZERO
        ),
        "recent_base_relative_nonnegative": (
            result_decimal(core, "recent_context", "base", "relative_to_bh") >= ZERO
        ),
        "full_stress_episode_increment_median_strictly_positive": (
            result_decimal(
                core,
                "full",
                "stress",
                "episode_increment_median",
            )
            > ZERO
        ),
        "full_stress_positive_episode_fraction_min_inclusive": (
            result_decimal(
                core,
                "full",
                "stress",
                "positive_episode_fraction",
            )
            >= Decimal("0.50")
        ),
    }
    if tuple(gates) != ECONOMIC_GATE_NAMES:
        raise StudyError("ECONOMIC_GATE_SET_OR_ORDER_CHANGED")
    return gates


def command_qualify(args: argparse.Namespace) -> None:
    root = Path(args.data_root).resolve()
    current, source_manifest, _, lock = require_lock(root)
    analysis = require_analysis(current, source_manifest, lock)
    replay = require_replay(current, analysis)

    market = scan_source(root, current["source_identity"])
    if market.actual_binding_digest != source_manifest.get("actual_binding_digest"):
        raise StudyError("QUALIFY_ACTUAL_BINDING_CHANGED")
    independently_recomputed = calculate_core(market)
    if independently_recomputed != analysis["core"]:
        raise StudyError("QUALIFY_RAW_OBJECT_RECOMPUTE_MISMATCH")
    core = independently_recomputed
    ledger_pass = core.get("ledger_and_solvency_status") == "PASS"
    sample_gates: dict[str, bool | None]
    gates: dict[str, bool | None]
    failed_prerequisites: list[str] = []
    if not ledger_pass:
        sample_gates = {
            "recent_closed_episodes_min_1": None,
            "full_closed_episodes_min_10": None,
            "evaluation_closed_episodes_min_2": None,
        }
        gates = {name: None for name in ECONOMIC_GATE_NAMES}
        conclusion = "INSUFFICIENT_EVIDENCE"
        passed = False
        failed_prerequisites.append("ledger_and_solvency")
    else:
        sample_gates = {
            "recent_closed_episodes_min_1": (
                closed_episodes(core, "recent_context") >= 1
            ),
            "full_closed_episodes_min_10": (closed_episodes(core, "full") >= 10),
            "evaluation_closed_episodes_min_2": (
                closed_episodes(core, "evaluation_context") >= 2
            ),
        }
        failed_samples = [
            name for name, value in sample_gates.items() if value is False
        ]
        if failed_samples:
            gates = {name: None for name in ECONOMIC_GATE_NAMES}
            conclusion = "INSUFFICIENT_EVIDENCE"
            passed = False
            failed_prerequisites.extend(failed_samples)
        else:
            evaluated = economic_gates(core)
            gates = dict(evaluated)
            passed = all(evaluated.values())
            conclusion = (
                "SUPPORTS_WITHIN_EXPOSED_HISTORY_FOR_SEPARATELY_"
                "AUTHORIZED_DEMO_OR_PAPER_FORWARD_VALIDATION_ONLY"
                if passed
                else "DOES_NOT_SUPPORT"
            )

    payload = atomic_write_json(
        GATE_PATH,
        {
            "artifact": "gate_decision",
            "status": "PASS" if passed else "FAIL",
            "conclusion": conclusion,
            "semantic_digest": current["seal"]["semantic_digest"],
            "source_identity": current["source_identity"],
            "analysis_digest": analysis["canonical_digest"],
            "analysis_core_digest": analysis["core_digest"],
            "replay_digest": replay["canonical_digest"],
            "qualification_recompute_digest": digest_object(core),
            "prerequisites": {
                "semantic_seal": True,
                "current_source_bytes_match_fetch_manifest": True,
                "source_preflight": True,
                "pre_result_lock": True,
                "deterministic_replay": True,
                "qualification_raw_object_recompute": True,
                "ledger_and_solvency": ledger_pass,
            },
            "sample_sufficiency": sample_gates,
            "failed_prerequisites": failed_prerequisites,
            "economic_gates": gates,
            "failed_economic_gates": [
                name for name, value in gates.items() if value is False
            ],
            "claim_limit": (
                "Any PASS is exposed-history support only for separately "
                "authorized Demo/paper forward validation."
            ),
            "product_demo_account_capital_order_effects": "NONE",
        },
    )
    print(
        json.dumps(
            {
                "status": payload["status"],
                "conclusion": payload["conclusion"],
                "failed_prerequisites": payload["failed_prerequisites"],
                "failed_economic_gates": payload["failed_economic_gates"],
            },
            ensure_ascii=False,
        )
    )


def synthetic_kline_row(
    opened: datetime,
    *,
    opened_price: Decimal = Decimal("100"),
    high: Decimal = Decimal("101"),
    low: Decimal = Decimal("99"),
    close: Decimal = Decimal("100"),
    microseconds: bool = False,
) -> list[str]:
    if opened.tzinfo != UTC:
        raise StudyError("SYNTHETIC_TIMESTAMP_MUST_BE_UTC")
    units = 1_000_000 if microseconds else 1_000
    raw = int(opened.timestamp()) * units + (
        opened.microsecond if microseconds else opened.microsecond // 1_000
    )
    close_raw = raw + 3600 * units - 1
    return [
        str(raw),
        decimal_text(opened_price),
        decimal_text(high),
        decimal_text(low),
        decimal_text(close),
        "1",
        str(close_raw),
        "1",
        "1",
        "1",
        "1",
        "0",
    ]


def synthetic_funding_row(
    timestamp: datetime,
    interval: int,
    rate: Decimal,
    *,
    microseconds: bool = False,
) -> list[str]:
    units = 1_000_000 if microseconds else 1_000
    raw = int(timestamp.timestamp()) * units
    return [str(raw), str(interval), decimal_text(rate)]


def synthetic_event(
    timestamp: datetime, rate: Decimal, interval: int = 1
) -> FundingEvent:
    return FundingEvent(
        timestamp=timestamp,
        interval_hours=interval,
        rate=rate,
        source_object=expected_object_for_key("funding", timestamp),
    )


def synthetic_market(
    start: datetime,
    end: datetime,
    funding: dict[datetime, FundingEvent],
    *,
    low_overrides: dict[datetime, Decimal] | None = None,
) -> MarketData:
    overrides = low_overrides or {}
    bars: dict[datetime, Bar] = {}
    mark: dict[datetime, Bar] = {}
    for timestamp in hour_grid(start, end):
        bars[timestamp] = Bar(
            Decimal("100"),
            Decimal("101"),
            Decimal("99"),
            Decimal("100"),
        )
        low = overrides.get(timestamp, Decimal("99"))
        mark[timestamp] = Bar(
            Decimal("100"),
            max(Decimal("101"), low),
            low,
            Decimal("100"),
        )
    return MarketData(
        spot=dict(bars),
        contract=dict(bars),
        mark=mark,
        funding=funding,
        source_identity="SYNTHETIC_NO_MARKET_SOURCE",
        actual_binding_digest="SYNTHETIC_BINDINGS",
        source_reports={},
    )


def command_self_check(_: argparse.Namespace) -> None:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint(checkpoint, draft=True)
    if len(MONTHS) != 66 or len(EXPECTED_SOURCE_OBJECTS) != 264:
        raise StudyError("FROZEN_SOURCE_OBJECT_COUNT_SELF_CHECK_FAILED")
    expected_manifest_paths = {
        path
        for item in EXPECTED_SOURCE_OBJECTS
        for path in (
            item["relative_path"],
            item["checksum_relative_path"],
        )
    }
    if len(expected_manifest_paths) != 528:
        raise StudyError("SOURCE_MANIFEST_PATH_COUNT_SELF_CHECK_FAILED")
    if {item["cadence"] for item in EXPECTED_SOURCE_OBJECTS} != {"monthly"}:
        raise StudyError("NONMONTHLY_SOURCE_OBJECT_SELF_CHECK_FAILED")
    for kind in ("spot", "contract", "mark"):
        terminal_source = expected_object_for_key(kind, FULL_END)
        if terminal_source != (f"raw/{kind}/monthly/BTCUSDT-1h-2026-06.zip"):
            raise StudyError("TERMINAL_MONTHLY_PRICE_BINDING_SELF_CHECK_FAILED")
        terminal_scanner = KlineScanner(kind, {FULL_END: terminal_source})
        terminal_scanner.consume(
            synthetic_kline_row(FULL_END),
            terminal_source,
            f"synthetic:{kind}:terminal-monthly",
        )
        if terminal_scanner.require_pass()["terminal_monthly_key_verified"] is not True:
            raise StudyError("TERMINAL_MONTHLY_PRICE_CONSUMPTION_SELF_CHECK_FAILED")
    if expected_object_for_key("funding", FINAL_FUNDING_KEY) != (
        "raw/funding/monthly/BTCUSDT-fundingRate-2026-06.zip"
    ):
        raise StudyError("TERMINAL_MONTHLY_FUNDING_BINDING_SELF_CHECK_FAILED")
    terminal_funding_scanner = FundingScanner(
        {
            "terminal": (
                FINAL_FUNDING_KEY - timedelta(hours=8),
                FULL_END,
            )
        },
        FINAL_FUNDING_KEY - timedelta(hours=8),
        FULL_END,
    )
    terminal_funding_scanner.consume(
        synthetic_funding_row(FINAL_FUNDING_KEY, 8, ZERO),
        expected_object_for_key("funding", FINAL_FUNDING_KEY),
        "synthetic:funding:terminal-monthly",
    )
    if (
        terminal_funding_scanner.require_pass()["terminal_monthly_key_verified"]
        is not True
    ):
        raise StudyError("TERMINAL_MONTHLY_FUNDING_CONSUMPTION_SELF_CHECK_FAILED")

    key = datetime(2024, 3, 1, 12, tzinfo=UTC)
    expected_source = expected_object_for_key("spot", key)
    scanner = KlineScanner("spot", {key: expected_source})
    scanner.consume(
        synthetic_kline_row(key),
        expected_source,
        "synthetic:valid-ms",
    )
    unrelated = key + timedelta(minutes=30)
    invalid_unconsumed = synthetic_kline_row(unrelated)
    invalid_unconsumed[1] = "NaN"
    scanner.consume(
        invalid_unconsumed,
        expected_source,
        "synthetic:invalid-unconsumed",
    )
    report = scanner.require_pass()
    if report["diagnostics"]["diagnostic_issue_count"] != 1:
        raise StudyError("NONCONSUMED_KLINE_DIAGNOSTIC_BOUNDARY_SELF_CHECK_FAILED")
    microsecond_bar, microsecond_error = parse_bar(
        synthetic_kline_row(key, microseconds=True),
        parse_epoch(synthetic_kline_row(key, microseconds=True)[0]),
    )
    if microsecond_bar is None or microsecond_error is not None:
        raise StudyError("MICROSECOND_KLINE_SELF_CHECK_FAILED")

    mismatch = KlineScanner("spot", {key: expected_source})
    mismatch.consume(
        synthetic_kline_row(key),
        expected_object_for_key("contract", key),
        "synthetic:wrong-object",
    )
    if mismatch.report()["strict_issue_count"] == 0:
        raise StudyError("SOURCE_MISMATCH_STOP_SELF_CHECK_FAILED")
    duplicate = KlineScanner("spot", {key: expected_source})
    duplicate.consume(
        synthetic_kline_row(key),
        expected_source,
        "synthetic:duplicate-1",
    )
    duplicate.consume(
        synthetic_kline_row(key),
        expected_source,
        "synthetic:duplicate-2",
    )
    if duplicate.report()["strict_issue_count"] == 0:
        raise StudyError("DUPLICATE_KEY_STOP_SELF_CHECK_FAILED")

    funding_start = datetime(2024, 1, 1, 1, tzinfo=UTC)
    funding_end = datetime(2024, 1, 2, 1, tzinfo=UTC)
    funding_scanner = FundingScanner(
        {"synthetic": (funding_start, funding_end)},
        funding_start,
        funding_end,
    )
    funding_times = (
        (datetime(2024, 1, 1, 8, tzinfo=UTC), 8),
        (datetime(2024, 1, 1, 12, tzinfo=UTC), 4),
        (datetime(2024, 1, 1, 16, tzinfo=UTC), 4),
        (datetime(2024, 1, 1, 20, tzinfo=UTC), 4),
        (datetime(2024, 1, 2, 0, tzinfo=UTC), 4),
    )
    for index, (timestamp, interval) in enumerate(funding_times):
        funding_scanner.consume(
            synthetic_funding_row(
                timestamp,
                interval,
                Decimal("-0.0001") if index == 0 else ZERO,
                microseconds=index == 1,
            ),
            expected_object_for_key("funding", timestamp),
            f"synthetic:funding:{index}",
        )
    funding_report = funding_scanner.require_pass()
    if funding_report["period_event_counts"]["synthetic"] != 5:
        raise StudyError("VARIABLE_FUNDING_INTERVAL_SELF_CHECK_FAILED")
    bad_funding = FundingScanner(
        {"synthetic": (funding_start, funding_end)},
        funding_start,
        funding_end,
    )
    bad_funding.consume(
        synthetic_funding_row(
            funding_start + timedelta(hours=7, minutes=1),
            8,
            ZERO,
        ),
        expected_object_for_key("funding", funding_start + timedelta(hours=7)),
        "synthetic:nonexact-funding",
    )
    if bad_funding.report()["strict_issue_count"] == 0:
        raise StudyError("NONEXACT_FUNDING_STOP_SELF_CHECK_FAILED")

    start = datetime(2024, 3, 1, 0, tzinfo=UTC)
    end = datetime(2024, 3, 1, 10, tzinfo=UTC)
    rates = {
        start + timedelta(hours=1): Decimal("-0.001"),
        start + timedelta(hours=2): Decimal("-0.001"),
        start + timedelta(hours=3): Decimal("-0.001"),
        start + timedelta(hours=4): Decimal("0.001"),
        start + timedelta(hours=5): Decimal("0.001"),
        start + timedelta(hours=6): Decimal("0.001"),
    }
    events = {
        timestamp: synthetic_event(timestamp, rate) for timestamp, rate in rates.items()
    }
    schedule = build_schedule(events, start, end)
    if [(action.timestamp, action.kind) for action in schedule.actions] != [
        (start + timedelta(hours=3), "ENTER_PERP"),
        (start + timedelta(hours=6), "EXIT_PERP"),
    ]:
        raise StudyError("TWO_CONFIRMATION_SCHEDULE_SELF_CHECK_FAILED")
    if schedule.discarded_same_hour_triggers != 2:
        raise StudyError("OLD_PENDING_TRIGGER_DISCARD_SELF_CHECK_FAILED")
    flat_market = synthetic_market(start, end, events)
    simulated = simulate_period(flat_market, schedule, SCENARIOS[0], start, end)
    if (
        simulated["closed_episodes"] != 1
        or simulated["paid_funding_event_count"] != 3
        or simulated["action_digest"] != schedule.payload()["action_digest"]
    ):
        raise StudyError("SYNTHETIC_LEDGER_SELF_CHECK_FAILED")
    if simulated["initial_post_cost_equity"] != decimal_text(
        ONE / (ONE + SCENARIOS[0].cost_rate)
    ):
        raise StudyError("INITIAL_Q0_ROOT_SELF_CHECK_FAILED")

    forced_events = {
        start + timedelta(hours=1): synthetic_event(
            start + timedelta(hours=1), Decimal("-0.001")
        ),
        start + timedelta(hours=2): synthetic_event(
            start + timedelta(hours=2), Decimal("-0.001")
        ),
    }
    forced = build_schedule(forced_events, start, end)
    if (
        forced.actions[-1].timestamp != end
        or forced.actions[-1].reason != "terminal_forced"
        or sum(action.kind == "EXIT_PERP" for action in forced.actions) != 1
    ):
        raise StudyError("TERMINAL_FORCED_EXIT_SELF_CHECK_FAILED")
    terminal_entry_end = start + timedelta(hours=3)
    terminal_entry = build_schedule(forced_events, start, terminal_entry_end)
    if terminal_entry.actions or terminal_entry.ignored_terminal_entries != 1:
        raise StudyError("TERMINAL_ENTRY_FORBIDDEN_SELF_CHECK_FAILED")

    merged_events = dict(forced_events)
    merged_events[start + timedelta(hours=4)] = synthetic_event(
        start + timedelta(hours=4), Decimal("0.001")
    )
    merged_events[start + timedelta(hours=5)] = synthetic_event(
        start + timedelta(hours=5), Decimal("0.001")
    )
    merged_end = start + timedelta(hours=6)
    merged = build_schedule(merged_events, start, merged_end)
    if (
        merged.actions[-1].timestamp != merged_end
        or merged.actions[-1].reason != "two_nonnegative_funding_confirmations"
        or len([action for action in merged.actions if action.kind == "EXIT_PERP"]) != 1
    ):
        raise StudyError("TERMINAL_PENDING_EXIT_MERGE_SELF_CHECK_FAILED")

    risk_events = dict(forced_events)
    risk_time = start + timedelta(hours=4)
    risk_events[risk_time] = synthetic_event(risk_time, Decimal("0.30"))
    risk_schedule = build_schedule(risk_events, start, end)
    risk_market = synthetic_market(
        start,
        end,
        risk_events,
        low_overrides={risk_time: Decimal("99")},
    )
    try:
        simulate_period(risk_market, risk_schedule, SCENARIOS[0], start, end)
    except LedgerPrerequisiteError as error:
        if "mark-low" not in str(error):
            raise
    else:
        raise StudyError("MARK_LOW_BUFFER_STOP_SELF_CHECK_FAILED")

    mdd = maximum_drawdown(
        [
            ONE,
            Decimal("0.9"),
            Decimal("1.1"),
            Decimal("0.88"),
        ]
    )
    if mdd != Decimal("-0.2"):
        raise StudyError("NONPOSITIVE_MDD_SELF_CHECK_FAILED")
    if standard_median(
        [Decimal("1"), Decimal("3"), Decimal("2"), Decimal("4")]
    ) != Decimal("2.5"):
        raise StudyError("EVEN_MEDIAN_SELF_CHECK_FAILED")

    print(
        json.dumps(
            {
                "status": "PASS",
                "market_data_used": False,
                "market_outcomes_computed": False,
                "checkpoint_semantic_digest": (EXPECTED_CHECKPOINT_SEMANTIC_DIGEST),
                "expected_archives": len(EXPECTED_SOURCE_OBJECTS),
                "expected_zip_and_checksum_objects": 528,
                "expected_price_binding_digest": (expected_price_binding_digest()),
                "state_machine_synthetic_cases": 4,
                "exact_initial_spot_root_checked": True,
                "exact_1x_entry_root_checked": True,
                "signed_funding_basis_pnl_domain_preserved": True,
                "mdd_nonpositive_convention_checked": True,
                "kline_nonconsumed_anomalies_are_diagnostic": True,
                "funding_variable_interval_checked": True,
                "terminal_monthly_actual_consumption_contract_checked": True,
                "economic_gate_count": len(ECONOMIC_GATE_NAMES),
            },
            ensure_ascii=False,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Outcome-free transport-v2 study for the BTC negative-funding "
            "spot/perpetual substitution overlay."
        )
    )
    parser.add_argument(
        "command",
        choices=(
            "self-check",
            "seal",
            "fetch",
            "preflight",
            "lock",
            "analyze",
            "replay",
            "qualify",
        ),
    )
    parser.add_argument(
        "--data-root",
        default=str(DEFAULT_DATA_ROOT),
        help="external immutable raw-source root",
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    commands = {
        "self-check": command_self_check,
        "seal": command_seal,
        "fetch": command_fetch,
        "preflight": command_preflight,
        "lock": command_lock,
        "analyze": command_analyze,
        "replay": command_replay,
        "qualify": command_qualify,
    }
    try:
        commands[args.command](args)
    except StudyError as error:
        payload: dict[str, Any] = {
            "status": "ERROR",
            "error_type": type(error).__name__,
            "error": str(error),
        }
        report = getattr(error, "report", None)
        if isinstance(report, dict):
            payload["report"] = report
        print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
