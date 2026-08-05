from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, getcontext, localcontext
from pathlib import Path
from typing import Any, Callable, Iterable


getcontext().prec = 80
getcontext().rounding = ROUND_HALF_EVEN

HERE = Path(__file__).resolve().parent
CHECKPOINT_PATH = HERE / "checkpoint.json"
SEAL_PATH = HERE / "seal.json"
EVIDENCE_PATH = HERE / "evidence"
BINDING_PATH = EVIDENCE_PATH / "source_binding.json"
BINDING_FAILURE_PATH = EVIDENCE_PATH / "source_binding_failure.json"
PREFLIGHT_PATH = EVIDENCE_PATH / "preflight.json"
PREFLIGHT_FAILURE_PATH = EVIDENCE_PATH / "structure_preflight_failure.json"
LOCK_PATH = EVIDENCE_PATH / "pre_result_lock.json"
LOCK_FAILURE_PATH = EVIDENCE_PATH / "pre_result_lock_failure.json"
RESULT_PATH = EVIDENCE_PATH / "result.json"
REPLAY_PATH = EVIDENCE_PATH / "replay.json"
REPLAY_FAILURE_PATH = EVIDENCE_PATH / "replay_failure.json"
GATE_PATH = EVIDENCE_PATH / "gate_decision.json"
QUALIFICATION_FAILURE_PATH = EVIDENCE_PATH / "qualification_failure.json"
DIAGNOSTICS_PATH = EVIDENCE_PATH / "diagnostics.json"
RESULT_NOTE_PATH = HERE / "result.md"

UTC = timezone.utc
DAY = timedelta(days=1)
ONE = Decimal(1)
ZERO = Decimal(0)
LOOKBACK = 365
EXPECTED_CHECKPOINT_SEMANTIC_DIGEST = (
    "055f2c5ea678550094ac6e99f885c4a33f0c1efdbee55ef216a5c1f0dc7528ad"
)
SEMANTIC_FILES = ("README.md", "sources.md", "preregistration.md", "study.py")
REQUIRED_ROW_FIELDS = {"asset", "time", "CapMVRVCur", "PriceUSD"}
OPTIONAL_ROW_FIELDS = {
    "CapMVRVCur-status",
    "CapMVRVCur-status-time",
    "PriceUSD-status",
    "PriceUSD-status-time",
}
ALLOWED_STATUS_VALUES = {"reviewed", "revised"}
TRANSIENT_CACHE_NAMES = {".ruff_cache", "__pycache__"}
DAILY_LABEL_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T00:00:00\.000000000Z$"
)
UTC_TIMESTAMP_PATTERN = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,9})?Z$"
)
TERMINAL_FAILURE_PATHS = (
    BINDING_FAILURE_PATH,
    PREFLIGHT_FAILURE_PATH,
    LOCK_FAILURE_PATH,
    REPLAY_FAILURE_PATH,
    QUALIFICATION_FAILURE_PATH,
)


class EvidenceIdentityError(RuntimeError):
    """A frozen source or structure identity failure, not a command-order error."""


def reject_terminal_failure_artifacts() -> None:
    existing = [path.name for path in TERMINAL_FAILURE_PATHS if path.exists()]
    if existing:
        raise RuntimeError(
            f"TERMINAL_CANNOT_DETERMINE_ARTIFACT_EXISTS:{sorted(existing)}"
        )


def as_evidence_identity_error(error: RuntimeError) -> EvidenceIdentityError:
    if isinstance(error, EvidenceIdentityError):
        return error
    return EvidenceIdentityError(str(error))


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
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise RuntimeError(f"DUPLICATE_JSON_KEY:{key}")
        result[key] = value
    return result


def unique_object_replay(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    seen: set[str] = set()
    for key, value in pairs:
        if key in seen:
            raise RuntimeError(f"REPLAY_DUPLICATE_JSON_KEY:{key}")
        seen.add(key)
        result[key] = value
    return result


def load_json_bytes(raw: bytes, *, replay: bool = False) -> dict[str, Any]:
    hook = unique_object_replay if replay else unique_object_main
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=hook)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("STRICT_JSON_PARSE_FAILED") from error
    if not isinstance(value, dict):
        raise RuntimeError("JSON_ROOT_OBJECT_REQUIRED")
    return value


def read_json(path: Path, *, replay: bool = False) -> dict[str, Any]:
    if not path.is_file() or path.is_symlink():
        raise RuntimeError(f"REGULAR_JSON_FILE_REQUIRED:{path}")
    return load_json_bytes(path.read_bytes(), replay=replay)


def verify_artifact(value: dict[str, Any], label: str) -> None:
    if value.get("artifact") != label:
        raise RuntimeError(f"ARTIFACT_TYPE_MISMATCH:{label}")
    expected = digest_object(without_digest(value))
    if value.get("canonical_digest") != expected:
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


def write_cannot_determine_failure(
    path: Path,
    *,
    artifact: str,
    checkpoint: dict[str, Any],
    stage: str,
    error: RuntimeError,
    links: dict[str, str],
) -> None:
    atomic_write_json(
        path,
        {
            "artifact": artifact,
            "candidate_id": checkpoint["candidate_id"],
            "failed_at_utc": utc_now(),
            "stage": stage,
            "error_code": str(error),
            "conclusion": "CANNOT_DETERMINE",
            "links": links,
            "outcome_values_included": False,
        },
    )
    lines = [
        "# BTC MVRV Momentum 365 日 long/cash 结果",
        "",
        "- 结论：`CANNOT_DETERMINE`",
        f"- 失败阶段：`{stage}`",
        f"- 固定错误码：`{str(error)}`",
        "",
        "来源身份、结构完整性或独立重放未通过，按冻结协议停止；"
        "不删除、填充、重取、换源或修改规则。",
        "",
    ]
    atomic_write_bytes(RESULT_NOTE_PATH, "\n".join(lines).encode("utf-8"))


