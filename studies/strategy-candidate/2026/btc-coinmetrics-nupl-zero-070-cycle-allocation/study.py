from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, getcontext
from pathlib import Path
from typing import Any, Callable, Iterable


getcontext().prec = 80
getcontext().rounding = ROUND_HALF_EVEN

HERE = Path(__file__).resolve().parent
CHECKPOINT_PATH = HERE / "checkpoint.json"
SEAL_PATH = HERE / "seal.json"
EVIDENCE_PATH = HERE / "evidence"
RAW_PATH = EVIDENCE_PATH / "raw"
MANIFEST_PATH = EVIDENCE_PATH / "source_manifest.json"
PREFLIGHT_PATH = EVIDENCE_PATH / "preflight.json"
LOCK_PATH = EVIDENCE_PATH / "pre_result_lock.json"
RESULT_PATH = EVIDENCE_PATH / "result.json"
REPLAY_PATH = EVIDENCE_PATH / "replay.json"
GATE_PATH = EVIDENCE_PATH / "gate_decision.json"
DIAGNOSTICS_PATH = EVIDENCE_PATH / "diagnostics.json"
RESULT_NOTE_PATH = HERE / "result.md"
UTC = timezone.utc
DAY = timedelta(days=1)
EXPECTED_SEMANTIC_DIGEST = (
    "a378f81b13f479452b6a0428772488f40669457398ea9d9c8f805963fa5356c5"
)
SEMANTIC_FILES = ("README.md", "sources.md", "preregistration.md", "study.py")
USER_AGENT = "Halpha-research/1.0"
REQUIRED_ROW_FIELDS = {"asset", "time", "CapMVRVCur", "PriceUSD"}
OPTIONAL_STATUS_FIELDS = {
    "CapMVRVCur-status",
    "CapMVRVCur-status-time",
    "PriceUSD-status",
    "PriceUSD-status-time",
}
ALLOWED_STATUS_VALUES = {"flash", "reviewed", "revised"}
DAILY_LABEL_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T00:00:00\.000000000Z$"
)
UTC_RFC3339_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z$"
)


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest_object(value: object) -> str:
    return digest_bytes(canonical_json(value))


def without_digest(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if key != "canonical_digest"}


def checkpoint_semantics(value: dict[str, Any]) -> dict[str, Any]:
    return {
        key: item
        for key, item in value.items()
        if key not in {"status", "sealed_at_utc", "canonical_digest"}
    }


def unique_object_main(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    output: dict[str, Any] = {}
    for key, value in pairs:
        if key in output:
            raise RuntimeError(f"DUPLICATE_JSON_KEY:{key}")
        output[key] = value
    return output


def unique_object_replay(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    replay_object: dict[str, Any] = {}
    for replay_key, replay_value in pairs:
        if replay_key in replay_object:
            raise RuntimeError(f"REPLAY_DUPLICATE_JSON_KEY:{replay_key}")
        replay_object[replay_key] = replay_value
    return replay_object


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink():
        raise RuntimeError(f"REGULAR_JSON_FILE_REQUIRED:{path}")
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle, object_pairs_hook=unique_object_main)
    if not isinstance(value, dict):
        raise RuntimeError(f"JSON_OBJECT_REQUIRED:{path}")
    return value


def verify_artifact(value: dict[str, Any], label: str) -> None:
    if value.get("canonical_digest") != digest_object(without_digest(value)):
        raise RuntimeError(f"CANONICAL_DIGEST_MISMATCH:{label}")


def atomic_write_bytes(path: Path, raw: bytes, *, replace: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not replace:
        raise RuntimeError(f"IMMUTABLE_ARTIFACT_EXISTS:{path}")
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
            raise RuntimeError(f"IMMUTABLE_ARTIFACT_EXISTS:{path}")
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


def write_result_note(
    *,
    conclusion: str,
    stage: str,
    identity_ok: bool,
    exact_replay: bool | None,
    gates: dict[str, bool] | None,
    boundary: str,
) -> None:
    lines = [
        "# BTC Coin Metrics NUPL 0 / 0.70 周期仓位复现",
        "",
        f"- 结论：`{conclusion}`",
        f"- 决策阶段：`{stage}`",
        f"- 来源与结构身份：`{'PASS' if identity_ok else 'FAIL'}`",
        (
            "- 独立重放：`NOT_RUN`"
            if exact_replay is None
            else f"- 独立重放：`{'EXACT_MATCH' if exact_replay else 'MISMATCH'}`"
        ),
    ]
    if gates is not None:
        lines.extend(["", "## 冻结门", ""])
        lines.extend(
            f"- `{name}`：`{'PASS' if passed else 'FAIL'}`"
            for name, passed in sorted(gates.items())
        )
    lines.extend(
        [
            "",
            "## 证据边界",
            "",
            boundary,
            "",
            "本文不包含门前隐藏的阈值日期、交易日期、单笔收益或信号数值；"
            "固定诊断仅在 qualification 后由 `diagnostics` 命令生成。",
            "",
        ]
    )
    atomic_write_bytes(RESULT_NOTE_PATH, "\n".join(lines).encode("utf-8"))


def decimal_string(value: Decimal) -> str:
    if not value.is_finite():
        raise RuntimeError("NONFINITE_DECIMAL")
    if value == 0:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"-0", ""} else text


def parse_decimal(value: object, label: str) -> Decimal:
    if not isinstance(value, str):
        raise RuntimeError(f"DECIMAL_STRING_REQUIRED:{label}")
    try:
        parsed = Decimal(value)
    except InvalidOperation as error:
        raise RuntimeError(f"INVALID_DECIMAL:{label}") from error
    if not parsed.is_finite() or parsed <= 0:
        raise RuntimeError(f"POSITIVE_FINITE_DECIMAL_REQUIRED:{label}")
    return parsed


def environment_identity() -> dict[str, str]:
    return {
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "python_executable_name": Path(sys.executable).name,
        "platform": platform.platform(),
        "decimal_precision": str(getcontext().prec),
        "decimal_rounding": getcontext().rounding,
    }


def validate_checkpoint(checkpoint: dict[str, Any], *, draft: bool | None) -> None:
    semantic_digest = digest_object(checkpoint_semantics(checkpoint))
    if semantic_digest != EXPECTED_SEMANTIC_DIGEST:
        raise RuntimeError(
            f"CHECKPOINT_SEMANTIC_DIGEST_MISMATCH:{semantic_digest}"
        )
    if draft is True:
        if checkpoint.get("status") != "DRAFT_UNSEALED_NO_OUTCOME_READ":
            raise RuntimeError("CHECKPOINT_NOT_DRAFT")
        if checkpoint.get("sealed_at_utc") is not None:
            raise RuntimeError("DRAFT_HAS_SEALED_TIME")
        if checkpoint.get("canonical_digest") != "PENDING":
            raise RuntimeError("DRAFT_DIGEST_NOT_PENDING")
    elif draft is False:
        if checkpoint.get("status") != "SEALED_BEFORE_OUTCOME_READ":
            raise RuntimeError("CHECKPOINT_NOT_SEALED")
        if not isinstance(checkpoint.get("sealed_at_utc"), str):
            raise RuntimeError("SEALED_TIME_MISSING")
        if checkpoint.get("canonical_digest") != digest_object(
            without_digest(checkpoint)
        ):
            raise RuntimeError("CHECKPOINT_CANONICAL_DIGEST_MISMATCH")

    data = checkpoint["data"]
    if data["metrics"] != ["CapMVRVCur", "PriceUSD"]:
        raise RuntimeError("METRIC_ORDER_CHANGED")
    if (
        data["frequency"] != "1d"
        or data["asset"] != "btc"
        or data["status"] != "all"
        or data["start_inclusive"] is not True
        or data["end_inclusive"] is not True
        or data["timezone"] != "UTC"
    ):
        raise RuntimeError("DATA_IDENTITY_CHANGED")
    if data["optional_status_fields"] != sorted(OPTIONAL_STATUS_FIELDS):
        raise RuntimeError("OPTIONAL_STATUS_FIELD_CONTRACT_CHANGED")
    if data["optional_status_policy"] != (
        "if present, -status must be one of flash/reviewed/revised and "
        "-status-time must be a valid UTC RFC3339 string; these fields are "
        "raw-bound metadata only and never enter signals, prices, returns or gates"
    ):
        raise RuntimeError("OPTIONAL_STATUS_POLICY_CHANGED")
    if checkpoint["signal"]["buy_comparison"] != "CapMVRVCur < 1":
        raise RuntimeError("BUY_RULE_CHANGED")
    if checkpoint["signal"]["sell_comparison"] != "3 * CapMVRVCur >= 10":
        raise RuntimeError("SELL_RULE_CHANGED")
    if checkpoint["signal"]["daily_event_order"] != [
        "execute an action scheduled for row D at PriceUSD_D and clear pending",
        "record row-D close equity and post-execution BTC exposure",
        "if pending is empty, evaluate CapMVRVCur_D exactly once against the "
        "post-execution position and schedule D plus scenario lag",
    ]:
        raise RuntimeError("DAILY_EVENT_ORDER_CHANGED")
    windows = checkpoint["windows"]
    if set(windows) != {"EARLIEST_AVAILABLE", "PAPER_START_EXTENDED"}:
        raise RuntimeError("WINDOW_IDENTITY_CHANGED")
    if checkpoint["window_interpretation"] != (
        "overlapping start-date sensitivity checks, not independent samples"
    ):
        raise RuntimeError("WINDOW_INTERPRETATION_CHANGED")
    earliest = windows["EARLIEST_AVAILABLE"]
    if earliest != [data["start_time"], data["end_time"]]:
        raise RuntimeError("EARLIEST_WINDOW_NOT_FULL_DATA")
    for scenario in ("base", "stress"):
        item = checkpoint["scenarios"][scenario]
        if int(item["execution_price_label_offset_days"]) not in {1, 2}:
            raise RuntimeError("SCENARIO_LAG_CHANGED")
        cost = Decimal(item["cost_per_transition"])
        if cost < 0 or cost >= 1:
            raise RuntimeError("INVALID_TRANSITION_COST")
    expected_gate_keys = {
        "source_and_replay_identity",
        "earliest_base_relative_min_inclusive",
        "earliest_stress_relative_min_inclusive",
        "paper_start_extended_base_relative_min_inclusive",
        "paper_start_extended_stress_relative_min_inclusive",
        "earliest_stress_mdd_improvement_min_inclusive",
        "paper_start_extended_stress_mdd_improvement_min_inclusive",
        "earliest_stress_completed_trades_min",
        "paper_start_extended_stress_completed_trades_min",
        "earliest_stress_all_completed_trade_returns_strictly_positive",
        "paper_start_extended_stress_all_completed_trade_returns_strictly_positive",
        "earliest_stress_positive_eras_min",
        "earliest_stress_completed_trade_entry_eras_min",
        "earliest_stress_exposure_fraction_min_inclusive",
        "earliest_stress_exposure_fraction_max_inclusive",
        "earliest_stress_positive_trade_count_min",
        "earliest_stress_positive_log_episode_concentration_max_inclusive",
    }
    if set(checkpoint["gates"]) != expected_gate_keys:
        raise RuntimeError("GATE_SET_CHANGED")
    if checkpoint["gates"]["source_and_replay_identity"] is not True:
        raise RuntimeError("SOURCE_AND_REPLAY_IDENTITY_GATE_CHANGED")
    era_cursor = date.fromisoformat(earliest[0])
    for era in checkpoint["eras"]:
        start = date.fromisoformat(era["start"])
        end = date.fromisoformat(era["end"])
        if start != era_cursor or end < start:
            raise RuntimeError("ERA_NOT_CONTIGUOUS")
        era_cursor = end + DAY
    if era_cursor - DAY != date.fromisoformat(earliest[1]):
        raise RuntimeError("ERA_DOES_NOT_COVER_WINDOW")


def reject_seal_pollution(checkpoint: dict[str, Any]) -> None:
    allowed_names = {CHECKPOINT_PATH.name, *SEMANTIC_FILES}
    actual_entries = list(HERE.iterdir())
    unexpected = sorted(
        entry.name for entry in actual_entries if entry.name not in allowed_names
    )
    if unexpected:
        raise RuntimeError(f"PRESEAL_NONWHITELIST_ARTIFACTS:{unexpected}")
    if {entry.name for entry in actual_entries} != allowed_names:
        raise RuntimeError("PRESEAL_REQUIRED_FILE_SET_INCOMPLETE")
    if any(not entry.is_file() or entry.is_symlink() for entry in actual_entries):
        raise RuntimeError("PRESEAL_NONFILE_ENTRY")
    if tuple(checkpoint["seal_contract"]["semantic_files"]) != SEMANTIC_FILES:
        raise RuntimeError("PRESEAL_SEMANTIC_FILE_SET_CHANGED")


def seal() -> None:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint(checkpoint, draft=True)
    reject_seal_pollution(checkpoint)
    semantic_files = tuple(checkpoint["seal_contract"]["semantic_files"])
    if semantic_files != SEMANTIC_FILES:
        raise RuntimeError("SEMANTIC_FILE_SET_CHANGED")
    missing = [name for name in semantic_files if not (HERE / name).is_file()]
    if missing:
        raise RuntimeError(f"SEMANTIC_FILE_MISSING:{','.join(missing)}")

    sealed = dict(checkpoint)
    sealed["status"] = "SEALED_BEFORE_OUTCOME_READ"
    sealed["sealed_at_utc"] = utc_now()
    sealed["canonical_digest"] = digest_object(without_digest(sealed))
    checkpoint_raw = (
        json.dumps(
            sealed,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    atomic_write_bytes(CHECKPOINT_PATH, checkpoint_raw, replace=True)
    checkpoint_sha = digest_bytes(checkpoint_raw)
    atomic_write_json(
        SEAL_PATH,
        {
            "artifact": "seal",
            "sealed_at_utc": sealed["sealed_at_utc"],
            "checkpoint_sha256": checkpoint_sha,
            "checkpoint_canonical_digest": sealed["canonical_digest"],
            "checkpoint_semantic_digest": EXPECTED_SEMANTIC_DIGEST,
            "semantic_file_sha256": {
                name: digest_path(HERE / name) for name in semantic_files
            },
            "environment": environment_identity(),
        },
    )
    print("SEALED_BEFORE_OUTCOME_READ")


def verify_seal() -> tuple[dict[str, Any], dict[str, Any]]:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint(checkpoint, draft=False)
    seal_value = read_json(SEAL_PATH)
    verify_artifact(seal_value, "seal")
    if seal_value["checkpoint_sha256"] != digest_path(CHECKPOINT_PATH):
        raise RuntimeError("SEALED_CHECKPOINT_FILE_CHANGED")
    if seal_value["checkpoint_canonical_digest"] != checkpoint["canonical_digest"]:
        raise RuntimeError("SEALED_CHECKPOINT_CANONICAL_CHANGED")
    if seal_value["checkpoint_semantic_digest"] != EXPECTED_SEMANTIC_DIGEST:
        raise RuntimeError("SEALED_SEMANTIC_DIGEST_CHANGED")
    if seal_value["environment"] != environment_identity():
        raise RuntimeError("SEALED_ENVIRONMENT_CHANGED")
    if any(
        (HERE / name).is_symlink() or not (HERE / name).is_file()
        for name in checkpoint["seal_contract"]["semantic_files"]
    ):
        raise RuntimeError("SEALED_SEMANTIC_FILE_NOT_REGULAR")
    expected_files = {
        name: digest_path(HERE / name)
        for name in checkpoint["seal_contract"]["semantic_files"]
    }
    if seal_value["semantic_file_sha256"] != expected_files:
        raise RuntimeError("SEALED_SEMANTIC_FILE_CHANGED")
    return checkpoint, seal_value


def initial_url(checkpoint: dict[str, Any]) -> str:
    data = checkpoint["data"]
    query = urllib.parse.urlencode(
        [
            ("assets", data["asset"]),
            ("metrics", ",".join(data["metrics"])),
            ("frequency", data["frequency"]),
            ("start_time", data["start_time"]),
            ("end_time", data["end_time"]),
            ("start_inclusive", str(data["start_inclusive"]).lower()),
            ("end_inclusive", str(data["end_inclusive"]).lower()),
            ("timezone", data["timezone"]),
            ("status", data["status"]),
            ("paging_from", data["paging_from"]),
            ("page_size", str(data["page_size"])),
        ]
    )
    return f"{data['endpoint']}?{query}"


def validate_page_url(
    url: str, checkpoint: dict[str, Any], *, first: bool
) -> None:
    expected = urllib.parse.urlsplit(checkpoint["data"]["endpoint"])
    actual = urllib.parse.urlsplit(url)
    if (
        actual.scheme != "https"
        or actual.hostname != expected.hostname
        or actual.port is not None
        or actual.username is not None
        or actual.password is not None
        or actual.path != expected.path
        or bool(actual.fragment)
    ):
        raise RuntimeError(f"UNEXPECTED_PAGE_ENDPOINT:{url}")
    if first:
        if url != initial_url(checkpoint):
            raise RuntimeError("FIRST_PAGE_URL_CHANGED")
        return
    query = urllib.parse.parse_qs(actual.query, keep_blank_values=True)
    if query.get("next_page_token") is None or len(query["next_page_token"]) != 1:
        raise RuntimeError("NEXT_PAGE_TOKEN_REQUIRED")
    if not query["next_page_token"][0]:
        raise RuntimeError("EMPTY_NEXT_PAGE_TOKEN")


def request_page(
    url: str, attempts: int = 5
) -> tuple[bytes, list[list[str]], int, str]:
    last_error: Exception | None = None
    for attempt in range(attempts):
        request = urllib.request.Request(
            url,
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
            method="GET",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                status = int(response.status)
                final_url = response.geturl()
                if not 200 <= status < 300:
                    raise RuntimeError(f"HTTP_STATUS_NOT_SUCCESS:{status}")
                if final_url != url:
                    raise RuntimeError("HTTP_REDIRECT_NOT_ALLOWED")
                raw = response.read()
                headers = [
                    [key.lower(), value] for key, value in response.headers.items()
                ]
                return raw, headers, status, final_url
        except (urllib.error.URLError, TimeoutError) as error:
            last_error = error
            if attempt + 1 < attempts:
                time.sleep(min(2**attempt, 8))
    raise RuntimeError("PAGE_REQUEST_FAILED") from last_error


def extract_page_shape(raw: bytes) -> tuple[int, str | None]:
    try:
        value = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=unique_object_main,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("INVALID_PAGE_JSON") from error
    if not isinstance(value, dict) or not isinstance(value.get("data"), list):
        raise RuntimeError("INVALID_PAGE_OBJECT")
    next_url = value.get("next_page_url")
    if next_url is not None and not isinstance(next_url, str):
        raise RuntimeError("INVALID_NEXT_PAGE_URL")
    return len(value["data"]), next_url


def fetch() -> None:
    checkpoint, seal_value = verify_seal()
    if EVIDENCE_PATH.exists():
        raise RuntimeError("EVIDENCE_ALREADY_EXISTS")
    url: str | None = initial_url(checkpoint)
    seen: set[str] = set()
    downloaded: list[tuple[bytes, dict[str, Any]]] = []
    while url is not None:
        if len(downloaded) >= 100:
            raise RuntimeError("PAGINATION_PAGE_LIMIT_EXCEEDED")
        if url in seen:
            raise RuntimeError("PAGINATION_LOOP")
        seen.add(url)
        validate_page_url(url, checkpoint, first=not downloaded)
        raw, headers, http_status, final_url = request_page(url)
        row_count, next_url = extract_page_shape(raw)
        filename = f"page-{len(downloaded):04d}.json"
        downloaded.append(
            (
                raw,
                {
                    "index": len(downloaded),
                    "filename": filename,
                    "request_url": url,
                    "response_headers": headers,
                    "http_status": http_status,
                    "final_url": final_url,
                    "acquired_at_utc": utc_now(),
                    "sha256": digest_bytes(raw),
                    "byte_count": len(raw),
                    "row_count": row_count,
                    "returned_next_page_url": next_url,
                },
            )
        )
        url = next_url

    RAW_PATH.mkdir(parents=True)
    pages: list[dict[str, Any]] = []
    for raw, page in downloaded:
        atomic_write_bytes(RAW_PATH / page["filename"], raw)
        pages.append(page)
    atomic_write_json(
        MANIFEST_PATH,
        {
            "artifact": "source_manifest",
            "seal_digest": seal_value["canonical_digest"],
            "checkpoint_digest": checkpoint["canonical_digest"],
            "first_request_url": initial_url(checkpoint),
            "pages": pages,
            "page_count": len(pages),
        },
    )
    print(f"FETCHED_PAGES={len(pages)}")


def verify_manifest(
    checkpoint: dict[str, Any], seal_value: dict[str, Any]
) -> dict[str, Any]:
    manifest = read_json(MANIFEST_PATH)
    verify_artifact(manifest, "source_manifest")
    if set(manifest) != {
        "artifact",
        "canonical_digest",
        "seal_digest",
        "checkpoint_digest",
        "first_request_url",
        "pages",
        "page_count",
    } or manifest.get("artifact") != "source_manifest":
        raise RuntimeError("MANIFEST_SCHEMA_CHANGED")
    if manifest["seal_digest"] != seal_value["canonical_digest"]:
        raise RuntimeError("MANIFEST_SEAL_MISMATCH")
    if manifest["checkpoint_digest"] != checkpoint["canonical_digest"]:
        raise RuntimeError("MANIFEST_CHECKPOINT_MISMATCH")
    pages = manifest.get("pages")
    if not isinstance(pages, list) or not pages:
        raise RuntimeError("MANIFEST_PAGES_MISSING")
    if manifest.get("page_count") != len(pages) or len(pages) > 100:
        raise RuntimeError("MANIFEST_PAGE_COUNT_CHANGED")
    if manifest["first_request_url"] != initial_url(checkpoint):
        raise RuntimeError("MANIFEST_FIRST_URL_CHANGED")
    expected_raw_names = [f"page-{index:04d}.json" for index in range(len(pages))]
    if (
        not RAW_PATH.is_dir()
        or sorted(entry.name for entry in RAW_PATH.iterdir()) != expected_raw_names
        or any(
            not entry.is_file() or entry.is_symlink()
            for entry in RAW_PATH.iterdir()
        )
    ):
        raise RuntimeError("RAW_DIRECTORY_FILE_SET_CHANGED")
    expected_url = initial_url(checkpoint)
    for index, page in enumerate(pages):
        if not isinstance(page, dict) or set(page) != {
            "index",
            "filename",
            "request_url",
            "response_headers",
            "http_status",
            "final_url",
            "acquired_at_utc",
            "sha256",
            "byte_count",
            "row_count",
            "returned_next_page_url",
        }:
            raise RuntimeError("MANIFEST_PAGE_SCHEMA_CHANGED")
        if page.get("index") != index or page.get("request_url") != expected_url:
            raise RuntimeError("MANIFEST_PAGE_SEQUENCE_CHANGED")
        validate_page_url(expected_url, checkpoint, first=index == 0)
        if (
            not isinstance(page["response_headers"], list)
            or not page["response_headers"]
            or any(
                not isinstance(header, list)
                or len(header) != 2
                or not isinstance(header[0], str)
                or not header[0]
                or header[0] != header[0].lower()
                or not isinstance(header[1], str)
                for header in page["response_headers"]
            )
        ):
            raise RuntimeError("MANIFEST_RESPONSE_HEADERS_INVALID")
        strict_status_time(page["acquired_at_utc"], f"page-{index}:acquired_at")
        if (
            not isinstance(page["http_status"], int)
            or isinstance(page["http_status"], bool)
            or not 200 <= page["http_status"] < 300
            or not isinstance(page["final_url"], str)
            or not isinstance(page["request_url"], str)
            or not isinstance(page["sha256"], str)
            or re.fullmatch(r"[0-9a-f]{64}", page["sha256"]) is None
            or not isinstance(page["byte_count"], int)
            or isinstance(page["byte_count"], bool)
            or page["byte_count"] < 0
            or not isinstance(page["row_count"], int)
            or isinstance(page["row_count"], bool)
            or page["row_count"] < 0
            or (
                page["returned_next_page_url"] is not None
                and not isinstance(page["returned_next_page_url"], str)
            )
        ):
            raise RuntimeError("MANIFEST_PAGE_METADATA_INVALID")
        path = RAW_PATH / page["filename"]
        if page["filename"] != f"page-{index:04d}.json" or not path.is_file():
            raise RuntimeError("MANIFEST_PAGE_FILE_MISSING")
        raw = path.read_bytes()
        if page["sha256"] != digest_bytes(raw) or page["byte_count"] != len(raw):
            raise RuntimeError("RAW_PAGE_IDENTITY_MISMATCH")
        if page["final_url"] != page["request_url"]:
            raise RuntimeError("MANIFEST_FINAL_URL_CHANGED")
        count, next_url = extract_page_shape(raw)
        if count != page["row_count"] or next_url != page["returned_next_page_url"]:
            raise RuntimeError("RAW_PAGE_SHAPE_MISMATCH")
        expected_url = next_url
    if expected_url is not None:
        raise RuntimeError("MANIFEST_PAGINATION_INCOMPLETE")
    return manifest


def strict_timestamp(value: object) -> date:
    if not isinstance(value, str) or DAILY_LABEL_PATTERN.fullmatch(value) is None:
        raise RuntimeError("TIME_STRING_REQUIRED")
    try:
        parsed = date.fromisoformat(value[:10])
    except ValueError as error:
        raise RuntimeError(f"INVALID_TIME_LABEL:{value}") from error
    return parsed


def strict_status_time(value: object, label: str) -> None:
    if not isinstance(value, str) or UTC_RFC3339_PATTERN.fullmatch(value) is None:
        raise RuntimeError(f"STATUS_TIME_RFC3339_REQUIRED:{label}")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise RuntimeError(f"INVALID_STATUS_TIME:{label}") from error
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise RuntimeError(f"STATUS_TIME_NOT_UTC:{label}")


def validate_optional_status_values(
    values: Iterable[tuple[str, object]],
    row_label: object,
) -> None:
    for field, value in values:
        if field.endswith("-status-time"):
            strict_status_time(value, f"{row_label}:{field}")
        elif (
            not isinstance(value, str)
            or value not in ALLOWED_STATUS_VALUES
        ):
            raise RuntimeError(f"INVALID_STATUS_VALUE:{row_label}:{field}")


def page_records_main(raw: bytes) -> list[dict[str, Any]]:
    value = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=unique_object_main,
    )
    records = value["data"]
    if not isinstance(records, list):
        raise RuntimeError("PAGE_DATA_NOT_LIST")
    if not all(isinstance(row, dict) for row in records):
        raise RuntimeError("PAGE_ROW_NOT_OBJECT")
    return records


def page_records_replay(
    raw: bytes,
) -> list[
    tuple[
        object,
        object,
        object,
        object,
        frozenset[str],
        tuple[tuple[str, object], ...],
    ]
]:
    text = raw.decode("utf-8")
    decoder = json.JSONDecoder(
        parse_float=Decimal,
        parse_int=Decimal,
        object_pairs_hook=unique_object_replay,
    )
    value, end = decoder.raw_decode(text)
    if text[end:].strip():
        raise RuntimeError("REPLAY_TRAILING_JSON")
    if not isinstance(value, dict) or not isinstance(value.get("data"), list):
        raise RuntimeError("REPLAY_PAGE_SHAPE")
    output: list[
        tuple[
            object,
            object,
            object,
            object,
            frozenset[str],
            tuple[tuple[str, object], ...],
        ]
    ] = []
    for row in value["data"]:
        if not isinstance(row, dict):
            raise RuntimeError("REPLAY_ROW_NOT_OBJECT")
        output.append(
            (
                row.get("asset"),
                row.get("time"),
                row.get("CapMVRVCur"),
                row.get("PriceUSD"),
                frozenset(row),
                tuple(
                    (key, row[key])
                    for key in sorted(set(row) & OPTIONAL_STATUS_FIELDS)
                ),
            )
        )
    return output


def validate_row(
    asset: object,
    time_value: object,
    mvrv_value: object,
    price_value: object,
) -> tuple[date, Decimal, Decimal]:
    if asset != "btc":
        raise RuntimeError("ROW_ASSET_CHANGED")
    day = strict_timestamp(time_value)
    mvrv = parse_decimal(mvrv_value, f"{day}:CapMVRVCur")
    price = parse_decimal(price_value, f"{day}:PriceUSD")
    return day, mvrv, price


def read_rows(
    manifest: dict[str, Any],
    parser: Callable[[bytes], Iterable[Any]],
    checkpoint: dict[str, Any],
    *,
    replay: bool,
) -> list[tuple[date, Decimal, Decimal]]:
    rows: list[tuple[date, Decimal, Decimal]] = []
    for page in manifest["pages"]:
        parsed = parser((RAW_PATH / page["filename"]).read_bytes())
        for value in parsed:
            if replay:
                (
                    asset,
                    time_value,
                    mvrv_value,
                    price_value,
                    keys,
                    optional_values,
                ) = value
            else:
                keys = set(value)
                asset = value["asset"]
                time_value = value["time"]
                mvrv_value = value["CapMVRVCur"]
                price_value = value["PriceUSD"]
                optional_values = [
                    (key, value[key])
                    for key in sorted(set(keys) & OPTIONAL_STATUS_FIELDS)
                ]
            if not REQUIRED_ROW_FIELDS <= set(keys):
                raise RuntimeError(f"REQUIRED_ROW_FIELDS_MISSING:{sorted(keys)}")
            if set(keys) - (REQUIRED_ROW_FIELDS | OPTIONAL_STATUS_FIELDS):
                raise RuntimeError(f"UNEXPECTED_ROW_FIELDS:{sorted(keys)}")
            validate_optional_status_values(optional_values, time_value)
            rows.append(validate_row(asset, time_value, mvrv_value, price_value))

    start = date.fromisoformat(checkpoint["data"]["start_time"])
    end = date.fromisoformat(checkpoint["data"]["end_time"])
    expected_count = (end - start).days + 1
    if len(rows) != expected_count:
        raise RuntimeError(f"ROW_COUNT_MISMATCH:{len(rows)}:{expected_count}")
    for index, (day, _, _) in enumerate(rows):
        if day != start + timedelta(days=index):
            raise RuntimeError(f"DATE_SEQUENCE_MISMATCH:{day}")
    return rows


def preflight() -> None:
    checkpoint, seal_value = verify_seal()
    if any(
        path.exists()
        for path in (
            PREFLIGHT_PATH,
            LOCK_PATH,
            RESULT_PATH,
            REPLAY_PATH,
            GATE_PATH,
            DIAGNOSTICS_PATH,
            RESULT_NOTE_PATH,
        )
    ):
        raise RuntimeError("PREFLIGHT_ORDER_VIOLATION")
    try:
        manifest = verify_manifest(checkpoint, seal_value)
        rows = read_rows(manifest, page_records_main, checkpoint, replay=False)
    except Exception as error:
        manifest_digest = None
        if MANIFEST_PATH.is_file():
            try:
                candidate = read_json(MANIFEST_PATH)
                verify_artifact(candidate, "source_manifest")
                manifest_digest = candidate["canonical_digest"]
            except Exception:
                manifest_digest = None
        atomic_write_json(
            PREFLIGHT_PATH,
            {
                "artifact": "preflight",
                "status": "FAILED",
                "seal_digest": seal_value["canonical_digest"],
                "checkpoint_digest": checkpoint["canonical_digest"],
                "manifest_digest": manifest_digest,
                "failure_code": str(error).splitlines()[0][:500],
                "outcome_calculation_performed": False,
            },
        )
        write_result_note(
            conclusion="CANNOT_DETERMINE",
            stage="PREFLIGHT",
            identity_ok=False,
            exact_replay=None,
            gates=None,
            boundary=(
                "来源、分页、完整日期或字段结构未闭合；未计算信号、收益、"
                "交易日期或经济门，且不得通过删行、填充或换源继续。"
            ),
        )
        raise RuntimeError("PREFLIGHT_FAILED_CANNOT_DETERMINE") from error
    atomic_write_json(
        PREFLIGHT_PATH,
        {
            "artifact": "preflight",
            "status": "PASSED",
            "seal_digest": seal_value["canonical_digest"],
            "checkpoint_digest": checkpoint["canonical_digest"],
            "manifest_digest": manifest["canonical_digest"],
            "row_count": len(rows),
            "first_date": rows[0][0].isoformat(),
            "last_date": rows[-1][0].isoformat(),
            "unique_consecutive_daily_rows": True,
            "required_fields_positive_finite": True,
            "optional_status_fields_validated": True,
            "optional_status_fields_policy": checkpoint["data"][
                "optional_status_policy"
            ],
            "outcome_calculation_performed": False,
        },
    )
    print("PREFLIGHT_OK_NO_OUTCOME_CALCULATION")


def verify_preflight(
    checkpoint: dict[str, Any],
    seal_value: dict[str, Any],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    value = read_json(PREFLIGHT_PATH)
    verify_artifact(value, "preflight")
    expected = {
        "seal_digest": seal_value["canonical_digest"],
        "checkpoint_digest": checkpoint["canonical_digest"],
        "manifest_digest": manifest["canonical_digest"],
    }
    for key, item in expected.items():
        if value.get(key) != item:
            raise RuntimeError(f"PREFLIGHT_BINDING_MISMATCH:{key}")
    if value.get("status") != "PASSED":
        raise RuntimeError("PREFLIGHT_NOT_PASSED")
    if value.get("outcome_calculation_performed") is not False:
        raise RuntimeError("PREFLIGHT_OUTCOME_FLAG_CHANGED")
    if (
        value.get("optional_status_fields_validated") is not True
        or value.get("optional_status_fields_policy")
        != checkpoint["data"]["optional_status_policy"]
    ):
        raise RuntimeError("PREFLIGHT_STATUS_FIELD_POLICY_CHANGED")
    return value


def configuration_digest(checkpoint: dict[str, Any]) -> str:
    return digest_object(
        {
            "data": checkpoint["data"],
            "signal": checkpoint["signal"],
            "scenarios": checkpoint["scenarios"],
            "benchmark": checkpoint["benchmark"],
            "windows": checkpoint["windows"],
            "eras": checkpoint["eras"],
            "metrics": checkpoint["metrics"],
            "gates": checkpoint["gates"],
            "precision": checkpoint["precision"],
            "external_anchor": checkpoint["external_anchor"],
        }
    )


def lock() -> None:
    checkpoint, seal_value = verify_seal()
    manifest = verify_manifest(checkpoint, seal_value)
    preflight_value = verify_preflight(checkpoint, seal_value, manifest)
    if any(
        path.exists()
        for path in (
            LOCK_PATH,
            RESULT_PATH,
            REPLAY_PATH,
            GATE_PATH,
            DIAGNOSTICS_PATH,
            RESULT_NOTE_PATH,
        )
    ):
        raise RuntimeError("LOCK_ORDER_VIOLATION")
    atomic_write_json(
        LOCK_PATH,
        {
            "artifact": "pre_result_lock",
            "locked_at_utc": utc_now(),
            "seal_digest": seal_value["canonical_digest"],
            "checkpoint_digest": checkpoint["canonical_digest"],
            "manifest_digest": manifest["canonical_digest"],
            "preflight_digest": preflight_value["canonical_digest"],
            "study_py_sha256": digest_path(HERE / "study.py"),
            "environment": environment_identity(),
            "configuration_digest": configuration_digest(checkpoint),
            "result_artifacts_absent_before_lock": True,
        },
    )
    print("PRE_RESULT_LOCKED")


def verify_lock_chain() -> tuple[
    dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]
]:
    checkpoint, seal_value = verify_seal()
    manifest = verify_manifest(checkpoint, seal_value)
    preflight_value = verify_preflight(checkpoint, seal_value, manifest)
    lock_value = read_json(LOCK_PATH)
    verify_artifact(lock_value, "pre_result_lock")
    bindings = {
        "seal_digest": seal_value["canonical_digest"],
        "checkpoint_digest": checkpoint["canonical_digest"],
        "manifest_digest": manifest["canonical_digest"],
        "preflight_digest": preflight_value["canonical_digest"],
        "study_py_sha256": digest_path(HERE / "study.py"),
    }
    for key, expected in bindings.items():
        if lock_value.get(key) != expected:
            raise RuntimeError(f"LOCK_BINDING_MISMATCH:{key}")
    if lock_value["environment"] != environment_identity():
        raise RuntimeError("LOCK_ENVIRONMENT_CHANGED")
    if lock_value["environment"] != seal_value["environment"]:
        raise RuntimeError("LOCK_SEAL_ENVIRONMENT_MISMATCH")
    if lock_value["configuration_digest"] != configuration_digest(checkpoint):
        raise RuntimeError("LOCK_CONFIGURATION_CHANGED")
    return checkpoint, seal_value, manifest, preflight_value, lock_value


def mdd(equities: list[Decimal]) -> Decimal:
    high = Decimal(1)
    worst = Decimal(0)
    for equity in equities:
        if equity > high:
            high = equity
        drawdown = equity / high - 1
        if drawdown < worst:
            worst = drawdown
    return worst


def concentration(
    completed_returns: list[Decimal], open_episode_return: Decimal | None
) -> tuple[int, Decimal | None]:
    contributions = [(1 + value).ln() for value in completed_returns if value > 0]
    if open_episode_return is not None and open_episode_return > 0:
        contributions.append((1 + open_episode_return).ln())
    positive = [value for value in contributions if value > 0]
    if not positive:
        return 0, None
    return len(positive), max(positive) / sum(positive, Decimal(0))


def mdd_replay(equities: list[Decimal]) -> Decimal:
    replay_peak = Decimal(1)
    replay_minimum = Decimal(0)
    for observed_equity in equities:
        replay_peak = max(replay_peak, observed_equity)
        observed_drawdown = observed_equity / replay_peak - Decimal(1)
        replay_minimum = min(replay_minimum, observed_drawdown)
    return replay_minimum


def concentration_replay(
    completed_returns: list[Decimal], open_episode_return: Decimal | None
) -> tuple[int, Decimal | None]:
    replay_contributions: list[Decimal] = []
    for completed_return in completed_returns:
        if completed_return > Decimal(0):
            log_value = (Decimal(1) + completed_return).ln()
            if log_value > Decimal(0):
                replay_contributions.append(log_value)
    if open_episode_return is not None and open_episode_return > Decimal(0):
        open_log_value = (Decimal(1) + open_episode_return).ln()
        if open_log_value > Decimal(0):
            replay_contributions.append(open_log_value)
    if len(replay_contributions) == 0:
        return 0, None
    replay_sum = Decimal(0)
    replay_maximum = replay_contributions[0]
    for contribution in replay_contributions:
        replay_sum += contribution
        if contribution > replay_maximum:
            replay_maximum = contribution
    return len(replay_contributions), replay_maximum / replay_sum


def scenario_config(checkpoint: dict[str, Any], scenario: str) -> tuple[int, Decimal]:
    config = checkpoint["scenarios"][scenario]
    lag = int(config["execution_price_label_offset_days"])
    minimum = int(config["minimum_complete_days_after_signal_row"])
    if lag != minimum:
        raise RuntimeError("SCENARIO_LAG_MINIMUM_MISMATCH")
    return lag, Decimal(config["cost_per_transition"])


def window_rows(
    rows: list[tuple[date, Decimal, Decimal]], start_text: str, end_text: str
) -> list[tuple[date, Decimal, Decimal]]:
    start = date.fromisoformat(start_text)
    end = date.fromisoformat(end_text)
    selected = [row for row in rows if start <= row[0] <= end]
    if not selected or selected[0][0] != start or selected[-1][0] != end:
        raise RuntimeError("WINDOW_COVERAGE_MISMATCH")
    return selected


def simulate_main(
    rows: list[tuple[date, Decimal, Decimal]],
    lag: int,
    cost: Decimal,
) -> dict[str, Any]:
    cash = Decimal(1)
    btc = Decimal(0)
    pending: dict[str, Any] | None = None
    open_episode: dict[str, Any] | None = None
    daily: list[dict[str, Any]] = []
    orders: list[dict[str, Any]] = []
    trades: list[dict[str, Any]] = []
    equities: list[Decimal] = []
    bh_btc = (Decimal(1) * (1 - cost)) / rows[0][2]
    bh_equities: list[Decimal] = []

    for day, mvrv, price in rows:
        executed_today = False
        if pending is not None and pending["execute_date"] == day:
            executed_today = True
            side = pending["side"]
            if side == "BUY":
                cash_before = cash
                btc = cash * (1 - cost) / price
                cash = Decimal(0)
                open_episode = {
                    "signal_date": pending["signal_date"],
                    "buy_date": day,
                    "cash_committed": cash_before,
                    "buy_price": price,
                }
            else:
                if open_episode is None:
                    raise RuntimeError("SELL_WITHOUT_OPEN_EPISODE")
                proceeds = btc * price * (1 - cost)
                trade_return = proceeds / open_episode["cash_committed"] - 1
                trades.append(
                    {
                        "buy_signal_date": open_episode["signal_date"].isoformat(),
                        "buy_date": open_episode["buy_date"].isoformat(),
                        "sell_signal_date": pending["signal_date"].isoformat(),
                        "sell_date": day.isoformat(),
                        "cash_committed": decimal_string(open_episode["cash_committed"]),
                        "sell_proceeds": decimal_string(proceeds),
                        "return": decimal_string(trade_return),
                    }
                )
                cash = proceeds
                btc = Decimal(0)
                open_episode = None
            orders.append(
                {
                    "side": side,
                    "signal_date": pending["signal_date"].isoformat(),
                    "execute_date": day.isoformat(),
                    "signal_mvrv": decimal_string(pending["signal_mvrv"]),
                    "signal_nupl": decimal_string(1 - 1 / pending["signal_mvrv"]),
                    "execution_price": decimal_string(price),
                    "cost": decimal_string(cost),
                }
            )
            pending = None

        equity = cash + btc * price
        equities.append(equity)
        bh_equity = bh_btc * price
        bh_equities.append(bh_equity)

        if pending is None:
            side: str | None = None
            if btc == 0 and mvrv < 1:
                side = "BUY"
            elif btc > 0 and 3 * mvrv >= 10:
                side = "SELL"
            if side is not None:
                pending = {
                    "side": side,
                    "signal_date": day,
                    "signal_mvrv": mvrv,
                    "execute_date": day + timedelta(days=lag),
                }

        daily.append(
            {
                "date": day.isoformat(),
                "cash": decimal_string(cash),
                "btc": decimal_string(btc),
                "equity": decimal_string(equity),
                "bh_equity": decimal_string(bh_equity),
                "holding_btc": btc > 0,
                "executed_today": executed_today,
                "pending_side": None if pending is None else pending["side"],
                "pending_execute_date": (
                    None if pending is None else pending["execute_date"].isoformat()
                ),
            }
        )

    terminal_price = rows[-1][2]
    terminal = cash + btc * terminal_price
    bh_terminal = bh_btc * terminal_price
    open_return = None
    if open_episode is not None:
        open_return = terminal / open_episode["cash_committed"] - 1
    completed_returns = [Decimal(item["return"]) for item in trades]
    positive_episode_count, positive_episode_concentration = concentration(
        completed_returns, open_return
    )
    return {
        "daily": daily,
        "orders": orders,
        "trades": trades,
        "terminal_pending": (
            None
            if pending is None
            else {
                "side": pending["side"],
                "signal_date": pending["signal_date"].isoformat(),
                "execute_date": pending["execute_date"].isoformat(),
                "signal_mvrv": decimal_string(pending["signal_mvrv"]),
            }
        ),
        "terminal_open_episode": (
            None
            if open_episode is None
            else {
                "buy_signal_date": open_episode["signal_date"].isoformat(),
                "buy_date": open_episode["buy_date"].isoformat(),
                "cash_committed": decimal_string(open_episode["cash_committed"]),
                "marked_return": decimal_string(open_return),
            }
        ),
        "metrics": {
            "strategy_terminal": decimal_string(terminal),
            "bh_terminal": decimal_string(bh_terminal),
            "relative_to_bh": decimal_string(terminal / bh_terminal - 1),
            "strategy_mdd": decimal_string(mdd(equities)),
            "bh_mdd": decimal_string(mdd(bh_equities)),
            "mdd_improvement": decimal_string(mdd(equities) - mdd(bh_equities)),
            "completed_trade_count": len(trades),
            "all_completed_trade_returns_positive": bool(trades)
            and all(value > 0 for value in completed_returns),
            "positive_completed_trade_count": sum(
                value > 0 for value in completed_returns
            ),
            "exposure_fraction": decimal_string(
                Decimal(sum(item["holding_btc"] for item in daily)) / Decimal(len(daily))
            ),
            "positive_episode_count": positive_episode_count,
            "positive_log_episode_concentration": (
                None
                if positive_episode_concentration is None
                else decimal_string(positive_episode_concentration)
            ),
        },
    }


def simulate_replay(
    rows: list[tuple[date, Decimal, Decimal]],
    lag: int,
    cost: Decimal,
) -> dict[str, Any]:
    available_cash = Decimal(1)
    coin_units = Decimal(0)
    scheduled_side: str | None = None
    scheduled_signal_day: date | None = None
    scheduled_day: date | None = None
    scheduled_mvrv: Decimal | None = None
    episode_signal_day: date | None = None
    episode_buy_day: date | None = None
    episode_cash: Decimal | None = None
    daily_output: list[dict[str, Any]] = []
    order_output: list[dict[str, Any]] = []
    trade_output: list[dict[str, Any]] = []
    strategy_curve: list[Decimal] = []
    benchmark_units = (1 - cost) / rows[0][2]
    benchmark_curve: list[Decimal] = []

    for current_day, current_mvrv, current_price in rows:
        did_execute = False
        if scheduled_day == current_day:
            if scheduled_side is None or scheduled_signal_day is None or scheduled_mvrv is None:
                raise RuntimeError("REPLAY_PENDING_INCOMPLETE")
            did_execute = True
            if scheduled_side == "BUY":
                prior_cash = available_cash
                coin_units = available_cash * (1 - cost) / current_price
                available_cash = Decimal(0)
                episode_signal_day = scheduled_signal_day
                episode_buy_day = current_day
                episode_cash = prior_cash
            elif scheduled_side == "SELL":
                if (
                    episode_cash is None
                    or episode_signal_day is None
                    or episode_buy_day is None
                ):
                    raise RuntimeError("REPLAY_SELL_WITHOUT_BUY")
                received = coin_units * current_price * (1 - cost)
                trade_output.append(
                    {
                        "buy_signal_date": episode_signal_day.isoformat(),
                        "buy_date": episode_buy_day.isoformat(),
                        "sell_signal_date": scheduled_signal_day.isoformat(),
                        "sell_date": current_day.isoformat(),
                        "cash_committed": decimal_string(episode_cash),
                        "sell_proceeds": decimal_string(received),
                        "return": decimal_string(received / episode_cash - 1),
                    }
                )
                available_cash = received
                coin_units = Decimal(0)
                episode_signal_day = None
                episode_buy_day = None
                episode_cash = None
            else:
                raise RuntimeError("REPLAY_UNKNOWN_SIDE")
            order_output.append(
                {
                    "side": scheduled_side,
                    "signal_date": scheduled_signal_day.isoformat(),
                    "execute_date": current_day.isoformat(),
                    "signal_mvrv": decimal_string(scheduled_mvrv),
                    "signal_nupl": decimal_string(1 - 1 / scheduled_mvrv),
                    "execution_price": decimal_string(current_price),
                    "cost": decimal_string(cost),
                }
            )
            scheduled_side = None
            scheduled_signal_day = None
            scheduled_day = None
            scheduled_mvrv = None

        current_equity = available_cash + coin_units * current_price
        current_benchmark = benchmark_units * current_price
        strategy_curve.append(current_equity)
        benchmark_curve.append(current_benchmark)

        if scheduled_side is None:
            proposal = None
            if coin_units == 0 and current_mvrv < Decimal(1):
                proposal = "BUY"
            elif coin_units != 0 and current_mvrv * Decimal(3) >= Decimal(10):
                proposal = "SELL"
            if proposal is not None:
                scheduled_side = proposal
                scheduled_signal_day = current_day
                scheduled_day = current_day + timedelta(days=lag)
                scheduled_mvrv = current_mvrv

        daily_output.append(
            {
                "date": current_day.isoformat(),
                "cash": decimal_string(available_cash),
                "btc": decimal_string(coin_units),
                "equity": decimal_string(current_equity),
                "bh_equity": decimal_string(current_benchmark),
                "holding_btc": coin_units != 0,
                "executed_today": did_execute,
                "pending_side": scheduled_side,
                "pending_execute_date": (
                    None if scheduled_day is None else scheduled_day.isoformat()
                ),
            }
        )

    final_equity = strategy_curve[-1]
    final_benchmark = benchmark_curve[-1]
    marked_return = (
        None if episode_cash is None else final_equity / episode_cash - Decimal(1)
    )
    replay_returns = [Decimal(item["return"]) for item in trade_output]
    positive_count, concentration_value = concentration_replay(
        replay_returns, marked_return
    )
    return {
        "daily": daily_output,
        "orders": order_output,
        "trades": trade_output,
        "terminal_pending": (
            None
            if scheduled_side is None
            else {
                "side": scheduled_side,
                "signal_date": scheduled_signal_day.isoformat(),
                "execute_date": scheduled_day.isoformat(),
                "signal_mvrv": decimal_string(scheduled_mvrv),
            }
        ),
        "terminal_open_episode": (
            None
            if episode_cash is None
            else {
                "buy_signal_date": episode_signal_day.isoformat(),
                "buy_date": episode_buy_day.isoformat(),
                "cash_committed": decimal_string(episode_cash),
                "marked_return": decimal_string(marked_return),
            }
        ),
        "metrics": {
            "strategy_terminal": decimal_string(final_equity),
            "bh_terminal": decimal_string(final_benchmark),
            "relative_to_bh": decimal_string(final_equity / final_benchmark - 1),
            "strategy_mdd": decimal_string(mdd_replay(strategy_curve)),
            "bh_mdd": decimal_string(mdd_replay(benchmark_curve)),
            "mdd_improvement": decimal_string(
                mdd_replay(strategy_curve) - mdd_replay(benchmark_curve)
            ),
            "completed_trade_count": len(trade_output),
            "all_completed_trade_returns_positive": bool(trade_output)
            and all(value > 0 for value in replay_returns),
            "positive_completed_trade_count": sum(value > 0 for value in replay_returns),
            "exposure_fraction": decimal_string(
                Decimal(sum(item["holding_btc"] for item in daily_output))
                / Decimal(len(daily_output))
            ),
            "positive_episode_count": positive_count,
            "positive_log_episode_concentration": (
                None
                if concentration_value is None
                else decimal_string(concentration_value)
            ),
        },
    }


def add_era_metrics(
    simulation: dict[str, Any],
    checkpoint: dict[str, Any],
    window_start: date,
    window_end: date,
) -> None:
    daily_by_date = {date.fromisoformat(item["date"]): item for item in simulation["daily"]}
    era_metrics: list[dict[str, Any]] = []
    for era in checkpoint["eras"]:
        era_start = date.fromisoformat(era["start"])
        era_end = date.fromisoformat(era["end"])
        start = max(era_start, window_start)
        end = min(era_end, window_end)
        if start > end:
            continue
        if start == window_start:
            strategy_denominator = Decimal(1)
            bh_denominator = Decimal(1)
        else:
            prior = daily_by_date[start - DAY]
            strategy_denominator = Decimal(prior["equity"])
            bh_denominator = Decimal(prior["bh_equity"])
        final = daily_by_date[end]
        strategy_factor = Decimal(final["equity"]) / strategy_denominator
        bh_factor = Decimal(final["bh_equity"]) / bh_denominator
        era_metrics.append(
            {
                "label": era["label"],
                "start": start.isoformat(),
                "end": end.isoformat(),
                "strategy_wealth_factor": decimal_string(strategy_factor),
                "bh_wealth_factor": decimal_string(bh_factor),
                "relative_to_bh": decimal_string(strategy_factor / bh_factor - 1),
            }
        )
    simulation["eras"] = era_metrics
    simulation["metrics"]["positive_era_count"] = sum(
        Decimal(item["relative_to_bh"]) > 0 for item in era_metrics
    )
    entry_era_labels: set[str] = set()
    for trade in simulation["trades"]:
        entry_day = date.fromisoformat(trade["buy_signal_date"])
        for era in checkpoint["eras"]:
            if date.fromisoformat(era["start"]) <= entry_day <= date.fromisoformat(
                era["end"]
            ):
                entry_era_labels.add(era["label"])
                break
        else:
            raise RuntimeError(f"COMPLETED_TRADE_ENTRY_OUTSIDE_ERAS:{entry_day}")
    simulation["metrics"]["completed_trade_entry_era_count"] = len(entry_era_labels)
    simulation["completed_trade_entry_era_labels"] = sorted(entry_era_labels)


def add_era_metrics_replay(
    simulation: dict[str, Any],
    checkpoint: dict[str, Any],
    window_start: date,
    window_end: date,
) -> None:
    replay_daily: dict[date, dict[str, Any]] = {}
    for daily_row in simulation["daily"]:
        replay_daily[date.fromisoformat(daily_row["date"])] = daily_row
    replay_eras: list[dict[str, Any]] = []
    for frozen_era in checkpoint["eras"]:
        frozen_start = date.fromisoformat(frozen_era["start"])
        frozen_end = date.fromisoformat(frozen_era["end"])
        effective_start = max(frozen_start, window_start)
        effective_end = min(frozen_end, window_end)
        if effective_start > effective_end:
            continue
        if effective_start == window_start:
            strategy_origin = Decimal(1)
            benchmark_origin = Decimal(1)
        else:
            prior_row = replay_daily[effective_start - timedelta(days=1)]
            strategy_origin = Decimal(prior_row["equity"])
            benchmark_origin = Decimal(prior_row["bh_equity"])
        ending_row = replay_daily[effective_end]
        strategy_wealth = Decimal(ending_row["equity"]) / strategy_origin
        benchmark_wealth = Decimal(ending_row["bh_equity"]) / benchmark_origin
        replay_eras.append(
            {
                "label": frozen_era["label"],
                "start": effective_start.isoformat(),
                "end": effective_end.isoformat(),
                "strategy_wealth_factor": decimal_string(strategy_wealth),
                "bh_wealth_factor": decimal_string(benchmark_wealth),
                "relative_to_bh": decimal_string(
                    strategy_wealth / benchmark_wealth - Decimal(1)
                ),
            }
        )
    simulation["eras"] = replay_eras
    positive_era_count = 0
    for replay_era in replay_eras:
        if Decimal(replay_era["relative_to_bh"]) > Decimal(0):
            positive_era_count += 1
    simulation["metrics"]["positive_era_count"] = positive_era_count

    replay_entry_labels: set[str] = set()
    for completed_trade in simulation["trades"]:
        replay_entry_day = date.fromisoformat(completed_trade["buy_signal_date"])
        matched_label = None
        for frozen_era in checkpoint["eras"]:
            if (
                date.fromisoformat(frozen_era["start"])
                <= replay_entry_day
                <= date.fromisoformat(frozen_era["end"])
            ):
                matched_label = frozen_era["label"]
                break
        if matched_label is None:
            raise RuntimeError(
                f"REPLAY_COMPLETED_TRADE_ENTRY_OUTSIDE_ERAS:{replay_entry_day}"
            )
        replay_entry_labels.add(matched_label)
    simulation["metrics"]["completed_trade_entry_era_count"] = len(
        replay_entry_labels
    )
    simulation["completed_trade_entry_era_labels"] = sorted(replay_entry_labels)


def calculate(
    rows: list[tuple[date, Decimal, Decimal]],
    checkpoint: dict[str, Any],
    simulator: Callable[
        [list[tuple[date, Decimal, Decimal]], int, Decimal], dict[str, Any]
    ],
    era_adder: Callable[
        [dict[str, Any], dict[str, Any], date, date], None
    ],
    gate_calculator: Callable[
        [dict[str, Any], dict[str, Any]], dict[str, bool]
    ],
) -> dict[str, Any]:
    output: dict[str, Any] = {"windows": {}}
    for window_name in ("EARLIEST_AVAILABLE", "PAPER_START_EXTENDED"):
        start_text, end_text = checkpoint["windows"][window_name]
        selected = window_rows(rows, start_text, end_text)
        window_output: dict[str, Any] = {}
        for scenario in ("base", "stress"):
            lag, cost = scenario_config(checkpoint, scenario)
            simulation = simulator(selected, lag, cost)
            era_adder(
                simulation,
                checkpoint,
                date.fromisoformat(start_text),
                date.fromisoformat(end_text),
            )
            window_output[scenario] = simulation
        output["windows"][window_name] = window_output
    output["economic_gates"] = gate_calculator(output, checkpoint)
    return output


def economic_gates(
    calculation: dict[str, Any], checkpoint: dict[str, Any]
) -> dict[str, bool]:
    windows = calculation["windows"]
    gates = checkpoint["gates"]

    def metric(window: str, scenario: str, name: str) -> Any:
        return windows[window][scenario]["metrics"][name]

    def decimal_metric(window: str, scenario: str, name: str) -> Decimal:
        value = metric(window, scenario, name)
        if not isinstance(value, str):
            raise RuntimeError(f"DECIMAL_METRIC_REQUIRED:{window}:{scenario}:{name}")
        return Decimal(value)

    earliest = "EARLIEST_AVAILABLE"
    paper = "PAPER_START_EXTENDED"
    concentration_value = metric(
        earliest, "stress", "positive_log_episode_concentration"
    )
    return {
        "earliest_base_relative": decimal_metric(
            earliest, "base", "relative_to_bh"
        )
        >= Decimal(gates["earliest_base_relative_min_inclusive"]),
        "earliest_stress_relative": decimal_metric(
            earliest, "stress", "relative_to_bh"
        )
        >= Decimal(gates["earliest_stress_relative_min_inclusive"]),
        "paper_start_extended_base_relative": decimal_metric(
            paper, "base", "relative_to_bh"
        )
        >= Decimal(gates["paper_start_extended_base_relative_min_inclusive"]),
        "paper_start_extended_stress_relative": decimal_metric(
            paper, "stress", "relative_to_bh"
        )
        >= Decimal(gates["paper_start_extended_stress_relative_min_inclusive"]),
        "earliest_stress_mdd_improvement": decimal_metric(
            earliest, "stress", "mdd_improvement"
        )
        >= Decimal(gates["earliest_stress_mdd_improvement_min_inclusive"]),
        "paper_start_extended_stress_mdd_improvement": decimal_metric(
            paper, "stress", "mdd_improvement"
        )
        >= Decimal(
            gates["paper_start_extended_stress_mdd_improvement_min_inclusive"]
        ),
        "earliest_stress_completed_trades": metric(
            earliest, "stress", "completed_trade_count"
        )
        >= int(gates["earliest_stress_completed_trades_min"]),
        "paper_start_extended_stress_completed_trades": metric(
            paper, "stress", "completed_trade_count"
        )
        >= int(gates["paper_start_extended_stress_completed_trades_min"]),
        "earliest_all_stress_completed_trades_positive": metric(
            earliest, "stress", "all_completed_trade_returns_positive"
        )
        is gates["earliest_stress_all_completed_trade_returns_strictly_positive"],
        "paper_start_extended_all_stress_completed_trades_positive": metric(
            paper, "stress", "all_completed_trade_returns_positive"
        )
        is gates[
            "paper_start_extended_stress_all_completed_trade_returns_strictly_positive"
        ],
        "earliest_stress_positive_eras": metric(
            earliest, "stress", "positive_era_count"
        )
        >= int(gates["earliest_stress_positive_eras_min"]),
        "earliest_stress_completed_trade_entry_eras": metric(
            earliest, "stress", "completed_trade_entry_era_count"
        )
        >= int(gates["earliest_stress_completed_trade_entry_eras_min"]),
        "earliest_stress_exposure_min": decimal_metric(
            earliest, "stress", "exposure_fraction"
        )
        >= Decimal(gates["earliest_stress_exposure_fraction_min_inclusive"]),
        "earliest_stress_exposure_max": decimal_metric(
            earliest, "stress", "exposure_fraction"
        )
        <= Decimal(gates["earliest_stress_exposure_fraction_max_inclusive"]),
        "earliest_stress_positive_completed_trades": metric(
            earliest, "stress", "positive_completed_trade_count"
        )
        >= int(gates["earliest_stress_positive_trade_count_min"]),
        "earliest_stress_positive_episode_concentration": (
            concentration_value is not None
            and Decimal(concentration_value)
            <= Decimal(
                gates[
                    "earliest_stress_positive_log_episode_concentration_max_inclusive"
                ]
            )
        ),
    }


def economic_gates_replay(
    calculation: dict[str, Any], checkpoint: dict[str, Any]
) -> dict[str, bool]:
    replay_windows = calculation["windows"]
    frozen_gates = checkpoint["gates"]
    earliest_metrics = replay_windows["EARLIEST_AVAILABLE"]
    extended_metrics = replay_windows["PAPER_START_EXTENDED"]

    earliest_base = earliest_metrics["base"]["metrics"]
    earliest_stress = earliest_metrics["stress"]["metrics"]
    extended_base = extended_metrics["base"]["metrics"]
    extended_stress = extended_metrics["stress"]["metrics"]

    replay_concentration = earliest_stress[
        "positive_log_episode_concentration"
    ]
    concentration_pass = False
    if replay_concentration is not None:
        concentration_pass = Decimal(replay_concentration) <= Decimal(
            frozen_gates[
                "earliest_stress_positive_log_episode_concentration_max_inclusive"
            ]
        )

    replay_gate_values: dict[str, bool] = {}
    replay_gate_values["earliest_base_relative"] = Decimal(
        earliest_base["relative_to_bh"]
    ) >= Decimal(frozen_gates["earliest_base_relative_min_inclusive"])
    replay_gate_values["earliest_stress_relative"] = Decimal(
        earliest_stress["relative_to_bh"]
    ) >= Decimal(frozen_gates["earliest_stress_relative_min_inclusive"])
    replay_gate_values["paper_start_extended_base_relative"] = Decimal(
        extended_base["relative_to_bh"]
    ) >= Decimal(
        frozen_gates["paper_start_extended_base_relative_min_inclusive"]
    )
    replay_gate_values["paper_start_extended_stress_relative"] = Decimal(
        extended_stress["relative_to_bh"]
    ) >= Decimal(
        frozen_gates["paper_start_extended_stress_relative_min_inclusive"]
    )
    replay_gate_values["earliest_stress_mdd_improvement"] = Decimal(
        earliest_stress["mdd_improvement"]
    ) >= Decimal(
        frozen_gates["earliest_stress_mdd_improvement_min_inclusive"]
    )
    replay_gate_values["paper_start_extended_stress_mdd_improvement"] = Decimal(
        extended_stress["mdd_improvement"]
    ) >= Decimal(
        frozen_gates[
            "paper_start_extended_stress_mdd_improvement_min_inclusive"
        ]
    )
    replay_gate_values["earliest_stress_completed_trades"] = int(
        earliest_stress["completed_trade_count"]
    ) >= int(frozen_gates["earliest_stress_completed_trades_min"])
    replay_gate_values["paper_start_extended_stress_completed_trades"] = int(
        extended_stress["completed_trade_count"]
    ) >= int(frozen_gates["paper_start_extended_stress_completed_trades_min"])
    replay_gate_values[
        "earliest_all_stress_completed_trades_positive"
    ] = (
        earliest_stress["all_completed_trade_returns_positive"]
        == frozen_gates[
            "earliest_stress_all_completed_trade_returns_strictly_positive"
        ]
    )
    replay_gate_values[
        "paper_start_extended_all_stress_completed_trades_positive"
    ] = (
        extended_stress["all_completed_trade_returns_positive"]
        == frozen_gates[
            "paper_start_extended_stress_all_completed_trade_returns_strictly_positive"
        ]
    )
    replay_gate_values["earliest_stress_positive_eras"] = int(
        earliest_stress["positive_era_count"]
    ) >= int(frozen_gates["earliest_stress_positive_eras_min"])
    replay_gate_values["earliest_stress_completed_trade_entry_eras"] = int(
        earliest_stress["completed_trade_entry_era_count"]
    ) >= int(frozen_gates["earliest_stress_completed_trade_entry_eras_min"])
    replay_gate_values["earliest_stress_exposure_min"] = Decimal(
        earliest_stress["exposure_fraction"]
    ) >= Decimal(
        frozen_gates["earliest_stress_exposure_fraction_min_inclusive"]
    )
    replay_gate_values["earliest_stress_exposure_max"] = Decimal(
        earliest_stress["exposure_fraction"]
    ) <= Decimal(
        frozen_gates["earliest_stress_exposure_fraction_max_inclusive"]
    )
    replay_gate_values["earliest_stress_positive_completed_trades"] = int(
        earliest_stress["positive_completed_trade_count"]
    ) >= int(frozen_gates["earliest_stress_positive_trade_count_min"])
    replay_gate_values[
        "earliest_stress_positive_episode_concentration"
    ] = concentration_pass
    return replay_gate_values


def analysis_wrapper(
    checkpoint: dict[str, Any],
    seal_value: dict[str, Any],
    manifest: dict[str, Any],
    preflight_value: dict[str, Any],
    lock_value: dict[str, Any],
    calculation: dict[str, Any],
) -> dict[str, Any]:
    return {
        "seal_digest": seal_value["canonical_digest"],
        "checkpoint_digest": checkpoint["canonical_digest"],
        "manifest_digest": manifest["canonical_digest"],
        "preflight_digest": preflight_value["canonical_digest"],
        "lock_digest": lock_value["canonical_digest"],
        "calculation": calculation,
    }


def analyze() -> None:
    chain = verify_lock_chain()
    checkpoint, seal_value, manifest, preflight_value, lock_value = chain
    if any(
        path.exists()
        for path in (
            RESULT_PATH,
            REPLAY_PATH,
            GATE_PATH,
            DIAGNOSTICS_PATH,
            RESULT_NOTE_PATH,
        )
    ):
        raise RuntimeError("ANALYZE_ORDER_VIOLATION")
    rows = read_rows(manifest, page_records_main, checkpoint, replay=False)
    calculation = calculate(
        rows,
        checkpoint,
        simulate_main,
        add_era_metrics,
        economic_gates,
    )
    atomic_write_json(
        RESULT_PATH,
        {
            "artifact": "main_result",
            **analysis_wrapper(
                checkpoint,
                seal_value,
                manifest,
                preflight_value,
                lock_value,
                calculation,
            ),
        },
    )
    print("MAIN_RESULT_WRITTEN_DETAILS_WITHHELD_UNTIL_QUALIFICATION")


def verify_result(
    path: Path,
    artifact: str,
    chain: tuple[
        dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]
    ],
) -> dict[str, Any]:
    checkpoint, seal_value, manifest, preflight_value, lock_value = chain
    value = read_json(path)
    verify_artifact(value, artifact)
    expected = {
        "seal_digest": seal_value["canonical_digest"],
        "checkpoint_digest": checkpoint["canonical_digest"],
        "manifest_digest": manifest["canonical_digest"],
        "preflight_digest": preflight_value["canonical_digest"],
        "lock_digest": lock_value["canonical_digest"],
    }
    for key, item in expected.items():
        if value.get(key) != item:
            raise RuntimeError(f"{artifact.upper()}_BINDING_MISMATCH:{key}")
    return value


def replay() -> None:
    chain = verify_lock_chain()
    checkpoint, seal_value, manifest, preflight_value, lock_value = chain
    verify_result(RESULT_PATH, "main_result", chain)
    if any(
        path.exists()
        for path in (REPLAY_PATH, GATE_PATH, DIAGNOSTICS_PATH, RESULT_NOTE_PATH)
    ):
        raise RuntimeError("REPLAY_ORDER_VIOLATION")
    rows = read_rows(manifest, page_records_replay, checkpoint, replay=True)
    calculation = calculate(
        rows,
        checkpoint,
        simulate_replay,
        add_era_metrics_replay,
        economic_gates_replay,
    )
    atomic_write_json(
        REPLAY_PATH,
        {
            "artifact": "independent_replay",
            **analysis_wrapper(
                checkpoint,
                seal_value,
                manifest,
                preflight_value,
                lock_value,
                calculation,
            ),
        },
    )
    print("INDEPENDENT_REPLAY_WRITTEN_DETAILS_WITHHELD_UNTIL_QUALIFICATION")


def qualify() -> None:
    chain = verify_lock_chain()
    checkpoint, seal_value, manifest, preflight_value, lock_value = chain
    result = verify_result(RESULT_PATH, "main_result", chain)
    replay_value = verify_result(REPLAY_PATH, "independent_replay", chain)
    if any(
        path.exists() for path in (GATE_PATH, DIAGNOSTICS_PATH, RESULT_NOTE_PATH)
    ):
        raise RuntimeError("QUALIFICATION_ORDER_VIOLATION")
    main_calculation = result["calculation"]
    replay_calculation = replay_value["calculation"]
    exact_replay = canonical_json(main_calculation) == canonical_json(replay_calculation)
    main_recomputed = economic_gates(main_calculation, checkpoint)
    replay_recomputed = economic_gates_replay(replay_calculation, checkpoint)
    gate_identity = (
        main_calculation["economic_gates"] == main_recomputed
        and replay_calculation["economic_gates"] == replay_recomputed
    )
    source_identity = all(
        (
            manifest["canonical_digest"] == result["manifest_digest"],
            manifest["canonical_digest"] == replay_value["manifest_digest"],
            preflight_value["unique_consecutive_daily_rows"] is True,
            preflight_value["required_fields_positive_finite"] is True,
            preflight_value["optional_status_fields_validated"] is True,
        )
    )
    source_and_replay_identity = source_identity and exact_replay and gate_identity
    qualification_gates = {
        "source_and_replay_identity": source_and_replay_identity,
        **main_recomputed,
    }
    if not source_and_replay_identity:
        conclusion = "CANNOT_DETERMINE"
    elif all(main_recomputed.values()):
        conclusion = "SUPPORTS_WITHIN_SCOPE"
    else:
        conclusion = "DOES_NOT_SUPPORT"
    atomic_write_json(
        GATE_PATH,
        {
            "artifact": "gate_decision",
            "seal_digest": seal_value["canonical_digest"],
            "checkpoint_digest": checkpoint["canonical_digest"],
            "manifest_digest": manifest["canonical_digest"],
            "preflight_digest": preflight_value["canonical_digest"],
            "lock_digest": lock_value["canonical_digest"],
            "result_digest": result["canonical_digest"],
            "replay_digest": replay_value["canonical_digest"],
            "source_identity": source_identity,
            "exact_replay": exact_replay,
            "stored_gate_identity": gate_identity,
            "source_and_replay_identity": source_and_replay_identity,
            "economic_gates": main_recomputed,
            "qualification_gates": qualification_gates,
            "all_economic_gates_pass": all(main_recomputed.values()),
            "all_frozen_gates_pass": all(qualification_gates.values()),
            "conclusion": conclusion,
            "scope": checkpoint["conclusions"]["scope"],
        },
    )
    write_result_note(
        conclusion=conclusion,
        stage="QUALIFICATION",
        identity_ok=source_and_replay_identity,
        exact_replay=exact_replay,
        gates=qualification_gates,
        boundary=(
            "仅为 current-vintage 历史压力复现；两个起点窗口高度重叠，"
            "四个日历分段与经济门是在广泛历史暴露后固定的判断性检查。"
            "D+1/D+2 只是合成价格滞后，不能证明历史信号当时已发布或可交易。"
            "结论不授权 Demo、真实账户、资本或订单。"
        ),
    )
    print(conclusion)


def verify_gate(
    chain: tuple[
        dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]
    ],
    result: dict[str, Any],
    replay_value: dict[str, Any],
) -> dict[str, Any]:
    checkpoint, seal_value, manifest, preflight_value, lock_value = chain
    value = read_json(GATE_PATH)
    verify_artifact(value, "gate_decision")
    if value.get("artifact") != "gate_decision" or set(value) != {
        "artifact",
        "canonical_digest",
        "seal_digest",
        "checkpoint_digest",
        "manifest_digest",
        "preflight_digest",
        "lock_digest",
        "result_digest",
        "replay_digest",
        "source_identity",
        "exact_replay",
        "stored_gate_identity",
        "source_and_replay_identity",
        "economic_gates",
        "qualification_gates",
        "all_economic_gates_pass",
        "all_frozen_gates_pass",
        "conclusion",
        "scope",
    }:
        raise RuntimeError("GATE_SCHEMA_CHANGED")
    expected = {
        "seal_digest": seal_value["canonical_digest"],
        "checkpoint_digest": checkpoint["canonical_digest"],
        "manifest_digest": manifest["canonical_digest"],
        "preflight_digest": preflight_value["canonical_digest"],
        "result_digest": result["canonical_digest"],
        "replay_digest": replay_value["canonical_digest"],
        "lock_digest": lock_value["canonical_digest"],
    }
    for key, item in expected.items():
        if value.get(key) != item:
            raise RuntimeError(f"GATE_BINDING_MISMATCH:{key}")

    main_calculation = result["calculation"]
    replay_calculation = replay_value["calculation"]
    exact_replay = canonical_json(main_calculation) == canonical_json(
        replay_calculation
    )
    main_recomputed = economic_gates(main_calculation, checkpoint)
    replay_recomputed = economic_gates_replay(replay_calculation, checkpoint)
    stored_gate_identity = (
        main_calculation["economic_gates"] == main_recomputed
        and replay_calculation["economic_gates"] == replay_recomputed
    )
    source_identity = all(
        (
            manifest["canonical_digest"] == result["manifest_digest"],
            manifest["canonical_digest"] == replay_value["manifest_digest"],
            preflight_value["unique_consecutive_daily_rows"] is True,
            preflight_value["required_fields_positive_finite"] is True,
            preflight_value["optional_status_fields_validated"] is True,
        )
    )
    source_and_replay_identity = (
        source_identity and exact_replay and stored_gate_identity
    )
    qualification_gates = {
        "source_and_replay_identity": source_and_replay_identity,
        **main_recomputed,
    }
    if not source_and_replay_identity:
        conclusion = "CANNOT_DETERMINE"
    elif all(main_recomputed.values()):
        conclusion = "SUPPORTS_WITHIN_SCOPE"
    else:
        conclusion = "DOES_NOT_SUPPORT"
    claims = {
        "source_identity": source_identity,
        "exact_replay": exact_replay,
        "stored_gate_identity": stored_gate_identity,
        "source_and_replay_identity": source_and_replay_identity,
        "economic_gates": main_recomputed,
        "qualification_gates": qualification_gates,
        "all_economic_gates_pass": all(main_recomputed.values()),
        "all_frozen_gates_pass": all(qualification_gates.values()),
        "conclusion": conclusion,
        "scope": checkpoint["conclusions"]["scope"],
    }
    for key, item in claims.items():
        if value.get(key) != item:
            raise RuntimeError(f"GATE_CLAIM_MISMATCH:{key}")
    return value


def paper_signal_comparison(
    simulation: dict[str, Any], checkpoint: dict[str, Any]
) -> dict[str, Any]:
    observed_signals: list[dict[str, Any]] = [
        {
            "side": order["side"],
            "signal_date": order["signal_date"],
            "execution_date": order["execute_date"],
        }
        for order in simulation["orders"]
    ]
    pending = simulation["terminal_pending"]
    if pending is not None:
        observed_signals.append(
            {
                "side": pending["side"],
                "signal_date": pending["signal_date"],
                "execution_date": pending["execute_date"],
            }
        )
    observed_signals.sort(key=lambda item: (item["signal_date"], item["side"]))
    observed_buys = [
        item["signal_date"] for item in observed_signals if item["side"] == "BUY"
    ]
    observed_sells = [
        item["signal_date"] for item in observed_signals if item["side"] == "SELL"
    ]
    rows: list[dict[str, Any]] = []
    published = checkpoint["external_anchor"]["central_nupl2_published_rows"]
    for index, paper_row in enumerate(published):
        observed_entry = observed_buys[index] if index < len(observed_buys) else None
        row: dict[str, Any] = {
            "episode": index + 1,
            "paper_entry_signal_date": paper_row["entry_signal_date"],
            "coinmetrics_entry_signal_date": observed_entry,
            "entry_day_difference": (
                None
                if observed_entry is None
                else (
                    date.fromisoformat(observed_entry)
                    - date.fromisoformat(paper_row["entry_signal_date"])
                ).days
            ),
            "paper_status": paper_row["status"],
        }
        if paper_row["status"] == "CLOSED":
            observed_exit = (
                observed_sells[index] if index < len(observed_sells) else None
            )
            row.update(
                {
                    "paper_exit_signal_date": paper_row[
                        "exit_signal_or_mark_date"
                    ],
                    "coinmetrics_exit_signal_date": observed_exit,
                    "exit_day_difference": (
                        None
                        if observed_exit is None
                        else (
                            date.fromisoformat(observed_exit)
                            - date.fromisoformat(
                                paper_row["exit_signal_or_mark_date"]
                            )
                        ).days
                    ),
                }
            )
        else:
            row.update(
                {
                    "paper_terminal_mark_date_not_exit": paper_row[
                        "exit_signal_or_mark_date"
                    ],
                    "coinmetrics_exit_signal_date": (
                        observed_sells[index]
                        if index < len(observed_sells)
                        else None
                    ),
                }
            )
        rows.append(row)
    return {
        "published_rule_rows": rows,
        "all_coinmetrics_threshold_signals_with_delayed_execution": observed_signals,
        "comparison_rule": checkpoint["external_anchor"]["diagnostic_comparison"],
    }


def diagnostics() -> None:
    chain = verify_lock_chain()
    checkpoint = chain[0]
    result = verify_result(RESULT_PATH, "main_result", chain)
    replay_value = verify_result(REPLAY_PATH, "independent_replay", chain)
    gate = verify_gate(chain, result, replay_value)
    if DIAGNOSTICS_PATH.exists():
        raise RuntimeError("DIAGNOSTICS_ALREADY_EXISTS")
    if not RESULT_NOTE_PATH.is_file():
        raise RuntimeError("RESULT_NOTE_MISSING_BEFORE_DIAGNOSTICS")
    result_note_text = RESULT_NOTE_PATH.read_text(encoding="utf-8")
    if f"- 结论：`{gate['conclusion']}`" not in result_note_text:
        raise RuntimeError("RESULT_NOTE_CONCLUSION_MISMATCH")
    result_note_sha256 = digest_path(RESULT_NOTE_PATH)
    windows = result["calculation"]["windows"]
    detail: dict[str, Any] = {}
    for window_name, window_value in windows.items():
        detail[window_name] = {}
        for scenario, simulation in window_value.items():
            detail[window_name][scenario] = {
                "orders_with_signal_and_execution_values": simulation["orders"],
                "completed_trades": simulation["trades"],
                "terminal_pending": simulation["terminal_pending"],
                "terminal_open_episode": simulation["terminal_open_episode"],
                "eras": simulation["eras"],
            }
    paper_comparison = {
        scenario: paper_signal_comparison(
            windows["PAPER_START_EXTENDED"][scenario], checkpoint
        )
        for scenario in ("base", "stress")
    }
    atomic_write_json(
        DIAGNOSTICS_PATH,
        {
            "artifact": "fixed_post_gate_diagnostics",
            "gate_digest": gate["canonical_digest"],
            "result_note_sha256": result_note_sha256,
            "conclusion": gate["conclusion"],
            "detail": detail,
            "paper_trade_date_comparison": paper_comparison,
            "diagnostics_cannot_change_conclusion": True,
            "overlap_warning": (
                "EARLIEST_AVAILABLE and PAPER_START_EXTENDED overlap heavily and are not "
                "independent evidence."
            ),
            "availability_warning": (
                "D+1 and D+2 are synthetic full-day execution lags and do not prove "
                "historical point-in-time publication."
            ),
            "allowed_diagnostics": checkpoint["post_gate_diagnostics"],
        },
    )
    print("FIXED_POST_GATE_DIAGNOSTICS_WRITTEN")


def synthetic_rows(
    mvrvs: list[str], prices: list[str], start: date = date(2020, 1, 1)
) -> list[tuple[date, Decimal, Decimal]]:
    return [
        (start + timedelta(days=index), Decimal(mvrv), Decimal(price))
        for index, (mvrv, price) in enumerate(zip(mvrvs, prices, strict=True))
    ]


def self_check() -> None:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint(
        checkpoint,
        draft=checkpoint.get("status") == "DRAFT_UNSEALED_NO_OUTCOME_READ",
    )
    duplicate_raw = (
        b'{"data":[{"asset":"btc",'
        b'"time":"2020-01-01T00:00:00.000000000Z",'
        b'"CapMVRVCur":"0.9","CapMVRVCur":"4",'
        b'"PriceUSD":"7"}],"next_page_url":null}'
    )
    for duplicate_parser in (
        extract_page_shape,
        page_records_main,
        page_records_replay,
    ):
        try:
            duplicate_parser(duplicate_raw)
        except RuntimeError:
            pass
        else:
            raise RuntimeError("SELF_CHECK_DUPLICATE_JSON_KEY_ACCEPTED")
    try:
        strict_timestamp("2010-7-8T00:00:00.000000000Z")
    except RuntimeError:
        pass
    else:
        raise RuntimeError("SELF_CHECK_NONFIXED_WIDTH_TIME_ACCEPTED")
    validate_optional_status_values(
        (
            ("CapMVRVCur-status", "reviewed"),
            ("CapMVRVCur-status-time", "2020-01-02T03:04:05.123456789Z"),
        ),
        "synthetic",
    )
    try:
        validate_optional_status_values(
            (("CapMVRVCur-status", {"unexpected": "object"}),),
            "synthetic",
        )
    except RuntimeError:
        pass
    else:
        raise RuntimeError("SELF_CHECK_NONSCALAR_STATUS_ACCEPTED")

    rows = synthetic_rows(
        [
            "0.9",
            "1.1",
            "3.3333333333333333333333333333333333333",
            "3.3333333333333333333333333333333333334",
            "3.4",
            "1.2",
            "0.8",
            "0.8",
        ],
        ["10.01", "11.03", "12.07", "13.09", "14.11", "15.13", "16.17", "17.19"],
    )
    base_main = simulate_main(rows, 1, Decimal("0.002"))
    base_replay = simulate_replay(rows, 1, Decimal("0.002"))
    if canonical_json(base_main) != canonical_json(base_replay):
        raise RuntimeError("SELF_CHECK_BASE_REPLAY_MISMATCH")
    if base_main["orders"][0]["execute_date"] != "2020-01-02":
        raise RuntimeError("SELF_CHECK_D_PLUS_ONE_FAILED")
    if base_main["orders"][0]["execution_price"] != "11.03":
        raise RuntimeError("SELF_CHECK_NONROUND_PRICE_FAILED")
    if base_main["orders"][0]["cost"] != "0.002":
        raise RuntimeError("SELF_CHECK_COST_FAILED")
    if base_main["orders"][1]["signal_date"] != "2020-01-04":
        raise RuntimeError("SELF_CHECK_NONTERMINATING_DECIMAL_BOUNDARY_FAILED")

    stress_main = simulate_main(rows, 2, Decimal("0.01"))
    stress_replay = simulate_replay(rows, 2, Decimal("0.01"))
    if canonical_json(stress_main) != canonical_json(stress_replay):
        raise RuntimeError("SELF_CHECK_STRESS_REPLAY_MISMATCH")
    if stress_main["orders"][0]["execute_date"] != "2020-01-03":
        raise RuntimeError("SELF_CHECK_D_PLUS_TWO_FAILED")

    pending_rows = synthetic_rows(["1.1", "0.9"], ["10.25", "11.75"])
    pending = simulate_main(pending_rows, 2, Decimal("0.01"))
    if pending["terminal_pending"] is None:
        raise RuntimeError("SELF_CHECK_TERMINAL_PENDING_FAILED")
    count, value = concentration([], None)
    if count != 0 or value is not None:
        raise RuntimeError("SELF_CHECK_EMPTY_CONCENTRATION_FAILED")
    if bool([]):
        raise RuntimeError("SELF_CHECK_EMPTY_TRADE_GATE_FAILED")
    if decimal_string(Decimal("-0.0000")) != "0":
        raise RuntimeError("SELF_CHECK_NEGATIVE_ZERO_FAILED")

    synthetic_checkpoint = {
        "windows": {
            "EARLIEST_AVAILABLE": ["2020-01-01", "2020-01-08"],
            "PAPER_START_EXTENDED": ["2020-01-02", "2020-01-08"],
        },
        "eras": [
            {"label": "E1", "start": "2020-01-01", "end": "2020-01-02"},
            {"label": "E2", "start": "2020-01-03", "end": "2020-01-04"},
            {"label": "E3", "start": "2020-01-05", "end": "2020-01-06"},
            {"label": "E4", "start": "2020-01-07", "end": "2020-01-08"},
        ],
        "scenarios": {
            "base": {
                "execution_price_label_offset_days": 1,
                "minimum_complete_days_after_signal_row": 1,
                "cost_per_transition": "0.002",
            },
            "stress": {
                "execution_price_label_offset_days": 2,
                "minimum_complete_days_after_signal_row": 2,
                "cost_per_transition": "0.01",
            },
        },
        "gates": {
            "source_and_replay_identity": True,
            "earliest_base_relative_min_inclusive": "-999",
            "earliest_stress_relative_min_inclusive": "-999",
            "paper_start_extended_base_relative_min_inclusive": "-999",
            "paper_start_extended_stress_relative_min_inclusive": "-999",
            "earliest_stress_mdd_improvement_min_inclusive": "-999",
            "paper_start_extended_stress_mdd_improvement_min_inclusive": "-999",
            "earliest_stress_completed_trades_min": 0,
            "paper_start_extended_stress_completed_trades_min": 0,
            "earliest_stress_all_completed_trade_returns_strictly_positive": True,
            "paper_start_extended_stress_all_completed_trade_returns_strictly_positive": True,
            "earliest_stress_positive_eras_min": 0,
            "earliest_stress_completed_trade_entry_eras_min": 0,
            "earliest_stress_exposure_fraction_min_inclusive": "0",
            "earliest_stress_exposure_fraction_max_inclusive": "1",
            "earliest_stress_positive_trade_count_min": 3,
            "earliest_stress_positive_log_episode_concentration_max_inclusive": "0.5",
        },
    }
    full_main = calculate(
        rows,
        synthetic_checkpoint,
        simulate_main,
        add_era_metrics,
        economic_gates,
    )
    full_replay = calculate(
        rows,
        synthetic_checkpoint,
        simulate_replay,
        add_era_metrics_replay,
        economic_gates_replay,
    )
    if canonical_json(full_main) != canonical_json(full_replay):
        raise RuntimeError("SELF_CHECK_FULL_CALCULATION_REPLAY_MISMATCH")
    if full_main["economic_gates"][
        "earliest_stress_positive_episode_concentration"
    ]:
        raise RuntimeError("SELF_CHECK_EMPTY_EPISODE_GATE_PASSED")
    print("SELF_CHECK_OK")


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser(
        description="Frozen BTC Coin Metrics NUPL 0/0.70 cycle allocation study"
    )
    value.add_argument(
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
            "diagnostics",
        ),
    )
    return value


def main() -> None:
    command = parser().parse_args().command
    commands: dict[str, Callable[[], None]] = {
        "self-check": self_check,
        "seal": seal,
        "fetch": fetch,
        "preflight": preflight,
        "lock": lock,
        "analyze": analyze,
        "replay": replay,
        "qualify": qualify,
        "diagnostics": diagnostics,
    }
    commands[command]()


if __name__ == "__main__":
    main()