def decimal_string(value: Decimal) -> str:
    if not value.is_finite():
        raise RuntimeError("NONFINITE_DECIMAL")
    if value == 0:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def jsonify(value: Any) -> Any:
    if isinstance(value, Decimal):
        return decimal_string(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(key): jsonify(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonify(item) for item in value]
    return value


def positive_decimal(value: object, label: str) -> Decimal:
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
    executable = Path(sys.executable).resolve()
    return {
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "python_executable_path": str(executable),
        "python_executable_sha256": digest_path(executable),
        "platform": platform.platform(),
        "decimal_precision": str(getcontext().prec),
        "decimal_rounding": getcontext().rounding,
    }


def validate_checkpoint(checkpoint: dict[str, Any], *, draft: bool) -> None:
    semantic_digest = digest_object(checkpoint_semantics(checkpoint))
    if semantic_digest != EXPECTED_CHECKPOINT_SEMANTIC_DIGEST:
        raise RuntimeError(
            f"CHECKPOINT_SEMANTIC_DIGEST_MISMATCH:{semantic_digest}"
        )
    if checkpoint.get("research_type") != "STRATEGY_CANDIDATE":
        raise RuntimeError("RESEARCH_TYPE_CHANGED")
    if checkpoint.get("study_subtype") != (
        "EXTERNAL_RULE_TRANSLATION_SOURCE_TRANSFER"
    ):
        raise RuntimeError("STUDY_SUBTYPE_CHANGED")
    if checkpoint["signal"]["lookback_days"] != LOOKBACK:
        raise RuntimeError("LOOKBACK_CHANGED")
    if checkpoint["numeric_contract"] != {
        "engine": (
            "Python Decimal only; binary float is forbidden for data, signals, "
            "wealth, metrics and gates"
        ),
        "context_precision": 80,
        "rounding": "ROUND_HALF_EVEN",
        "intermediate_quantization": "forbidden",
        "signal_comparison": (
            "exact Decimal sum and cross multiplication; no division, epsilon "
            "or rounding"
        ),
        "natural_log": "Decimal.ln under the frozen context",
        "serialization": (
            "plain non-exponent decimal string; strip insignificant trailing "
            "fractional zeros and a trailing decimal point; serialize exact "
            "zero as 0"
        ),
    }:
        raise RuntimeError("NUMERIC_CONTRACT_CHANGED")
    if draft:
        if checkpoint.get("status") != "DRAFT_BEFORE_SEAL_AND_OUTCOME_READ":
            raise RuntimeError("CHECKPOINT_NOT_DRAFT")
        if "sealed_at_utc" in checkpoint or "canonical_digest" in checkpoint:
            raise RuntimeError("DRAFT_HAS_SEAL_FIELDS")
    else:
        if checkpoint.get("status") != "SEALED_BEFORE_OUTCOME_READ":
            raise RuntimeError("CHECKPOINT_NOT_SEALED")
        if not isinstance(checkpoint.get("sealed_at_utc"), str):
            raise RuntimeError("SEALED_TIME_MISSING")
        if checkpoint.get("canonical_digest") != digest_object(
            without_digest(checkpoint)
        ):
            raise RuntimeError("CHECKPOINT_CANONICAL_DIGEST_MISMATCH")


def reject_preseal_pollution() -> list[str]:
    expected = {
        CHECKPOINT_PATH.name,
        SEAL_PATH.name,
        *SEMANTIC_FILES,
    }
    expected.remove(SEAL_PATH.name)
    entries = {entry.name: entry for entry in HERE.iterdir()}
    actual_semantic = set(entries) - TRANSIENT_CACHE_NAMES
    if actual_semantic != expected:
        raise RuntimeError(
            f"PRESEAL_FILE_SET_MISMATCH:expected={sorted(expected)}:"
            f"actual={sorted(actual_semantic)}"
        )
    for name in expected:
        entry = entries[name]
        if not entry.is_file() or entry.is_symlink():
            raise RuntimeError(f"PRESEAL_REGULAR_FILE_REQUIRED:{entry.name}")
    ignored: list[str] = []
    for name in sorted(set(entries) & TRANSIENT_CACHE_NAMES):
        entry = entries[name]
        if not entry.is_dir() or entry.is_symlink():
            raise RuntimeError(f"TRANSIENT_CACHE_DIRECTORY_INVALID:{name}")
        ignored.append(name)
    return ignored


def seal() -> None:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint(checkpoint, draft=True)
    ignored_transient_entries = reject_preseal_pollution()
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
    atomic_write_json(
        SEAL_PATH,
        {
            "artifact": "seal",
            "candidate_id": sealed["candidate_id"],
            "sealed_at_utc": sealed["sealed_at_utc"],
            "checkpoint_sha256": digest_bytes(checkpoint_raw),
            "checkpoint_canonical_digest": sealed["canonical_digest"],
            "checkpoint_semantic_digest": EXPECTED_CHECKPOINT_SEMANTIC_DIGEST,
            "semantic_file_sha256": {
                name: digest_path(HERE / name) for name in SEMANTIC_FILES
            },
            "ignored_transient_entries": ignored_transient_entries,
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
    if seal_value["checkpoint_semantic_digest"] != (
        EXPECTED_CHECKPOINT_SEMANTIC_DIGEST
    ):
        raise RuntimeError("SEALED_SEMANTIC_DIGEST_CHANGED")
    expected_files = {name: digest_path(HERE / name) for name in SEMANTIC_FILES}
    if seal_value["semantic_file_sha256"] != expected_files:
        raise RuntimeError("SEALED_SEMANTIC_FILE_CHANGED")
    if seal_value["environment"] != environment_identity():
        raise RuntimeError("SEALED_ENVIRONMENT_CHANGED")
    return checkpoint, seal_value


def resolve_source_paths(
    checkpoint: dict[str, Any],
) -> tuple[Path, Path]:
    binding = checkpoint["source_binding"]
    raw_path = (HERE / binding["relative_raw_path"]).resolve()
    manifest_path = (
        HERE / binding["upstream_manifest_relative_path"]
    ).resolve()
    for path in (raw_path, manifest_path):
        if not path.is_file() or path.is_symlink():
            raise RuntimeError(f"REGULAR_SOURCE_FILE_REQUIRED:{path}")
    return raw_path, manifest_path


def header_map(page: dict[str, Any]) -> dict[str, str]:
    pairs = page.get("response_headers")
    if not isinstance(pairs, list):
        raise RuntimeError("MANIFEST_RESPONSE_HEADERS_REQUIRED")
    result: dict[str, str] = {}
    for pair in pairs:
        if (
            not isinstance(pair, list)
            or len(pair) != 2
            or not all(isinstance(item, str) for item in pair)
        ):
            raise RuntimeError("MANIFEST_RESPONSE_HEADER_PAIR_INVALID")
        key = pair[0].lower()
        if key in result:
            raise RuntimeError(f"MANIFEST_DUPLICATE_RESPONSE_HEADER:{key}")
        result[key] = pair[1]
    return result


def validate_upstream_manifest(
    checkpoint: dict[str, Any],
    raw_path: Path,
    manifest_path: Path,
) -> dict[str, Any]:
    binding = checkpoint["source_binding"]
    if manifest_path.stat().st_size != binding["upstream_manifest_byte_count"]:
        raise RuntimeError("UPSTREAM_MANIFEST_BYTE_COUNT_MISMATCH")
    if digest_path(manifest_path) != binding["upstream_manifest_raw_sha256"]:
        raise RuntimeError("UPSTREAM_MANIFEST_RAW_HASH_MISMATCH")
    manifest = read_json(manifest_path)
    expected_canonical = binding["upstream_manifest_canonical_digest"]
    if manifest.get("canonical_digest") != expected_canonical:
        raise RuntimeError("UPSTREAM_MANIFEST_DECLARED_DIGEST_MISMATCH")
    if digest_object(without_digest(manifest)) != expected_canonical:
        raise RuntimeError("UPSTREAM_MANIFEST_RECOMPUTED_DIGEST_MISMATCH")
    required = binding["required_manifest_identity"]
    if manifest.get("first_request_url") != binding["exact_request_url"]:
        raise RuntimeError("UPSTREAM_FIRST_REQUEST_URL_MISMATCH")
    if manifest.get("page_count") != required["page_count"]:
        raise RuntimeError("UPSTREAM_PAGE_COUNT_MISMATCH")
    pages = manifest.get("pages")
    if not isinstance(pages, list) or len(pages) != 1:
        raise RuntimeError("UPSTREAM_SINGLE_PAGE_REQUIRED")
    page = pages[0]
    if not isinstance(page, dict):
        raise RuntimeError("UPSTREAM_PAGE_OBJECT_REQUIRED")
    checks = {
        "filename": required["filename"],
        "http_status": required["http_status"],
        "acquired_at_utc": required["acquired_at_utc"],
        "byte_count": required["byte_count"],
        "row_count": required["row_count"],
        "sha256": required["raw_sha256"],
        "request_url": binding["exact_request_url"],
        "final_url": binding["exact_request_url"],
    }
    for key, expected in checks.items():
        if page.get(key) != expected:
            raise RuntimeError(f"UPSTREAM_PAGE_IDENTITY_MISMATCH:{key}")
    if page.get("returned_next_page_url") is not None:
        raise RuntimeError("UPSTREAM_UNEXPECTED_NEXT_PAGE")
    headers = header_map(page)
    if not headers.get("content-type", "").lower().startswith(
        required["content_type_prefix"]
    ):
        raise RuntimeError("UPSTREAM_CONTENT_TYPE_MISMATCH")
    if raw_path.stat().st_size != binding["raw_byte_count"]:
        raise RuntimeError("RAW_BYTE_COUNT_MISMATCH")
    if digest_path(raw_path) != binding["raw_sha256"]:
        raise RuntimeError("RAW_HASH_MISMATCH")
    return manifest


def bind_source() -> None:
    checkpoint, seal_value = verify_seal()
    reject_terminal_failure_artifacts()
    try:
        raw_path, manifest_path = resolve_source_paths(checkpoint)
        manifest = validate_upstream_manifest(
            checkpoint, raw_path, manifest_path
        )
    except RuntimeError as error:
        evidence_error = as_evidence_identity_error(error)
        write_cannot_determine_failure(
            BINDING_FAILURE_PATH,
            artifact="source_binding_failure",
            checkpoint=checkpoint,
            stage="bind-source",
            error=evidence_error,
            links={
                "seal_digest": seal_value["canonical_digest"],
                "checkpoint_digest": checkpoint["canonical_digest"],
            },
        )
        print("CANNOT_DETERMINE_SOURCE_BINDING")
        return
    binding = checkpoint["source_binding"]
    atomic_write_json(
        BINDING_PATH,
        {
            "artifact": "source_binding",
            "candidate_id": checkpoint["candidate_id"],
            "bound_at_utc": utc_now(),
            "seal_digest": seal_value["canonical_digest"],
            "checkpoint_digest": checkpoint["canonical_digest"],
            "relative_raw_path": binding["relative_raw_path"],
            "relative_manifest_path": binding[
                "upstream_manifest_relative_path"
            ],
            "raw_sha256": digest_path(raw_path),
            "raw_byte_count": raw_path.stat().st_size,
            "manifest_raw_sha256": digest_path(manifest_path),
            "manifest_byte_count": manifest_path.stat().st_size,
            "manifest_canonical_digest": manifest["canonical_digest"],
            "manifest_page_count": manifest["page_count"],
            "outcome_values_parsed": False,
        },
    )
    print("SOURCE_BOUND_WITHOUT_VALUE_PARSE")


def verify_binding(
    checkpoint: dict[str, Any], seal_value: dict[str, Any]
) -> tuple[dict[str, Any], Path]:
    if not BINDING_PATH.exists():
        raise RuntimeError("PRECONDITION_SOURCE_BINDING_MISSING")
    try:
        value = read_json(BINDING_PATH)
        verify_artifact(value, "source_binding")
        if value["seal_digest"] != seal_value["canonical_digest"]:
            raise RuntimeError("SOURCE_BINDING_SEAL_CHANGED")
        if value["checkpoint_digest"] != checkpoint["canonical_digest"]:
            raise RuntimeError("SOURCE_BINDING_CHECKPOINT_CHANGED")
        raw_path, manifest_path = resolve_source_paths(checkpoint)
        manifest = validate_upstream_manifest(
            checkpoint, raw_path, manifest_path
        )
        expected = {
            "raw_sha256": digest_path(raw_path),
            "raw_byte_count": raw_path.stat().st_size,
            "manifest_raw_sha256": digest_path(manifest_path),
            "manifest_byte_count": manifest_path.stat().st_size,
            "manifest_canonical_digest": manifest["canonical_digest"],
            "manifest_page_count": manifest["page_count"],
        }
        for key, item in expected.items():
            if value.get(key) != item:
                raise RuntimeError(f"SOURCE_BINDING_CHANGED:{key}")
    except RuntimeError as error:
        raise as_evidence_identity_error(error) from error
    return value, raw_path


def parse_utc_timestamp(
    value: object, label: str
) -> tuple[datetime, int]:
    if not isinstance(value, str) or not UTC_TIMESTAMP_PATTERN.fullmatch(value):
        raise RuntimeError(f"UTC_TIMESTAMP_REQUIRED:{label}")
    body = value[:-1]
    if "." in body:
        whole_seconds, fractional = body.split(".", 1)
    else:
        whole_seconds, fractional = body, ""
    try:
        parsed = datetime.strptime(
            whole_seconds, "%Y-%m-%dT%H:%M:%S"
        ).replace(tzinfo=UTC)
    except ValueError as error:
        raise RuntimeError(f"UTC_TIMESTAMP_INVALID:{label}") from error
    nanoseconds = int(fractional.ljust(9, "0")) if fractional else 0
    return parsed, nanoseconds


def parse_daily_label(value: object, label: str) -> date:
    if not isinstance(value, str) or not DAILY_LABEL_PATTERN.fullmatch(value):
        raise RuntimeError(f"DAILY_LABEL_REQUIRED:{label}")
    try:
        return date.fromisoformat(value[:10])
    except ValueError as error:
        raise RuntimeError(f"DAILY_LABEL_INVALID:{label}") from error


def validate_status_pair(
    row: dict[str, Any],
    metric: str,
    row_date: date,
    acquisition: tuple[datetime, int],
) -> str | None:
    status_key = f"{metric}-status"
    time_key = f"{metric}-status-time"
    has_status = status_key in row
    has_time = time_key in row
    if has_status != has_time:
        raise RuntimeError(f"STATUS_PAIR_REQUIRED:{metric}:{row_date}")
    if not has_status:
        return None
    status = row[status_key]
    if not isinstance(status, str) or status not in ALLOWED_STATUS_VALUES:
        raise RuntimeError(f"STATUS_VALUE_FORBIDDEN:{metric}:{row_date}")
    status_time = parse_utc_timestamp(row[time_key], time_key)
    earliest = (
        datetime.combine(row_date + DAY, datetime.min.time(), UTC),
        0,
    )
    if status_time < earliest or status_time > acquisition:
        raise RuntimeError(f"STATUS_TIME_OUT_OF_BOUNDS:{metric}:{row_date}")
    return status


def parse_rows(
    raw: bytes,
    checkpoint: dict[str, Any],
    *,
    replay: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    root = load_json_bytes(raw, replay=replay)
    if "data" not in root or not set(root).issubset(
        {"data", "next_page_token", "next_page_url"}
    ):
        raise RuntimeError("RAW_ROOT_KEYS_INVALID")
    for key in ("next_page_token", "next_page_url"):
        if key in root and root[key] is not None:
            raise RuntimeError(f"UNEXPECTED_PAGINATION:{key}")
    data = root["data"]
    if not isinstance(data, list):
        raise RuntimeError("RAW_DATA_ARRAY_REQUIRED")
    binding = checkpoint["source_binding"]
    acquisition = parse_utc_timestamp(
        binding["upstream_acquired_at_utc"], "upstream_acquired_at_utc"
    )
    rows: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {}
    previous: date | None = None
    for index, raw_row in enumerate(data):
        if not isinstance(raw_row, dict):
            raise RuntimeError(f"ROW_OBJECT_REQUIRED:{index}")
        keys = set(raw_row)
        if not REQUIRED_ROW_FIELDS.issubset(keys):
            raise RuntimeError(f"ROW_REQUIRED_FIELDS_MISSING:{index}")
        if not keys.issubset(REQUIRED_ROW_FIELDS | OPTIONAL_ROW_FIELDS):
            raise RuntimeError(f"ROW_UNEXPECTED_FIELDS:{index}")
        row_date = parse_daily_label(raw_row["time"], f"time:{index}")
        if raw_row["asset"] != "btc":
            raise RuntimeError(f"ROW_ASSET_MISMATCH:{index}")
        mvrv = positive_decimal(raw_row["CapMVRVCur"], f"mvrv:{index}")
        price = positive_decimal(raw_row["PriceUSD"], f"price:{index}")
        if previous is not None and row_date != previous + DAY:
            raise RuntimeError(f"ROW_DATE_NOT_CONSECUTIVE:{index}")
        previous = row_date
        for metric in ("CapMVRVCur", "PriceUSD"):
            status = validate_status_pair(
                raw_row, metric, row_date, acquisition
            )
            if status is not None:
                key = f"{metric}:{status}"
                status_counts[key] = status_counts.get(key, 0) + 1
        rows.append(
            {
                "date": row_date,
                "mvrv": mvrv,
                "price": price,
                "mvrv_text": raw_row["CapMVRVCur"],
                "price_text": raw_row["PriceUSD"],
            }
        )
    if len(rows) != binding["expected_row_count"]:
        raise RuntimeError("ROW_COUNT_MISMATCH")
    if not rows:
        raise RuntimeError("EMPTY_DATA")
    if rows[0]["date"].isoformat() != binding["expected_first_date"]:
        raise RuntimeError("FIRST_DATE_MISMATCH")
    if rows[-1]["date"].isoformat() != binding["expected_last_date"]:
        raise RuntimeError("LAST_DATE_MISMATCH")
    return rows, status_counts


def preflight() -> None:
    checkpoint, seal_value = verify_seal()
    reject_terminal_failure_artifacts()
    try:
        binding, raw_path = verify_binding(checkpoint, seal_value)
        try:
            rows, status_counts = parse_rows(
                raw_path.read_bytes(), checkpoint
            )
        except RuntimeError as error:
            raise as_evidence_identity_error(error) from error
    except EvidenceIdentityError as error:
        write_cannot_determine_failure(
            PREFLIGHT_FAILURE_PATH,
            artifact="structure_preflight_failure",
            checkpoint=checkpoint,
            stage="structure-preflight",
            error=error,
            links={
                "seal_digest": seal_value["canonical_digest"],
                "checkpoint_digest": checkpoint["canonical_digest"],
            },
        )
        print("CANNOT_DETERMINE_STRUCTURE_PREFLIGHT")
        return
    atomic_write_json(
        PREFLIGHT_PATH,
        {
            "artifact": "preflight",
            "candidate_id": checkpoint["candidate_id"],
            "completed_at_utc": utc_now(),
            "seal_digest": seal_value["canonical_digest"],
            "binding_digest": binding["canonical_digest"],
            "raw_sha256": digest_path(raw_path),
            "row_count": len(rows),
            "first_date": rows[0]["date"].isoformat(),
            "last_date": rows[-1]["date"].isoformat(),
            "consecutive_daily_rows": True,
            "metric_json_type": "decimal_strings",
            "status_counts": dict(sorted(status_counts.items())),
            "outcomes_computed": False,
            "structure_gate": "PASS",
        },
    )
    print("STRUCTURE_PREFLIGHT_PASS_NO_OUTCOMES")


def verify_preflight(
    checkpoint: dict[str, Any],
    seal_value: dict[str, Any],
    binding: dict[str, Any],
) -> dict[str, Any]:
    if not PREFLIGHT_PATH.exists():
        raise RuntimeError("PRECONDITION_PREFLIGHT_MISSING")
    try:
        value = read_json(PREFLIGHT_PATH)
        verify_artifact(value, "preflight")
        if value["seal_digest"] != seal_value["canonical_digest"]:
            raise RuntimeError("PREFLIGHT_SEAL_CHANGED")
        if value["binding_digest"] != binding["canonical_digest"]:
            raise RuntimeError("PREFLIGHT_BINDING_CHANGED")
        expected = checkpoint["source_binding"]
        if (
            value["structure_gate"] != "PASS"
            or value["row_count"] != expected["expected_row_count"]
            or value["first_date"] != expected["expected_first_date"]
            or value["last_date"] != expected["expected_last_date"]
        ):
            raise RuntimeError("PREFLIGHT_IDENTITY_CHANGED")
    except RuntimeError as error:
        raise as_evidence_identity_error(error) from error
    return value


def pre_result_lock() -> None:
    checkpoint, seal_value = verify_seal()
    reject_terminal_failure_artifacts()
    try:
        binding, _ = verify_binding(checkpoint, seal_value)
        preflight_value = verify_preflight(
            checkpoint, seal_value, binding
        )
    except EvidenceIdentityError as error:
        write_cannot_determine_failure(
            LOCK_FAILURE_PATH,
            artifact="pre_result_lock_failure",
            checkpoint=checkpoint,
            stage="pre-result-lock-source-revalidation",
            error=error,
            links={
                "seal_digest": seal_value["canonical_digest"],
                "checkpoint_digest": checkpoint["canonical_digest"],
            },
        )
        print("CANNOT_DETERMINE_PRE_RESULT_LOCK")
        return
    atomic_write_json(
        LOCK_PATH,
        {
            "artifact": "pre_result_lock",
            "candidate_id": checkpoint["candidate_id"],
            "locked_at_utc": utc_now(),
            "seal_digest": seal_value["canonical_digest"],
            "checkpoint_digest": checkpoint["canonical_digest"],
            "binding_digest": binding["canonical_digest"],
            "preflight_digest": preflight_value["canonical_digest"],
            "protocol_review": "PASS_BEFORE_SOURCE_VALUE_ANALYSIS",
            "source_structure_review": "PASS_BEFORE_OUTCOME_ANALYSIS",
            "next_allowed_stage": "analyze_once",
        },
    )
    print("PRE_RESULT_LOCKED")


def verify_lock_chain() -> tuple[
    dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any], Path
]:
    checkpoint, seal_value = verify_seal()
    binding, raw_path = verify_binding(checkpoint, seal_value)
    preflight_value = verify_preflight(checkpoint, seal_value, binding)
    lock_value = read_json(LOCK_PATH)
    verify_artifact(lock_value, "pre_result_lock")
    links = {
        "seal_digest": seal_value["canonical_digest"],
        "checkpoint_digest": checkpoint["canonical_digest"],
        "binding_digest": binding["canonical_digest"],
        "preflight_digest": preflight_value["canonical_digest"],
    }
    for key, expected in links.items():
        if lock_value.get(key) != expected:
            raise RuntimeError(f"LOCK_CHAIN_CHANGED:{key}")
    return checkpoint, seal_value, binding, lock_value, raw_path


def exact_decimal_sum(values: Iterable[Decimal]) -> Decimal:
    items = list(values)
    if not items:
        return ZERO
    minimum_exponent = min(item.as_tuple().exponent for item in items)
    total = 0
    for item in items:
        parts = item.as_tuple()
        coefficient = int("".join(str(digit) for digit in parts.digits) or "0")
        if parts.sign:
            coefficient = -coefficient
        total += coefficient * (10 ** (parts.exponent - minimum_exponent))
    sign = 1 if total < 0 else 0
    digits = tuple(int(character) for character in str(abs(total))) or (0,)
    return Decimal((sign, digits, minimum_exponent))


def exact_multiply_integer(value: Decimal, multiplier: int) -> Decimal:
    parts = value.as_tuple()
    coefficient = int("".join(str(digit) for digit in parts.digits) or "0")
    if parts.sign:
        coefficient = -coefficient
    coefficient *= multiplier
    sign = 1 if coefficient < 0 else 0
    digits = tuple(int(character) for character in str(abs(coefficient))) or (0,)
    return Decimal((sign, digits, parts.exponent))


def build_targets_main(
    rows: list[dict[str, Any]],
) -> tuple[dict[date, int], dict[date, Decimal]]:
    targets: dict[date, int] = {}
    oscillators: dict[date, Decimal] = {}
    for index in range(LOOKBACK - 1, len(rows)):
        values = [rows[position]["mvrv"] for position in range(index - 364, index + 1)]
        total = exact_decimal_sum(values)
        current = rows[index]["mvrv"]
        targets[rows[index]["date"]] = int(
            exact_multiply_integer(current, LOOKBACK) > total
        )
        average = total / Decimal(LOOKBACK)
        oscillators[rows[index]["date"]] = current / average - ONE
    return targets, oscillators


def replay_target(values: list[Decimal]) -> int:
    maximum_integer_digits = max(max(item.adjusted() + 1, 1) for item in values)
    minimum_exponent = min(item.as_tuple().exponent for item in values)
    precision = max(
        80,
        maximum_integer_digits - minimum_exponent + len(str(len(values))) + 4,
    )
    with localcontext() as context:
        context.prec = precision
        context.rounding = ROUND_HALF_EVEN
        total = sum(values, ZERO)
        current_scaled = values[-1] * Decimal(len(values))
        return int(current_scaled > total)


def build_targets_replay(rows: list[dict[str, Any]]) -> dict[date, int]:
    result: dict[date, int] = {}
    for index in range(364, len(rows)):
        window = [
            rows[index - offset]["mvrv"]
            for offset in range(364, -1, -1)
        ]
        result[rows[index]["date"]] = replay_target(window)
    return result


def maximum_drawdown(equities: list[Decimal]) -> Decimal:
    peak = ONE
    worst = ZERO
    for equity in equities:
        if equity > peak:
            peak = equity
        drawdown = equity / peak - ONE
        if drawdown < worst:
            worst = drawdown
    return worst


def positive_log_concentration(
    completed_factors: list[Decimal],
    open_factor: Decimal | None,
) -> Decimal | None:
    factors = list(completed_factors)
    if open_factor is not None:
        factors.append(open_factor)
    contributions = [factor.ln() for factor in factors if factor > ONE]
    if not contributions:
        return None
    return max(contributions) / sum(contributions, ZERO)


def maximum_drawdown_replay(equities: list[Decimal]) -> Decimal:
    index = 0
    running_high = ONE
    minimum_ratio = ONE
    while index < len(equities):
        value = equities[index]
        running_high = value if value > running_high else running_high
        ratio = value / running_high
        minimum_ratio = ratio if ratio < minimum_ratio else minimum_ratio
        index += 1
    return minimum_ratio - ONE


def positive_log_concentration_replay(
    completed_factors: list[Decimal],
    open_factor: Decimal | None,
) -> Decimal | None:
    positive_logs: list[Decimal] = []
    index = 0
    combined = completed_factors + (
        [open_factor] if open_factor is not None else []
    )
    while index < len(combined):
        factor = combined[index]
        if factor > ONE:
            positive_logs.append(factor.ln())
        index += 1
    if len(positive_logs) == 0:
        return None
    largest = positive_logs[0]
    total = ZERO
    for contribution in positive_logs:
        total += contribution
        if contribution > largest:
            largest = contribution
    return largest / total


def execute_transition(
    *,
    target: int,
    price: Decimal,
    cost_rate: Decimal,
    cash: Decimal,
    units: Decimal,
    pre_entry_cash: Decimal | None,
) -> tuple[Decimal, Decimal, Decimal | None, Decimal, Decimal | None]:
    if target == 1:
        if units != ZERO or pre_entry_cash is not None:
            raise RuntimeError("BUY_STATE_INVALID")
        cost = cash * cost_rate
        entry_cash = cash
        units = (cash - cost) / price
        return ZERO, units, entry_cash, cost, None
    if units <= ZERO or pre_entry_cash is None:
        raise RuntimeError("SELL_STATE_INVALID")
    gross = units * price
    cost = gross * cost_rate
    cash = gross - cost
    factor = cash / pre_entry_cash
    return cash, ZERO, None, cost, factor


def simulate_main(
    rows: list[dict[str, Any]],
    targets: dict[date, int],
    *,
    signal_start: date,
    end: date,
    offset_days: int,
    cost_rate: Decimal,
) -> dict[str, Any]:
    rows_by_date = {row["date"]: row for row in rows}
    first_evaluation = signal_start + timedelta(days=offset_days)
    cash = ONE
    units = ZERO
    position = 0
    pre_entry_cash: Decimal | None = None
    pending: dict[str, Any] | None = None
    orders: list[dict[str, Any]] = []
    discarded: list[dict[str, Any]] = []
    completed_factors: list[Decimal] = []
    records: list[dict[str, Any]] = []
    cursor = signal_start
    while cursor <= end:
        row = rows_by_date.get(cursor)
        if row is None:
            raise RuntimeError(f"SIMULATION_ROW_MISSING:{cursor}")
        price = row["price"]
        if pending is not None and pending["execute_label"] == cursor:
            target = pending["target"]
            (
                cash,
                units,
                pre_entry_cash,
                transition_cost,
                completed_factor,
            ) = execute_transition(
                target=target,
                price=price,
                cost_rate=cost_rate,
                cash=cash,
                units=units,
                pre_entry_cash=pre_entry_cash,
            )
            position = target
            order = {
                "signal_date": pending["signal_date"],
                "execute_label": cursor,
                "actual_execute_time": cursor + DAY,
                "target": target,
                "price": price,
                "cost": transition_cost,
            }
            orders.append(order)
            if completed_factor is not None:
                completed_factors.append(completed_factor)
            pending = None
        if cursor >= first_evaluation:
            equity = cash if position == 0 else units * price
            records.append(
                {
                    "label": cursor,
                    "actual_fixing": cursor + DAY,
                    "equity": equity,
                    "position": position,
                    "price": price,
                }
            )
        target = targets.get(cursor)
        if target is None:
            raise RuntimeError(f"SIGNAL_NOT_AVAILABLE:{cursor}")
        if pending is not None:
            discarded.append(
                {
                    "signal_date": cursor,
                    "target": target,
                    "pending_execute_label": pending["execute_label"],
                }
            )
        elif target != position:
            pending = {
                "signal_date": cursor,
                "execute_label": cursor + timedelta(days=offset_days),
                "target": target,
            }
        cursor += DAY
    if not records or records[0]["label"] != first_evaluation:
        raise RuntimeError("FIRST_EVALUATION_RECORD_MISSING")
    terminal_equity = records[-1]["equity"]
    open_factor = (
        terminal_equity / pre_entry_cash
        if position == 1 and pre_entry_cash is not None
        else None
    )
    return {
        "signal_start": signal_start,
        "end": end,
        "first_evaluation_label": first_evaluation,
        "offset_days": offset_days,
        "cost_rate": cost_rate,
        "records": records,
        "orders": orders,
        "discarded_signals": discarded,
        "completed_factors": completed_factors,
        "open_factor": open_factor,
        "terminal_pending": pending,
        "terminal_position": position,
    }


def simulate_replay(
    rows: list[dict[str, Any]],
    targets: dict[date, int],
    *,
    signal_start: date,
    end: date,
    offset_days: int,
    cost_rate: Decimal,
) -> dict[str, Any]:
    start_index = next(
        index for index, row in enumerate(rows) if row["date"] == signal_start
    )
    end_index = next(index for index, row in enumerate(rows) if row["date"] == end)
    first_evaluation = signal_start + timedelta(days=offset_days)
    state: dict[str, Any] = {
        "cash": ONE,
        "units": ZERO,
        "position": 0,
        "entry_cash": None,
        "pending": None,
    }
    executions: list[dict[str, Any]] = []
    ignored: list[dict[str, Any]] = []
    episodes: list[Decimal] = []
    marks: list[dict[str, Any]] = []
    for row in rows[start_index : end_index + 1]:
        label = row["date"]
        price = row["price"]
        action = state["pending"]
        if action is not None and action["execute_label"] == label:
            target = action["target"]
            old_cash = state["cash"]
            old_units = state["units"]
            old_entry = state["entry_cash"]
            if target == 1:
                fee = old_cash * cost_rate
                state["cash"] = ZERO
                state["units"] = (old_cash - fee) / price
                state["entry_cash"] = old_cash
            else:
                gross = old_units * price
                fee = gross * cost_rate
                state["cash"] = gross - fee
                state["units"] = ZERO
                if old_entry is None:
                    raise RuntimeError("REPLAY_ENTRY_CASH_MISSING")
                episodes.append(state["cash"] / old_entry)
                state["entry_cash"] = None
            state["position"] = target
            executions.append(
                {
                    "signal_date": action["signal_date"],
                    "execute_label": label,
                    "actual_execute_time": label + DAY,
                    "target": target,
                    "price": price,
                    "cost": fee,
                }
            )
            state["pending"] = None
        if label >= first_evaluation:
            wealth = (
                state["cash"]
                if state["position"] == 0
                else state["units"] * price
            )
            marks.append(
                {
                    "label": label,
                    "actual_fixing": label + DAY,
                    "equity": wealth,
                    "position": state["position"],
                    "price": price,
                }
            )
        desired = targets[label]
        if state["pending"] is not None:
            ignored.append(
                {
                    "signal_date": label,
                    "target": desired,
                    "pending_execute_label": state["pending"]["execute_label"],
                }
            )
        elif desired != state["position"]:
            state["pending"] = {
                "signal_date": label,
                "execute_label": label + timedelta(days=offset_days),
                "target": desired,
            }
    if not marks or marks[0]["label"] != first_evaluation:
        raise RuntimeError("REPLAY_FIRST_EVALUATION_RECORD_MISSING")
    terminal_equity = marks[-1]["equity"]
    open_factor = None
    if state["position"] == 1:
        if state["entry_cash"] is None:
            raise RuntimeError("REPLAY_OPEN_ENTRY_CASH_MISSING")
        open_factor = terminal_equity / state["entry_cash"]
    return {
        "signal_start": signal_start,
        "end": end,
        "first_evaluation_label": first_evaluation,
        "offset_days": offset_days,
        "cost_rate": cost_rate,
        "records": marks,
        "orders": executions,
        "discarded_signals": ignored,
        "completed_factors": episodes,
        "open_factor": open_factor,
        "terminal_pending": state["pending"],
        "terminal_position": state["position"],
    }


def benchmark_metrics(
    records: list[dict[str, Any]], cost_rate: Decimal
) -> dict[str, Any]:
    entry_price = records[0]["price"]
    units = (ONE - cost_rate) / entry_price
    equities = [units * record["price"] for record in records]
    return {
        "terminal_wealth": equities[-1],
        "terminal_return": equities[-1] - ONE,
        "mdd": maximum_drawdown(equities),
        "equities": equities,
        "entry_price": entry_price,
    }


def simulation_summary(simulation: dict[str, Any]) -> dict[str, Any]:
    records = simulation["records"]
    equities = [record["equity"] for record in records]
    benchmark = benchmark_metrics(records, simulation["cost_rate"])
    completed = simulation["completed_factors"]
    positive_completed = sum(factor > ONE for factor in completed)
    completed_fraction = (
        Decimal(positive_completed) / Decimal(len(completed))
        if completed
        else ZERO
    )
    concentration = positive_log_concentration(
        completed, simulation["open_factor"]
    )
    exposure = Decimal(
        sum(record["position"] == 1 for record in records)
    ) / Decimal(len(records))
    terminal = equities[-1]
    return {
        "signal_start": simulation["signal_start"],
        "end": simulation["end"],
        "first_evaluation_label": simulation["first_evaluation_label"],
        "first_actual_fixing": simulation["first_evaluation_label"] + DAY,
        "terminal_wealth": terminal,
        "terminal_return": terminal - ONE,
        "benchmark_terminal_wealth": benchmark["terminal_wealth"],
        "benchmark_terminal_return": benchmark["terminal_return"],
        "terminal_relative_to_bh": terminal / benchmark["terminal_wealth"] - ONE,
        "mdd": maximum_drawdown(equities),
        "benchmark_mdd": benchmark["mdd"],
        "mdd_improvement": maximum_drawdown(equities) - benchmark["mdd"],
        "exposure_fraction": exposure,
        "transition_count": len(simulation["orders"]),
        "completed_episode_count": len(completed),
        "positive_completed_episode_count": positive_completed,
        "positive_completed_episode_fraction": completed_fraction,
        "positive_log_episode_concentration": concentration,
        "terminal_open_episode": simulation["open_factor"] is not None,
        "terminal_pending": simulation["terminal_pending"] is not None,
        "discarded_signal_count": len(simulation["discarded_signals"]),
        "evaluation_fixing_count": len(records),
    }


def benchmark_metrics_replay(
    records: list[dict[str, Any]], cost_rate: Decimal
) -> dict[str, Any]:
    first_price = records[0]["price"]
    purchased_units = (ONE - cost_rate) / first_price
    path: list[Decimal] = []
    for record in records:
        path.append(purchased_units * record["price"])
    terminal = path[len(path) - 1]
    return {
        "terminal_wealth": terminal,
        "terminal_return": terminal - ONE,
        "mdd": maximum_drawdown_replay(path),
        "equities": path,
        "entry_price": first_price,
    }


def simulation_summary_replay(simulation: dict[str, Any]) -> dict[str, Any]:
    marks = simulation["records"]
    equity_path: list[Decimal] = []
    btc_fixings = 0
    for mark in marks:
        equity_path.append(mark["equity"])
        btc_fixings += int(mark["position"] == 1)
    benchmark = benchmark_metrics_replay(marks, simulation["cost_rate"])
    episode_factors = simulation["completed_factors"]
    positive_episodes = 0
    for factor in episode_factors:
        positive_episodes += int(factor > ONE)
    episode_fraction = ZERO
    if len(episode_factors) > 0:
        episode_fraction = Decimal(positive_episodes) / Decimal(
            len(episode_factors)
        )
    concentration = positive_log_concentration_replay(
        episode_factors, simulation["open_factor"]
    )
    terminal = equity_path[-1]
    strategy_mdd = maximum_drawdown_replay(equity_path)
    return {
        "signal_start": simulation["signal_start"],
        "end": simulation["end"],
        "first_evaluation_label": simulation["first_evaluation_label"],
        "first_actual_fixing": simulation["first_evaluation_label"] + DAY,
        "terminal_wealth": terminal,
        "terminal_return": terminal - ONE,
        "benchmark_terminal_wealth": benchmark["terminal_wealth"],
        "benchmark_terminal_return": benchmark["terminal_return"],
        "terminal_relative_to_bh": terminal / benchmark["terminal_wealth"] - ONE,
        "mdd": strategy_mdd,
        "benchmark_mdd": benchmark["mdd"],
        "mdd_improvement": strategy_mdd - benchmark["mdd"],
        "exposure_fraction": Decimal(btc_fixings) / Decimal(len(marks)),
        "transition_count": len(simulation["orders"]),
        "completed_episode_count": len(episode_factors),
        "positive_completed_episode_count": positive_episodes,
        "positive_completed_episode_fraction": episode_fraction,
        "positive_log_episode_concentration": concentration,
        "terminal_open_episode": simulation["open_factor"] is not None,
        "terminal_pending": simulation["terminal_pending"] is not None,
        "discarded_signal_count": len(simulation["discarded_signals"]),
        "evaluation_fixing_count": len(marks),
    }


def window_start(
    checkpoint: dict[str, Any],
    rows: list[dict[str, Any]],
    name: str,
) -> date:
    value = checkpoint["windows"][name]["signal_start"]
    if value == "FIRST_DATE_WITH_365_CONSECUTIVE_ROWS":
        return rows[LOOKBACK - 1]["date"]
    return date.fromisoformat(value)


def protocol_segments(
    checkpoint: dict[str, Any], simulation: dict[str, Any]
) -> list[dict[str, Any]]:
    equities = {
        record["actual_fixing"]: record["equity"]
        for record in simulation["records"]
    }
    prices = {
        record["actual_fixing"]: record["price"]
        for record in simulation["records"]
    }
    output: list[dict[str, Any]] = []
    for segment in checkpoint["protocol_clock_segments"]:
        start = date.fromisoformat(segment["start_actual"])
        end = date.fromisoformat(segment["end_actual"])
        if start not in equities or end not in equities:
            raise RuntimeError(f"PROTOCOL_ENDPOINT_MISSING:{segment['label']}")
        strategy_factor = equities[end] / equities[start]
        benchmark_factor = prices[end] / prices[start]
        output.append(
            {
                "label": segment["label"],
                "start_actual": start,
                "end_actual": end,
                "strategy_factor": strategy_factor,
                "benchmark_price_factor": benchmark_factor,
                "relative": strategy_factor / benchmark_factor - ONE,
            }
        )
    return output


def protocol_segments_replay(
    checkpoint: dict[str, Any], simulation: dict[str, Any]
) -> list[dict[str, Any]]:
    marks = simulation["records"]
    output: list[dict[str, Any]] = []
    for segment in checkpoint["protocol_clock_segments"]:
        start = date.fromisoformat(segment["start_actual"])
        end = date.fromisoformat(segment["end_actual"])
        start_mark = next(
            (
                mark
                for mark in marks
                if mark["actual_fixing"] == start
            ),
            None,
        )
        end_mark = next(
            (
                mark
                for mark in marks
                if mark["actual_fixing"] == end
            ),
            None,
        )
        if start_mark is None or end_mark is None:
            raise RuntimeError(
                f"REPLAY_PROTOCOL_ENDPOINT_MISSING:{segment['label']}"
            )
        strategy_factor = end_mark["equity"] / start_mark["equity"]
        price_factor = end_mark["price"] / start_mark["price"]
        output.append(
            {
                "label": segment["label"],
                "start_actual": start,
                "end_actual": end,
                "strategy_factor": strategy_factor,
                "benchmark_price_factor": price_factor,
                "relative": strategy_factor / price_factor - ONE,
            }
        )
    return output


def economic_gates(
    checkpoint: dict[str, Any],
    summaries: dict[str, dict[str, dict[str, Any]]],
    delayed: dict[str, Any],
    segments: list[dict[str, Any]],
) -> dict[str, bool]:
    gates = checkpoint["gates"]
    mature_base = summaries["MATURE_MARKET"]["base"]
    mature_stress = summaries["MATURE_MARKET"]["stress"]
    post_stress = summaries["POST_PUBLICATION"]["stress"]
    concentration = mature_stress["positive_log_episode_concentration"]
    return {
        "mature_base_terminal_return_strictly_positive": (
            mature_base["terminal_return"] > ZERO
        ),
        "mature_stress_terminal_return_strictly_positive": (
            mature_stress["terminal_return"] > ZERO
        ),
        "mature_base_relative_min_inclusive": (
            mature_base["terminal_relative_to_bh"]
            >= Decimal(gates["mature_base_relative_min_inclusive"])
        ),
        "mature_stress_relative_min_inclusive": (
            mature_stress["terminal_relative_to_bh"]
            >= Decimal(gates["mature_stress_relative_min_inclusive"])
        ),
        "mature_stress_mdd_improvement_min_inclusive": (
            mature_stress["mdd_improvement"]
            >= Decimal(gates["mature_stress_mdd_improvement_min_inclusive"])
        ),
        "mature_stress_exposure_fraction_min_inclusive": (
            mature_stress["exposure_fraction"]
            >= Decimal(gates["mature_stress_exposure_fraction_min_inclusive"])
        ),
        "mature_stress_exposure_fraction_max_inclusive": (
            mature_stress["exposure_fraction"]
            <= Decimal(gates["mature_stress_exposure_fraction_max_inclusive"])
        ),
        "mature_stress_completed_long_episodes_min": (
            mature_stress["completed_episode_count"]
            >= gates["mature_stress_completed_long_episodes_min"]
        ),
        "mature_stress_positive_completed_episode_fraction_min_inclusive": (
            mature_stress["positive_completed_episode_fraction"]
            >= Decimal(
                gates[
                    "mature_stress_positive_completed_episode_fraction_min_inclusive"
                ]
            )
        ),
        "mature_stress_positive_log_episode_concentration_max_inclusive": (
            concentration is not None
            and concentration
            <= Decimal(
                gates[
                    "mature_stress_positive_log_episode_concentration_max_inclusive"
                ]
            )
        ),
        "post_publication_stress_terminal_return_strictly_positive": (
            post_stress["terminal_return"] > ZERO
        ),
        "post_publication_stress_relative_min_inclusive": (
            post_stress["terminal_relative_to_bh"]
            >= Decimal(gates["post_publication_stress_relative_min_inclusive"])
        ),
        "post_publication_extra_delay_stress_relative_strictly_positive": (
            delayed["terminal_relative_to_bh"] > ZERO
        ),
        "stress_positive_protocol_clock_segments_min": (
            sum(segment["relative"] > ZERO for segment in segments)
            >= gates["stress_positive_protocol_clock_segments_min"]
        ),
    }


def economic_gates_replay(
    checkpoint: dict[str, Any],
    summaries: dict[str, dict[str, dict[str, Any]]],
    delayed: dict[str, Any],
    segments: list[dict[str, Any]],
) -> dict[str, bool]:
    thresholds = checkpoint["gates"]
    base = summaries["MATURE_MARKET"]["base"]
    stress = summaries["MATURE_MARKET"]["stress"]
    publication = summaries["POST_PUBLICATION"]["stress"]
    positive_segments = 0
    for segment in segments:
        positive_segments += int(segment["relative"] > ZERO)
    concentration = stress["positive_log_episode_concentration"]
    checks: dict[str, bool] = {}
    checks["mature_base_terminal_return_strictly_positive"] = (
        base["terminal_wealth"] > ONE
    )
    checks["mature_stress_terminal_return_strictly_positive"] = (
        stress["terminal_wealth"] > ONE
    )
    checks["mature_base_relative_min_inclusive"] = (
        base["terminal_relative_to_bh"]
        >= Decimal(thresholds["mature_base_relative_min_inclusive"])
    )
    checks["mature_stress_relative_min_inclusive"] = (
        stress["terminal_relative_to_bh"]
        >= Decimal(thresholds["mature_stress_relative_min_inclusive"])
    )
    checks["mature_stress_mdd_improvement_min_inclusive"] = (
        stress["mdd"] - stress["benchmark_mdd"]
        >= Decimal(
            thresholds["mature_stress_mdd_improvement_min_inclusive"]
        )
    )
    checks["mature_stress_exposure_fraction_min_inclusive"] = (
        stress["exposure_fraction"]
        >= Decimal(
            thresholds["mature_stress_exposure_fraction_min_inclusive"]
        )
    )
    checks["mature_stress_exposure_fraction_max_inclusive"] = (
        stress["exposure_fraction"]
        <= Decimal(
            thresholds["mature_stress_exposure_fraction_max_inclusive"]
        )
    )
    checks["mature_stress_completed_long_episodes_min"] = (
        stress["completed_episode_count"]
        >= int(thresholds["mature_stress_completed_long_episodes_min"])
    )
    checks[
        "mature_stress_positive_completed_episode_fraction_min_inclusive"
    ] = (
        stress["positive_completed_episode_fraction"]
        >= Decimal(
            thresholds[
                "mature_stress_positive_completed_episode_fraction_min_inclusive"
            ]
        )
    )
    checks[
        "mature_stress_positive_log_episode_concentration_max_inclusive"
    ] = (
        concentration is not None
        and concentration
        <= Decimal(
            thresholds[
                "mature_stress_positive_log_episode_concentration_max_inclusive"
            ]
        )
    )
    checks[
        "post_publication_stress_terminal_return_strictly_positive"
    ] = publication["terminal_wealth"] > ONE
    checks["post_publication_stress_relative_min_inclusive"] = (
        publication["terminal_relative_to_bh"]
        >= Decimal(
            thresholds["post_publication_stress_relative_min_inclusive"]
        )
    )
    checks[
        "post_publication_extra_delay_stress_relative_strictly_positive"
    ] = delayed["terminal_relative_to_bh"] > ZERO
    checks["stress_positive_protocol_clock_segments_min"] = (
        positive_segments
        >= int(thresholds["stress_positive_protocol_clock_segments_min"])
    )
    return checks


def calculate_payload(
    rows: list[dict[str, Any]],
    checkpoint: dict[str, Any],
    targets: dict[date, int],
    simulator: Callable[..., dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, dict[str, dict[str, Any]]]]:
    end = date.fromisoformat(checkpoint["source_binding"]["expected_last_date"])
    simulations: dict[str, dict[str, dict[str, Any]]] = {}
    summaries: dict[str, dict[str, dict[str, Any]]] = {}
    for window_name in ("MATURE_MARKET", "POST_PUBLICATION", "EARLIEST_365D"):
        start = window_start(checkpoint, rows, window_name)
        simulations[window_name] = {}
        summaries[window_name] = {}
        for scenario_name in ("base", "stress"):
            cost = Decimal(
                checkpoint["scenarios"][scenario_name]["cost_per_transition"]
            )
            simulation = simulator(
                rows,
                targets,
                signal_start=start,
                end=end,
                offset_days=1,
                cost_rate=cost,
            )
            simulations[window_name][scenario_name] = simulation
            summaries[window_name][scenario_name] = simulation_summary(simulation)
    delayed_config = checkpoint["execution_sensitivity"]
    delayed_simulation = simulator(
        rows,
        targets,
        signal_start=window_start(checkpoint, rows, "POST_PUBLICATION"),
        end=end,
        offset_days=delayed_config["execution_price_label_offset_days"],
        cost_rate=Decimal(
            checkpoint["scenarios"][delayed_config["scenario"]][
                "cost_per_transition"
            ]
        ),
    )
    delayed_summary = simulation_summary(delayed_simulation)
    segments = protocol_segments(
        checkpoint, simulations["MATURE_MARKET"]["stress"]
    )
    gates = economic_gates(checkpoint, summaries, delayed_summary, segments)
    payload = {
        "candidate_id": checkpoint["candidate_id"],
        "windows": summaries,
        "post_publication_extra_delay_stress": delayed_summary,
        "protocol_clock_segments": segments,
        "economic_gates": gates,
    }
    return jsonify(payload), simulations


def calculate_payload_replay(
    rows: list[dict[str, Any]],
    checkpoint: dict[str, Any],
    targets: dict[date, int],
) -> tuple[dict[str, Any], dict[str, dict[str, dict[str, Any]]]]:
    terminal_date = date.fromisoformat(
        checkpoint["source_binding"]["expected_last_date"]
    )
    simulations: dict[str, dict[str, dict[str, Any]]] = {}
    summaries: dict[str, dict[str, dict[str, Any]]] = {}
    window_names = ["MATURE_MARKET", "POST_PUBLICATION", "EARLIEST_365D"]
    scenario_names = ["base", "stress"]
    for window_name in window_names:
        signal_start = window_start(checkpoint, rows, window_name)
        simulations[window_name] = {}
        summaries[window_name] = {}
        for scenario_name in scenario_names:
            transition_cost = Decimal(
                checkpoint["scenarios"][scenario_name]["cost_per_transition"]
            )
            run = simulate_replay(
                rows,
                targets,
                signal_start=signal_start,
                end=terminal_date,
                offset_days=1,
                cost_rate=transition_cost,
            )
            simulations[window_name][scenario_name] = run
            summaries[window_name][scenario_name] = (
                simulation_summary_replay(run)
            )
    sensitivity = checkpoint["execution_sensitivity"]
    sensitivity_cost = Decimal(
        checkpoint["scenarios"][sensitivity["scenario"]][
            "cost_per_transition"
        ]
    )
    delayed_run = simulate_replay(
        rows,
        targets,
        signal_start=window_start(checkpoint, rows, sensitivity["window"]),
        end=terminal_date,
        offset_days=int(sensitivity["execution_price_label_offset_days"]),
        cost_rate=sensitivity_cost,
    )
    delayed_summary = simulation_summary_replay(delayed_run)
    segments = protocol_segments_replay(
        checkpoint, simulations["MATURE_MARKET"]["stress"]
    )
    checks = economic_gates_replay(
        checkpoint, summaries, delayed_summary, segments
    )
    replay_payload = {
        "candidate_id": checkpoint["candidate_id"],
        "windows": summaries,
        "post_publication_extra_delay_stress": delayed_summary,
        "protocol_clock_segments": segments,
        "economic_gates": checks,
    }
    return jsonify(replay_payload), simulations


def write_analysis_artifact(
    path: Path,
    *,
    artifact: str,
    checkpoint: dict[str, Any],
    lock_value: dict[str, Any],
    payload: dict[str, Any],
    implementation: str,
) -> None:
    atomic_write_json(
        path,
        {
            "artifact": artifact,
            "candidate_id": checkpoint["candidate_id"],
            "created_at_utc": utc_now(),
            "checkpoint_digest": checkpoint["canonical_digest"],
            "lock_digest": lock_value["canonical_digest"],
            "implementation": implementation,
            "calculation_digest": digest_object(payload),
            "calculation": payload,
        },
    )


def analyze() -> None:
    checkpoint, seal_value = verify_seal()
    reject_terminal_failure_artifacts()
    try:
        _, _, _, lock_value, raw_path = verify_lock_chain()
        try:
            rows, _ = parse_rows(raw_path.read_bytes(), checkpoint)
        except RuntimeError as error:
            raise as_evidence_identity_error(error) from error
    except EvidenceIdentityError as error:
        write_cannot_determine_failure(
            PREFLIGHT_FAILURE_PATH,
            artifact="structure_preflight_failure",
            checkpoint=checkpoint,
            stage="analyze-source-and-structure-revalidation",
            error=error,
            links={
                "seal_digest": seal_value["canonical_digest"],
                "checkpoint_digest": checkpoint["canonical_digest"],
            },
        )
        print("CANNOT_DETERMINE_ANALYSIS_REVALIDATION")
        return
    targets, _ = build_targets_main(rows)
    payload, _ = calculate_payload(
        rows, checkpoint, targets, simulate_main
    )
    write_analysis_artifact(
        RESULT_PATH,
        artifact="result",
        checkpoint=checkpoint,
        lock_value=lock_value,
        payload=payload,
        implementation="main_exact_tuple_decimal_state_machine",
    )
    print("ANALYSIS_WRITTEN")


def verify_result(
    path: Path,
    label: str,
    checkpoint: dict[str, Any],
    lock_value: dict[str, Any],
) -> dict[str, Any]:
    value = read_json(path)
    verify_artifact(value, label)
    if value["checkpoint_digest"] != checkpoint["canonical_digest"]:
        raise RuntimeError(f"{label.upper()}_CHECKPOINT_CHANGED")
    if value["lock_digest"] != lock_value["canonical_digest"]:
        raise RuntimeError(f"{label.upper()}_LOCK_CHANGED")
    if value["calculation_digest"] != digest_object(value["calculation"]):
        raise RuntimeError(f"{label.upper()}_CALCULATION_DIGEST_MISMATCH")
    return value


def replay() -> None:
    checkpoint, seal_value = verify_seal()
    reject_terminal_failure_artifacts()
    try:
        _, _, _, lock_value, raw_path = verify_lock_chain()
        result = verify_result(RESULT_PATH, "result", checkpoint, lock_value)
        try:
            rows, _ = parse_rows(
                raw_path.read_bytes(), checkpoint, replay=True
            )
        except RuntimeError as error:
            raise as_evidence_identity_error(error) from error
    except EvidenceIdentityError as error:
        write_cannot_determine_failure(
            REPLAY_FAILURE_PATH,
            artifact="replay_failure",
            checkpoint=checkpoint,
            stage="independent-replay",
            error=error,
            links={
                "seal_digest": seal_value["canonical_digest"],
                "checkpoint_digest": checkpoint["canonical_digest"],
            },
        )
        print("CANNOT_DETERMINE_REPLAY_FAILURE")
        return
    targets = build_targets_replay(rows)
    payload, _ = calculate_payload_replay(rows, checkpoint, targets)
    exact = digest_object(payload) == result["calculation_digest"]
    write_analysis_artifact(
        REPLAY_PATH,
        artifact="replay",
        checkpoint=checkpoint,
        lock_value=lock_value,
        payload=payload,
        implementation="replay_dynamic_precision_decimal_state_dictionary",
    )
    print(
        "INDEPENDENT_REPLAY_EXACT"
        if exact
        else "INDEPENDENT_REPLAY_MISMATCH_CANNOT_DETERMINE"
    )


def write_result_note(
    conclusion: str,
    gates: dict[str, bool],
    exact_replay: bool,
) -> None:
    lines = [
        "# BTC MVRV Momentum 365 日 long/cash 结果",
        "",
        f"- 结论：`{conclusion}`",
        "- 来源与结构身份：`PASS`",
        f"- 独立重放：`{'EXACT_MATCH' if exact_replay else 'MISMATCH'}`",
        "",
        "## 冻结门",
        "",
    ]
    lines.extend(
        f"- `{name}`：`{'PASS' if passed else 'FAIL'}`"
        for name, passed in sorted(gates.items())
    )
    lines.extend(
        [
            "",
            "## 边界",
            "",
            "这是 Glassnode 观察向 current-vintage Coin Metrics 数据的跨供应商、"
            "非 PIT 历史压力测试。即使全部通过，也只说明值得另行申请 append-only "
            "paper/Demo 前向验证；不授权 Demo、真实账户、资金或订单操作。",
            "",
        ]
    )
    atomic_write_bytes(RESULT_NOTE_PATH, "\n".join(lines).encode("utf-8"))


def expected_gate_decision(
    checkpoint: dict[str, Any],
    lock_value: dict[str, Any],
    result: dict[str, Any],
    replay_value: dict[str, Any],
) -> dict[str, Any]:
    exact = (
        result["calculation_digest"] == replay_value["calculation_digest"]
        and canonical_json(result["calculation"])
        == canonical_json(replay_value["calculation"])
    )
    gates = dict(result["calculation"]["economic_gates"])
    gates["source_and_replay_identity"] = exact
    if not exact:
        conclusion = "CANNOT_DETERMINE"
    elif all(gates.values()):
        conclusion = "SUPPORTS_WITHIN_SCOPE"
    else:
        conclusion = "DOES_NOT_SUPPORT"
    return {
        "candidate_id": checkpoint["candidate_id"],
        "checkpoint_digest": checkpoint["canonical_digest"],
        "lock_digest": lock_value["canonical_digest"],
        "result_digest": result["canonical_digest"],
        "replay_digest": replay_value["canonical_digest"],
        "exact_replay": exact,
        "gates": gates,
        "conclusion": conclusion,
        "scope": checkpoint["conclusions"]["scope"],
    }


def verify_gate_decision(
    checkpoint: dict[str, Any],
    lock_value: dict[str, Any],
    result: dict[str, Any],
    replay_value: dict[str, Any],
) -> dict[str, Any]:
    gate_value = read_json(GATE_PATH)
    verify_artifact(gate_value, "gate_decision")
    expected_keys = {
        "artifact",
        "candidate_id",
        "qualified_at_utc",
        "checkpoint_digest",
        "lock_digest",
        "result_digest",
        "replay_digest",
        "exact_replay",
        "gates",
        "conclusion",
        "scope",
        "canonical_digest",
    }
    if set(gate_value) != expected_keys:
        raise RuntimeError("GATE_SCHEMA_MISMATCH")
    parse_utc_timestamp(gate_value["qualified_at_utc"], "qualified_at_utc")
    expected = expected_gate_decision(
        checkpoint, lock_value, result, replay_value
    )
    for key, value in expected.items():
        if gate_value.get(key) != value:
            raise RuntimeError(f"GATE_DECISION_MISMATCH:{key}")
    return gate_value


def qualify() -> None:
    checkpoint, seal_value = verify_seal()
    reject_terminal_failure_artifacts()
    try:
        _, _, _, lock_value, _ = verify_lock_chain()
    except EvidenceIdentityError as error:
        write_cannot_determine_failure(
            QUALIFICATION_FAILURE_PATH,
            artifact="qualification_failure",
            checkpoint=checkpoint,
            stage="qualification-source-revalidation",
            error=error,
            links={
                "seal_digest": seal_value["canonical_digest"],
                "checkpoint_digest": checkpoint["canonical_digest"],
            },
        )
        print("CANNOT_DETERMINE_QUALIFICATION_REVALIDATION")
        return
    result = verify_result(RESULT_PATH, "result", checkpoint, lock_value)
    replay_value = verify_result(REPLAY_PATH, "replay", checkpoint, lock_value)
    if GATE_PATH.exists() or RESULT_NOTE_PATH.exists():
        raise RuntimeError("QUALIFICATION_OUTPUT_ALREADY_EXISTS")
    expected = expected_gate_decision(
        checkpoint, lock_value, result, replay_value
    )
    write_result_note(
        expected["conclusion"],
        expected["gates"],
        expected["exact_replay"],
    )
    atomic_write_json(
        GATE_PATH,
        {
            "artifact": "gate_decision",
            "qualified_at_utc": utc_now(),
            **expected,
        },
    )
    print(expected["conclusion"])


def crossing_diagnostics(
    rows: list[dict[str, Any]],
    targets: dict[date, int],
    oscillators: dict[date, Decimal],
    signal_start: date,
    end: date,
) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    previous: int | None = None
    for row in rows:
        row_date = row["date"]
        if row_date < signal_start or row_date > end:
            continue
        target = targets[row_date]
        if previous is None or target != previous:
            absolute = abs(oscillators[row_date])
            output.append(
                {
                    "signal_date": row_date,
                    "target": target,
                    "oscillator": oscillators[row_date],
                    "abs_below_1pct": absolute < Decimal("0.01"),
                    "abs_below_3pct": absolute < Decimal("0.03"),
                }
            )
        previous = target
    return output


def yearly_diagnostics(simulation: dict[str, Any]) -> list[dict[str, Any]]:
    grouped: dict[int, list[dict[str, Any]]] = {}
    for record in simulation["records"]:
        grouped.setdefault(record["actual_fixing"].year, []).append(record)
    output: list[dict[str, Any]] = []
    for year, records in sorted(grouped.items()):
        first = records[0]
        last = records[-1]
        strategy_factor = last["equity"] / first["equity"]
        benchmark_factor = last["price"] / first["price"]
        output.append(
            {
                "year": year,
                "start_actual": first["actual_fixing"],
                "end_actual": last["actual_fixing"],
                "strategy_factor": strategy_factor,
                "benchmark_price_factor": benchmark_factor,
                "relative": strategy_factor / benchmark_factor - ONE,
            }
        )
    return output


def simulation_diagnostics(simulation: dict[str, Any]) -> dict[str, Any]:
    return {
        "orders": simulation["orders"],
        "discarded_signals": simulation["discarded_signals"],
        "completed_episode_factors": simulation["completed_factors"],
        "terminal_open_episode_factor": simulation["open_factor"],
        "terminal_pending": simulation["terminal_pending"],
        "terminal_position": simulation["terminal_position"],
        "yearly": yearly_diagnostics(simulation),
    }


def diagnostics() -> None:
    reject_terminal_failure_artifacts()
    checkpoint, _, _, lock_value, raw_path = verify_lock_chain()
    result = verify_result(RESULT_PATH, "result", checkpoint, lock_value)
    replay_value = verify_result(REPLAY_PATH, "replay", checkpoint, lock_value)
    gate_value = verify_gate_decision(
        checkpoint, lock_value, result, replay_value
    )
    if not gate_value["exact_replay"] or gate_value["conclusion"] == (
        "CANNOT_DETERMINE"
    ):
        raise RuntimeError("DIAGNOSTICS_REQUIRE_EXACT_QUALIFICATION")
    rows, _ = parse_rows(raw_path.read_bytes(), checkpoint)
    targets, oscillators = build_targets_main(rows)
    payload, simulations = calculate_payload(
        rows, checkpoint, targets, simulate_main
    )
    if digest_object(payload) != result["calculation_digest"]:
        raise RuntimeError("DIAGNOSTIC_RECALCULATION_MISMATCH")
    end = date.fromisoformat(checkpoint["source_binding"]["expected_last_date"])
    window_output: dict[str, Any] = {}
    for window_name, scenarios in simulations.items():
        start = window_start(checkpoint, rows, window_name)
        window_output[window_name] = {
            "crossings": crossing_diagnostics(
                rows, targets, oscillators, start, end
            ),
            "scenarios": {
                name: simulation_diagnostics(simulation)
                for name, simulation in scenarios.items()
            },
        }
    delayed_config = checkpoint["execution_sensitivity"]
    delayed = simulate_main(
        rows,
        targets,
        signal_start=window_start(checkpoint, rows, "POST_PUBLICATION"),
        end=end,
        offset_days=delayed_config["execution_price_label_offset_days"],
        cost_rate=Decimal(
            checkpoint["scenarios"][delayed_config["scenario"]][
                "cost_per_transition"
            ]
        ),
    )
    atomic_write_json(
        DIAGNOSTICS_PATH,
        {
            "artifact": "fixed_post_gate_diagnostics",
            "candidate_id": checkpoint["candidate_id"],
            "created_at_utc": utc_now(),
            "gate_digest": gate_value["canonical_digest"],
            "windows": jsonify(window_output),
            "post_publication_extra_delay_stress": jsonify(
                simulation_diagnostics(delayed)
            ),
            "diagnostics_used_for_qualification": False,
        },
    )
    print("FIXED_POST_GATE_DIAGNOSTICS_WRITTEN")


def synthetic_rows(count: int = 372) -> list[dict[str, Any]]:
    start = date(2020, 1, 1)
    rows: list[dict[str, Any]] = []
    for index in range(count):
        mvrv = Decimal("1")
        if index == 365:
            mvrv = Decimal("1.0000000000000000000000000000000000000001")
        elif index >= 366:
            mvrv = Decimal("0.5")
        rows.append(
            {
                "date": start + timedelta(days=index),
                "mvrv": mvrv,
                "price": Decimal("100"),
                "mvrv_text": decimal_string(mvrv),
                "price_text": "100",
            }
        )
    return rows


def self_check() -> None:
    if decimal_string(Decimal("-0.000")) != "0":
        raise RuntimeError("SELF_CHECK_NEGATIVE_ZERO_FAILED")
    duplicate = b'{"data":[],"data":[]}'
    try:
        load_json_bytes(duplicate)
    except RuntimeError as error:
        if "DUPLICATE_JSON_KEY" not in str(error):
            raise
    else:
        raise RuntimeError("SELF_CHECK_DUPLICATE_KEY_ACCEPTED")
    acquisition = parse_utc_timestamp(
        "2026-07-23T13:54:28.000000000Z", "synthetic_acquisition"
    )
    one_nanosecond_late = parse_utc_timestamp(
        "2026-07-23T13:54:28.000000001Z", "synthetic_late"
    )
    if not one_nanosecond_late > acquisition:
        raise RuntimeError("SELF_CHECK_NANOSECOND_ORDER_FAILED")
    rows = synthetic_rows()
    targets_main, _ = build_targets_main(rows)
    targets_replay = build_targets_replay(rows)
    if targets_main != targets_replay:
        raise RuntimeError("SELF_CHECK_TARGET_REPLAY_MISMATCH")
    equality_date = rows[364]["date"]
    positive_date = rows[365]["date"]
    if targets_main[equality_date] != 0 or targets_main[positive_date] != 1:
        raise RuntimeError("SELF_CHECK_EXACT_ZERO_AXIS_FAILED")
    end = rows[366]["date"]
    main = simulate_main(
        rows,
        targets_main,
        signal_start=positive_date,
        end=end,
        offset_days=1,
        cost_rate=Decimal("0.01"),
    )
    replay_value = simulate_replay(
        rows,
        targets_replay,
        signal_start=positive_date,
        end=end,
        offset_days=1,
        cost_rate=Decimal("0.01"),
    )
    if canonical_json(jsonify(main)) != canonical_json(jsonify(replay_value)):
        raise RuntimeError("SELF_CHECK_SIMULATION_REPLAY_MISMATCH")
    if canonical_json(jsonify(simulation_summary(main))) != canonical_json(
        jsonify(simulation_summary_replay(replay_value))
    ):
        raise RuntimeError("SELF_CHECK_SUMMARY_REPLAY_MISMATCH")
    if main["orders"][0]["execute_label"] != positive_date + DAY:
        raise RuntimeError("SELF_CHECK_D_PLUS_ONE_FAILED")
    if maximum_drawdown(
        [record["equity"] for record in main["records"]]
    ) != Decimal("-0.01"):
        raise RuntimeError("SELF_CHECK_ENTRY_COST_MDD_FAILED")
    if main["open_factor"] != Decimal("0.99"):
        raise RuntimeError("SELF_CHECK_OPEN_EPISODE_FAILED")
    if main["terminal_position"] != 1 or main["terminal_pending"] is None:
        raise RuntimeError("SELF_CHECK_PENDING_SELL_OPEN_EPISODE_FAILED")
    delayed_end = rows[367]["date"]
    delayed = simulate_main(
        rows,
        targets_main,
        signal_start=positive_date,
        end=delayed_end,
        offset_days=2,
        cost_rate=Decimal("0.01"),
    )
    if delayed["orders"][0]["execute_label"] != positive_date + 2 * DAY:
        raise RuntimeError("SELF_CHECK_D_PLUS_TWO_FAILED")
    if not delayed["discarded_signals"]:
        raise RuntimeError("SELF_CHECK_DELAYED_SIGNAL_NOT_DISCARDED")
    if positive_log_concentration([], Decimal("0.99")) is not None:
        raise RuntimeError("SELF_CHECK_NONPOSITIVE_CONCENTRATION_FAILED")
    concentration = positive_log_concentration(
        [Decimal("1.1"), Decimal("1.21")], None
    )
    if concentration is None or concentration <= Decimal("0.66"):
        raise RuntimeError("SELF_CHECK_CONCENTRATION_FAILED")
    print("SELF_CHECK_OK")


def parser() -> argparse.ArgumentParser:
    value = argparse.ArgumentParser(
        description="Frozen BTC Coin Metrics MVRV Momentum 365D long/cash study"
    )
    value.add_argument(
        "command",
        choices=(
            "self-check",
            "seal",
            "bind-source",
            "preflight",
            "pre-result-lock",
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
        "bind-source": bind_source,
        "preflight": preflight,
        "pre-result-lock": pre_result_lock,
        "analyze": analyze,
        "replay": replay,
        "qualify": qualify,
        "diagnostics": diagnostics,
    }
    commands[command]()


if __name__ == "__main__":
    main()
