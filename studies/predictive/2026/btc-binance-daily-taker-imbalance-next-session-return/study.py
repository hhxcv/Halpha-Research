from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import io
import json
import math
import platform
import re
import time
import urllib.error
import urllib.request
import warnings
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import os
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np
import pandas as pd
import statsmodels
import statsmodels.api as sm
from statsmodels.tools.sm_exceptions import ConvergenceWarning, IterationLimitWarning


HERE = Path(__file__).resolve().parent
CHECKPOINT_PATH = HERE / "checkpoint.json"
DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-binance-daily-taker-imbalance-next-session-return/2026-07-23-v1"
RAW_ROOT = DATA_ROOT / "binance-spot-monthly"
BINANCE_ROOT = "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT"
QUESTION_ID = "BTC_BINANCE_DAILY_TAKER_FLOW_NEXT_SESSION_RETURN_V1"
FIRST_ARCHIVE_MONTH = pd.Period("2017-08", freq="M")
LAST_ARCHIVE_MONTH = pd.Period("2026-06", freq="M")
MIN_TRAINING_ROWS = 365
DAY_MS = 86_400_000
HOUR_MS = 3_600_000
FIVE_MINUTES_MS = 300_000
BOOTSTRAP_BLOCK = 20
BOOTSTRAP_DRAWS = 5000
BOOTSTRAP_SEED = 20260723
OLS_FEATURES = ("r_d", "dlog_qv_d")
ADD_FEATURES = ("r_d", "dlog_qv_d", "of_d")
SEMANTIC_FILES = ("README.md", "preregistration.md", "sources.md", "study.py")
KLINE_COLUMNS = (
    "open_time",
    "open",
    "high",
    "low",
    "close",
    "volume",
    "close_time",
    "quote_volume",
    "trade_count",
    "taker_buy_base_volume",
    "taker_buy_quote_volume",
    "ignore",
)
INPUT_COLUMNS = (
    "daily_open_date",
    "daily_open_ms",
    "decision_time_ms",
    "target_available_ms",
    "r_d",
    "dlog_qv_d",
    "of_d",
    "target",
)

PHASES: dict[str, dict[str, str]] = {
    "phase_1_2020_2021": {
        "role": "DEVELOPMENT_SIGN_DISCOVERY",
        "decision_start": "2020-01-01",
        "decision_end": "2021-12-31",
        "archive_end_month": "2021-12",
    },
    "phase_2_2022_2023": {
        "role": "EVALUATION_FIXED_SIGN",
        "decision_start": "2022-01-01",
        "decision_end": "2023-12-31",
        "archive_end_month": "2023-12",
    },
    "phase_3_2024_2026h1": {
        "role": "CONFIRMATION_FIXED_SIGN",
        "decision_start": "2024-01-01",
        "decision_end": "2026-06-30",
        "archive_end_month": "2026-06",
    },
}
PHASE_ORDER = tuple(PHASES)


@dataclass(frozen=True)
class Kline:
    open_time_ms: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    close_time_ms: int
    quote_volume: Decimal
    trade_count: int
    taker_buy_base_volume: Decimal
    taker_buy_quote_volume: Decimal


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def digest_payload(value: dict[str, Any]) -> dict[str, Any]:
    return {
        key: item
        for key, item in value.items()
        if key not in {"canonical_digest", "generated_at_utc"}
    }


def canonical_digest(value: object) -> str:
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return sha256_bytes(raw)


def rounded(value: float) -> float:
    return float(round(float(value), 12))


def write_json(path: Path, value: dict[str, Any]) -> None:
    payload = dict(value)
    payload["canonical_digest"] = canonical_digest(digest_payload(payload))
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    partial.replace(path)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_self_digest(value: dict[str, Any], label: str) -> None:
    expected = canonical_digest(digest_payload(value))
    if value.get("canonical_digest") != expected:
        raise RuntimeError(f"{label} canonical digest mismatch")


def research_requirements_path() -> Path:
    path = HERE.parents[3] / "requirements.txt"
    if not path.is_file():
        raise RuntimeError(f"cannot locate standalone research requirements: {path}")
    return path


def environment_identity() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "statsmodels": statsmodels.__version__,
    }


def validate_checkpoint_contract(checkpoint: dict[str, Any], require_sealed: bool) -> None:
    if checkpoint.get("question_id") != QUESTION_ID:
        raise RuntimeError("checkpoint question identity mismatch")
    expected = {
        "data_provider": "Binance official data.binance.vision",
        "first_month": str(FIRST_ARCHIVE_MONTH),
        "last_month": str(LAST_ARCHIVE_MONTH),
        "minimum_training_rows": MIN_TRAINING_ROWS,
        "bootstrap_block": BOOTSTRAP_BLOCK,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "phases": [
            {
                "id": phase,
                "decision_start": PHASES[phase]["decision_start"],
                "decision_end": PHASES[phase]["decision_end"],
                "archive_end_month": PHASES[phase]["archive_end_month"],
            }
            for phase in PHASE_ORDER
        ],
    }
    actual = {
        "data_provider": checkpoint.get("data", {}).get("provider"),
        "first_month": checkpoint.get("data", {}).get("first_archive_month"),
        "last_month": checkpoint.get("data", {}).get("last_archive_month"),
        "minimum_training_rows": checkpoint.get("model", {}).get("minimum_training_rows"),
        "bootstrap_block": checkpoint.get("evaluation", {})
        .get("final_bootstrap", {})
        .get("block_length_scored_days"),
        "bootstrap_draws": checkpoint.get("evaluation", {})
        .get("final_bootstrap", {})
        .get("repetitions"),
        "bootstrap_seed": checkpoint.get("evaluation", {})
        .get("final_bootstrap", {})
        .get("seed"),
        "phases": checkpoint.get("phases"),
    }
    if actual != expected:
        raise RuntimeError("checkpoint frozen contract drift")
    features = checkpoint.get("features", {})
    if features != {
        "return": "natural_log_daily_close_over_previous_daily_close",
        "quote_volume_change": (
            "natural_log_daily_quote_volume_over_previous_daily_quote_volume"
        ),
        "order_flow": (
            "natural_log_taker_buy_quote_volume_minus_natural_log_quote_volume_minus_"
            "taker_buy_quote_volume"
        ),
        "base_columns": ["r_d", "dlog_qv_d"],
        "add_columns": ["r_d", "dlog_qv_d", "of_d"],
        "zero_or_negative_flow_component_policy": "STOP_NO_EPSILON",
    }:
        raise RuntimeError("checkpoint feature contract drift")
    target = checkpoint.get("target", {})
    if target != {
        "decision": "daily_bar_d_complete_then_d_plus_1_00_05_utc",
        "entry": "d_plus_1_01_00_utc_hour_bar_open",
        "exit": "d_plus_1_23_00_utc_hour_bar_close",
        "formula": "natural_log_exit_close_over_entry_open",
        "available": "d_plus_2_00_00_utc",
        "training_maturity": (
            "target_available_at_or_before_monthly_refit_decision"
        ),
    }:
        raise RuntimeError("checkpoint target/timing contract drift")
    model = checkpoint.get("model", {})
    model_expected = {
        "refit": (
            "first_scored_origin_each_utc_month_expanding_mature_history_then_fixed_"
            "within_month"
        ),
        "minimum_training_rows": MIN_TRAINING_ROWS,
        "ols": "statsmodels_OLS_with_intercept",
        "lad": (
            "statsmodels_QuantReg_q_0_5_with_intercept_max_iter_10000_p_tol_1e_8"
        ),
        "ols_primary_loss": "MSE",
        "lad_robust_loss": "MAE",
        "naive_predictions": ["ZERO", "HIST_MEAN", "HIST_MEDIAN"],
        "add_failure": (
            "retain_origin_and_use_corresponding_base_prediction"
        ),
        "base_failure": (
            "retain_origin_and_use_corresponding_historical_location_for_base_and_add"
        ),
        "hyperparameter_search_count": 0,
    }
    if model != model_expected:
        raise RuntimeError("checkpoint model/failure contract drift")
    gate = checkpoint.get("gate", {})
    gate_expected = {
        "development_ols_lad_of_coefficient_median_and_end_all_nonzero_same_sign": True,
        "evaluation_confirmation_ols_lad_of_coefficient_median_and_end_match_development_sign": True,
        "each_phase_all_point_skills_strictly_positive": True,
        "minimum_add_fit_coverage_each_method_phase_refits": 0.9,
        "minimum_successful_refits_each_year_rule": (
            "ceil_0_83_times_available_months"
        ),
        "maximum_consecutive_add_fit_failure_months_each_method": 1,
        "final_each_bootstrap_skill_q05_strictly_positive": True,
        "final_each_delete_year_skill_strictly_positive": True,
        "main_replay_content_and_observation_digests_equal": True,
    }
    if gate != gate_expected:
        raise RuntimeError("checkpoint gate contract drift")
    if checkpoint.get("failure_policy") != (
        "IDENTITY_OR_COVERAGE_FAILURE_CANNOT_DETERMINE_VALID_EVIDENCE_SIGN_OR_SKILL_"
        "FAILURE_DOES_NOT_SUPPORT_ALL_FAILURES_STOP_NO_RESCUE"
    ):
        raise RuntimeError("checkpoint failure policy drift")
    if require_sealed:
        if checkpoint.get("canonical_digest") in {None, "PENDING"}:
            raise RuntimeError("checkpoint is not sealed")
        verify_self_digest(checkpoint, "checkpoint")
        frozen = checkpoint.get("frozen_file_sha256")
        if not isinstance(frozen, dict) or set(frozen) != set(SEMANTIC_FILES):
            raise RuntimeError("checkpoint frozen file set mismatch")
        for name in SEMANTIC_FILES:
            if frozen[name] != sha256_path(HERE / name):
                raise RuntimeError(f"frozen semantic file drift: {name}")
        if checkpoint.get("research_requirements_sha256") != sha256_path(
            research_requirements_path()
        ):
            raise RuntimeError("research requirements drift")
        attempts_bytes = checkpoint.get("pre_checkpoint_attempts_bytes")
        if not isinstance(attempts_bytes, int) or attempts_bytes < 0:
            raise RuntimeError("checkpoint attempts prefix length is invalid")
        current_attempts = (HERE / "attempts.md").read_bytes()
        if len(current_attempts) < attempts_bytes:
            raise RuntimeError("attempts audit log was truncated after seal")
        if sha256_bytes(current_attempts[:attempts_bytes]) != checkpoint.get(
            "pre_checkpoint_attempts_sha256"
        ):
            raise RuntimeError("sealed attempts prefix drift")


def assert_checkpoint() -> dict[str, Any]:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint_contract(checkpoint, require_sealed=True)
    return checkpoint


def phase_path(phase: str, kind: str) -> Path:
    mapping = {
        "manifest": f"source_manifest_{phase}.json",
        "preflight": f"preflight_{phase}.json",
        "input": f"model_input_{phase}.csv",
        "lock": f"pre_result_lock_{phase}.json",
        "main": f"{phase}.json",
        "replay": f"{phase}_replay.json",
        "gate": f"{phase}_gate.json",
    }
    try:
        return HERE / mapping[kind]
    except KeyError as exc:
        raise RuntimeError(f"unknown phase artifact kind: {kind}") from exc


def outcome_paths() -> list[Path]:
    paths: list[Path] = []
    for phase in PHASE_ORDER:
        paths.extend(phase_path(phase, kind) for kind in ("manifest", "preflight", "input", "lock"))
        paths.extend(phase_path(phase, kind) for kind in ("main", "replay", "gate"))
    paths.extend(
        HERE / name
        for name in (
            "pooled_final.json",
            "pooled_final_replay.json",
            "pooled_final_gate.json",
            "result.md",
        )
    )
    return paths


def command_seal_checkpoint(_args: argparse.Namespace) -> None:
    if any(path.exists() for path in outcome_paths()):
        raise RuntimeError("source or outcome artifacts already exist; refusing checkpoint seal")
    partials = list(HERE.rglob("*.partial"))
    if DATA_ROOT.exists():
        partials.extend(DATA_ROOT.rglob("*.partial"))
        if any(DATA_ROOT.iterdir()):
            raise RuntimeError(
                "dedicated external DATA_ROOT is not empty; refusing pre-fetch checkpoint seal"
            )
    if partials:
        raise RuntimeError("partial source/evidence files exist; refusing checkpoint seal")
    checkpoint = read_json(CHECKPOINT_PATH)
    if checkpoint.get("canonical_digest") != "PENDING":
        raise RuntimeError("checkpoint is already sealed")
    validate_checkpoint_contract(checkpoint, require_sealed=False)
    checkpoint["frozen_file_sha256"] = {
        name: sha256_path(HERE / name) for name in SEMANTIC_FILES
    }
    checkpoint["research_requirements_sha256"] = sha256_path(research_requirements_path())
    attempts_raw = (HERE / "attempts.md").read_bytes()
    checkpoint["pre_checkpoint_attempts_bytes"] = len(attempts_raw)
    checkpoint["pre_checkpoint_attempts_sha256"] = sha256_bytes(attempts_raw)
    checkpoint["sealed_at_utc"] = utc_now()
    write_json(CHECKPOINT_PATH, checkpoint)
    sealed = assert_checkpoint()
    print(json.dumps({"status": "SEALED", "canonical_digest": sealed["canonical_digest"]}))


def require_phase(phase: str) -> dict[str, str]:
    if phase not in PHASES:
        raise RuntimeError(f"unknown phase: {phase}")
    return PHASES[phase]


def verify_gate_artifact(phase: str) -> dict[str, Any]:
    gate_path = phase_path(phase, "gate")
    if not gate_path.exists():
        raise RuntimeError(f"{phase} gate does not exist")
    gate = read_json(gate_path)
    verify_self_digest(gate, f"{phase} gate")
    if gate.get("phase") != phase:
        raise RuntimeError(f"{phase} gate identity mismatch")
    if gate.get("checkpoint_sha256") != sha256_path(CHECKPOINT_PATH):
        raise RuntimeError(f"{phase} gate checkpoint binding mismatch")
    for kind in ("main", "replay"):
        if gate.get(f"{kind}_sha256") != sha256_path(phase_path(phase, kind)):
            raise RuntimeError(f"{phase} gate {kind} binding mismatch")
    return gate


def ensure_phase_unlocked(phase: str) -> int | None:
    require_phase(phase)
    index = PHASE_ORDER.index(phase)
    if index == 0:
        return None
    prior = PHASE_ORDER[index - 1]
    gate = verify_gate_artifact(prior)
    if gate.get("status") != "PASS":
        raise RuntimeError(f"{phase} remains sealed: {prior} did not pass")
    locked_sign = gate.get("locked_sign")
    if locked_sign not in {-1, 1}:
        raise RuntimeError(f"{prior} gate lacks valid locked_sign")
    return int(locked_sign)


def http_get(url: str, attempts: int = 5) -> tuple[bytes, int, dict[str, str]]:
    request = urllib.request.Request(url, headers={"User-Agent": "Halpha-research/1.0"})
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                headers = {
                    key.lower(): value
                    for key, value in response.headers.items()
                    if key.lower() in {"content-type", "etag", "last-modified", "date"}
                }
                return response.read(), int(response.status), headers
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500 and exc.code != 429:
                raise
            last_error = exc
        except (
            urllib.error.URLError,
            TimeoutError,
            http.client.IncompleteRead,
            ConnectionError,
        ) as exc:
            last_error = exc
        if attempt + 1 < attempts:
            time.sleep(float(2**attempt))
    raise RuntimeError(f"download failed after {attempts} attempts: {url}: {last_error}")


def write_bytes_atomic(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_bytes(raw)
    partial.replace(path)


def month_range(end_month: str) -> Iterable[pd.Period]:
    end = pd.Period(end_month, freq="M")
    current = FIRST_ARCHIVE_MONTH
    while current <= end:
        yield current
        current += 1


def archive_spec(interval: str, month: pd.Period) -> dict[str, Any]:
    filename = f"BTCUSDT-{interval}-{month}.zip"
    url = f"{BINANCE_ROOT}/{interval}/{filename}"
    relative = Path(interval) / filename
    return {
        "interval": interval,
        "month": str(month),
        "filename": filename,
        "url": url,
        "checksum_url": url + ".CHECKSUM",
        "cache_relative_path": relative.as_posix(),
        "cache_path": RAW_ROOT / relative,
    }


def parse_checksum(raw: bytes, filename: str) -> str:
    text = raw.decode("utf-8").strip()
    match = re.fullmatch(r"([0-9a-fA-F]{64})(?:\s+\*?(.+))?", text)
    if match is None:
        raise RuntimeError(f"invalid official CHECKSUM format for {filename}")
    listed = match.group(2)
    if listed is not None and Path(listed.strip()).name != filename:
        raise RuntimeError(f"official CHECKSUM filename mismatch for {filename}")
    return match.group(1).lower()


def command_fetch(args: argparse.Namespace) -> None:
    checkpoint = assert_checkpoint()
    phase = args.phase
    config = require_phase(phase)
    inherited_sign = ensure_phase_unlocked(phase)
    manifest_path = phase_path(phase, "manifest")
    if manifest_path.exists():
        raise RuntimeError("phase source manifest already exists; refusing overwrite")
    if any(phase_path(phase, kind).exists() for kind in ("preflight", "input", "lock", "main", "replay", "gate")):
        raise RuntimeError("phase evidence already exists; refusing fetch")

    records: list[dict[str, Any]] = []
    for month in month_range(config["archive_end_month"]):
        for interval in ("1d", "1h"):
            spec = archive_spec(interval, month)
            checksum_raw, checksum_status, checksum_headers = http_get(spec["checksum_url"])
            expected_sha = parse_checksum(checksum_raw, spec["filename"])
            cache_path: Path = spec["cache_path"]
            if cache_path.exists():
                archive_raw = cache_path.read_bytes()
                cache_status = "VERIFIED_REUSE"
                archive_status = None
                archive_headers: dict[str, str] = {}
            else:
                archive_raw, archive_status, archive_headers = http_get(spec["url"])
                cache_status = "DOWNLOADED"
            actual_sha = sha256_bytes(archive_raw)
            if actual_sha != expected_sha:
                raise RuntimeError(f"official checksum mismatch: {spec['filename']}")
            if not cache_path.exists():
                write_bytes_atomic(cache_path, archive_raw)
            if sha256_path(cache_path) != actual_sha:
                raise RuntimeError(
                    f"cache changed before verified archive could be bound: {spec['filename']}"
                )
            checksum_path = cache_path.with_suffix(cache_path.suffix + ".CHECKSUM")
            write_bytes_atomic(checksum_path, checksum_raw)
            records.append(
                {
                    "interval": interval,
                    "month": str(month),
                    "url": spec["url"],
                    "checksum_url": spec["checksum_url"],
                    "cache_relative_path": spec["cache_relative_path"],
                    "official_sha256": expected_sha,
                    "actual_sha256": actual_sha,
                    "bytes": len(archive_raw),
                    "cache_status": cache_status,
                    "archive_http_status": archive_status,
                    "archive_http_headers": archive_headers,
                    "checksum_http_status": checksum_status,
                    "checksum_http_headers": checksum_headers,
                    "checksum_response_sha256": sha256_bytes(checksum_raw),
                }
            )

    manifest = {
        "artifact": "SOURCE_MANIFEST",
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": config["role"],
        "inherited_locked_sign": inherited_sign,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "source": "Binance official Spot monthly kline archives and adjacent CHECKSUM",
        "archive_start_month": str(FIRST_ARCHIVE_MONTH),
        "archive_end_month": config["archive_end_month"],
        "record_count": len(records),
        "records_digest": canonical_digest(records),
        "records": records,
        "generated_at_utc": utc_now(),
    }
    write_json(manifest_path, manifest)
    print(
        json.dumps(
            {
                "status": "FETCHED_AND_CHECKSUM_VERIFIED",
                "phase": phase,
                "record_count": len(records),
                "manifest": manifest_path.name,
            }
        )
    )


def normalize_timestamp(raw: int, month: str, field: str) -> int:
    period = pd.Period(month, freq="M")
    if period < pd.Period("2025-01", freq="M"):
        if raw < 10**12 or raw >= 10**14:
            raise RuntimeError(f"{month} {field} is not an expected millisecond timestamp")
        return raw
    if raw < 10**15 or raw >= 10**17:
        raise RuntimeError(f"{month} {field} is not an expected microsecond timestamp")
    remainder = raw % 1000
    if field == "open_time" and remainder != 0:
        raise RuntimeError(f"{month} open_time microseconds are not millisecond-aligned")
    if field == "close_time" and remainder != 999:
        raise RuntimeError(f"{month} close_time microseconds do not end in 999")
    return raw // 1000


def parse_decimal(text: str, label: str) -> Decimal:
    try:
        value = Decimal(text)
    except InvalidOperation as exc:
        raise RuntimeError(f"invalid numeric {label}: {text!r}") from exc
    if not value.is_finite():
        raise RuntimeError(f"non-finite numeric {label}")
    return value


def parse_integer(text: str, label: str) -> int:
    if re.fullmatch(r"-?\d+", text.strip()) is None:
        raise RuntimeError(f"invalid integer {label}: {text!r}")
    return int(text)


def normalize_header(values: Sequence[str]) -> tuple[str, ...]:
    normalized: list[str] = []
    for value in values:
        item = value.strip().lower().replace(" ", "_")
        item = item.replace("number_of_trades", "trade_count")
        item = item.replace("quote_asset_volume", "quote_volume")
        item = item.replace("taker_buy_base_asset_volume", "taker_buy_base_volume")
        item = item.replace("taker_buy_quote_asset_volume", "taker_buy_quote_volume")
        normalized.append(item)
    return tuple(normalized)


def parse_archive(record: dict[str, Any]) -> list[Kline]:
    cache_path = RAW_ROOT / record["cache_relative_path"]
    if not cache_path.exists():
        raise RuntimeError(f"missing cached archive: {cache_path}")
    if sha256_path(cache_path) != record["actual_sha256"]:
        raise RuntimeError(f"cached archive SHA-256 drift: {cache_path.name}")
    raw = cache_path.read_bytes()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = [item for item in archive.infolist() if not item.is_dir()]
        if len(members) != 1:
            raise RuntimeError(f"archive must contain one CSV: {cache_path.name}")
        member = members[0]
        if Path(member.filename).name != member.filename or ".." in Path(member.filename).parts:
            raise RuntimeError(f"unsafe archive member path: {member.filename}")
        if not member.filename.lower().endswith(".csv"):
            raise RuntimeError(f"archive member is not CSV: {member.filename}")
        with archive.open(member) as handle:
            text = io.TextIOWrapper(handle, encoding="utf-8-sig", newline="")
            rows = csv.reader(text)
            parsed: list[Kline] = []
            for row_index, row in enumerate(rows):
                if row_index == 0 and normalize_header(row) == KLINE_COLUMNS:
                    continue
                if len(row) != len(KLINE_COLUMNS):
                    raise RuntimeError(
                        f"{cache_path.name} row {row_index + 1} has {len(row)} fields"
                    )
                month = record["month"]
                open_raw = parse_integer(row[0], "open_time")
                close_raw = parse_integer(row[6], "close_time")
                open_ms = normalize_timestamp(open_raw, month, "open_time")
                close_ms = normalize_timestamp(close_raw, month, "close_time")
                values = [
                    parse_decimal(row[index], KLINE_COLUMNS[index])
                    for index in (1, 2, 3, 4, 5, 7, 9, 10)
                ]
                # The final Binance kline column is documented as unused, but it is
                # still part of the frozen numeric schema and must be well formed.
                parse_decimal(row[11], KLINE_COLUMNS[11])
                open_price, high, low, close, volume, quote_volume, taker_base, taker_quote = values
                trade_count = parse_integer(row[8], "trade_count")
                if min(open_price, high, low, close) <= 0:
                    raise RuntimeError(f"nonpositive OHLC in {cache_path.name}")
                if high < max(open_price, close, low) or low > min(open_price, close, high):
                    raise RuntimeError(f"invalid OHLC ordering in {cache_path.name}")
                if min(volume, quote_volume, taker_base, taker_quote) < 0 or trade_count < 0:
                    raise RuntimeError(f"negative volume/count in {cache_path.name}")
                if taker_base > volume:
                    raise RuntimeError(f"taker base exceeds total volume in {cache_path.name}")
                if taker_quote > quote_volume:
                    raise RuntimeError(f"taker quote exceeds total quote volume in {cache_path.name}")
                parsed.append(
                    Kline(
                        open_time_ms=open_ms,
                        open=open_price,
                        high=high,
                        low=low,
                        close=close,
                        volume=volume,
                        close_time_ms=close_ms,
                        quote_volume=quote_volume,
                        trade_count=trade_count,
                        taker_buy_base_volume=taker_base,
                        taker_buy_quote_volume=taker_quote,
                    )
                )
    if not parsed:
        raise RuntimeError(f"empty archive: {cache_path.name}")
    expected_month = pd.Period(record["month"], freq="M")
    for row in parsed:
        row_month = pd.Timestamp(row.open_time_ms, unit="ms", tz="UTC").to_period("M")
        if row_month != expected_month:
            raise RuntimeError(f"archive contains row outside its month: {cache_path.name}")
    return parsed


def read_verified_manifest(phase: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    manifest_path = phase_path(phase, "manifest")
    manifest = read_json(manifest_path)
    verify_self_digest(manifest, f"{phase} source manifest")
    checkpoint = assert_checkpoint()
    config = require_phase(phase)
    inherited_sign = ensure_phase_unlocked(phase)
    expected = {
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": config["role"],
        "inherited_locked_sign": inherited_sign,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "archive_start_month": str(FIRST_ARCHIVE_MONTH),
        "archive_end_month": config["archive_end_month"],
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise RuntimeError(f"source manifest binding mismatch: {key}")
    records = manifest.get("records")
    if not isinstance(records, list) or manifest.get("records_digest") != canonical_digest(records):
        raise RuntimeError("source manifest records digest mismatch")
    expected_specs = [
        (interval, str(month))
        for month in month_range(config["archive_end_month"])
        for interval in ("1d", "1h")
    ]
    actual_specs = [(item.get("interval"), item.get("month")) for item in records]
    if actual_specs != expected_specs:
        raise RuntimeError("source manifest interval/month coverage mismatch")
    for record in records:
        spec = archive_spec(record["interval"], pd.Period(record["month"], freq="M"))
        for key in ("url", "checksum_url", "cache_relative_path"):
            if record.get(key) != spec[key]:
                raise RuntimeError(f"source manifest archive identity mismatch: {key}")
        cache_path: Path = spec["cache_path"]
        if not cache_path.exists() or sha256_path(cache_path) != record.get("actual_sha256"):
            raise RuntimeError(f"source cache identity mismatch: {cache_path}")
        if record.get("official_sha256") != record.get("actual_sha256"):
            raise RuntimeError(f"source checksum identity mismatch: {cache_path}")
    return manifest, records


def validate_global_bars(
    bars: list[Kline],
    interval: str,
    archive_end_month: str,
) -> dict[str, Any]:
    ordered = sorted(bars, key=lambda item: item.open_time_ms)
    if bars != ordered:
        raise RuntimeError(f"{interval} bars are not globally ordered")
    opens = [item.open_time_ms for item in bars]
    if len(opens) != len(set(opens)):
        raise RuntimeError(f"duplicate {interval} open time")
    end_period = pd.Period(archive_end_month, freq="M")
    month_end = end_period.end_time.normalize().tz_localize("UTC")
    if interval == "1h":
        if any((right - left) != HOUR_MS for left, right in zip(opens, opens[1:])):
            raise RuntimeError("1h bars are not fully continuous")
        if any(value % HOUR_MS != 0 for value in opens):
            raise RuntimeError("1h open time is not an exact UTC hour")
        for item in bars:
            if item.close_time_ms != item.open_time_ms + HOUR_MS - 1:
                raise RuntimeError("1h close_time semantics mismatch")
        expected_last = int((month_end + pd.Timedelta(hours=23)).timestamp() * 1000)
    else:
        for index, item in enumerate(bars):
            if index == 0:
                next_midnight = (
                    pd.Timestamp(item.open_time_ms, unit="ms", tz="UTC").normalize()
                    + pd.Timedelta(days=1)
                )
                expected_close = int(next_midnight.timestamp() * 1000) - 1
                if item.close_time_ms != expected_close:
                    raise RuntimeError("listing-day 1d close_time semantics mismatch")
            else:
                expected_open = bars[index - 1].close_time_ms + 1
                if item.open_time_ms != expected_open:
                    raise RuntimeError("1d bars are not fully continuous")
                if item.open_time_ms % DAY_MS != 0:
                    raise RuntimeError("regular 1d open time is not UTC midnight")
                if item.close_time_ms != item.open_time_ms + DAY_MS - 1:
                    raise RuntimeError("1d close_time semantics mismatch")
        expected_last = int(month_end.timestamp() * 1000)
    if opens[-1] != expected_last:
        raise RuntimeError(f"{interval} archive does not end at the frozen stage boundary")
    return {
        "rows": len(bars),
        "first_open_utc": pd.Timestamp(opens[0], unit="ms", tz="UTC").isoformat(),
        "last_open_utc": pd.Timestamp(opens[-1], unit="ms", tz="UTC").isoformat(),
    }


def reconcile_daily_hourly(daily: list[Kline], hourly: list[Kline]) -> dict[str, Any]:
    hourly_by_open = {item.open_time_ms: item for item in hourly}
    checked = 0
    first_covered_hours = 0
    aggregate_tolerance = Decimal("0.0000002")
    for day_index, day in enumerate(daily):
        covered: list[Kline] = []
        cursor = hourly[0].open_time_ms if day_index == 0 else day.open_time_ms
        while cursor <= day.close_time_ms:
            hour = hourly_by_open.get(cursor)
            if hour is None:
                raise RuntimeError("daily/hourly reconciliation is missing an hourly bar")
            covered.append(hour)
            cursor += HOUR_MS
        if not covered or covered[-1].close_time_ms != day.close_time_ms:
            raise RuntimeError("daily/hourly close boundary mismatch")
        if day_index == 0:
            if not (1 <= len(covered) <= 24):
                raise RuntimeError("listing-day hourly count is invalid")
            first_covered_hours = len(covered)
        elif len(covered) != 24:
            raise RuntimeError("a regular daily bar does not contain exactly 24 hourly bars")
        exact_checks = (
            day.open == covered[0].open,
            day.high == max(item.high for item in covered),
            day.low == min(item.low for item in covered),
            day.close == covered[-1].close,
            day.trade_count == sum(item.trade_count for item in covered),
        )
        aggregate_checks = (
            abs(day.volume - sum((item.volume for item in covered), Decimal(0)))
            <= aggregate_tolerance,
            abs(
                day.quote_volume
                - sum((item.quote_volume for item in covered), Decimal(0))
            )
            <= aggregate_tolerance,
            abs(
                day.taker_buy_base_volume
                - sum((item.taker_buy_base_volume for item in covered), Decimal(0))
            )
            <= aggregate_tolerance,
            abs(
                day.taker_buy_quote_volume
                - sum((item.taker_buy_quote_volume for item in covered), Decimal(0))
            )
            <= aggregate_tolerance,
        )
        if not all(exact_checks) or not all(aggregate_checks):
            date = pd.Timestamp(day.open_time_ms, unit="ms", tz="UTC").date()
            raise RuntimeError(f"daily/hourly OHLCV reconciliation mismatch on {date}")
        checked += 1
    return {
        "daily_rows_reconciled": checked,
        "exact_fields": ["open", "high", "low", "close", "trade_count", "close_time"],
        "decimal_sum_fields": [
            "volume",
            "quote_volume",
            "taker_buy_base_volume",
            "taker_buy_quote_volume",
        ],
        "decimal_sum_absolute_tolerance": "0.0000002",
        "listing_day_actual_hour_count": first_covered_hours,
        "listing_day_pre_first_hour_blank_count": 24 - first_covered_hours,
        "listing_day_partial_actual_coverage_exception_count": int(
            first_covered_hours < 24
        ),
    }


def build_model_input(daily: list[Kline], hourly: list[Kline]) -> pd.DataFrame:
    hourly_by_open = {item.open_time_ms: item for item in hourly}
    records: list[dict[str, Any]] = []
    for index in range(1, len(daily)):
        current = daily[index]
        previous = daily[index - 1]
        buy_quote = current.taker_buy_quote_volume
        sell_quote = current.quote_volume - buy_quote
        if (
            current.quote_volume <= 0
            or previous.quote_volume <= 0
            or buy_quote <= 0
            or sell_quote <= 0
        ):
            raise RuntimeError("daily flow component is nonpositive; STOP_NO_EPSILON")
        daily_boundary_ms = current.close_time_ms + 1
        decision_ms = daily_boundary_ms + FIVE_MINUTES_MS
        entry_open_ms = daily_boundary_ms + HOUR_MS
        exit_open_ms = daily_boundary_ms + 23 * HOUR_MS
        entry = hourly_by_open.get(entry_open_ms)
        exit_bar = hourly_by_open.get(exit_open_ms)
        if entry is None or exit_bar is None:
            continue
        target_available_ms = exit_bar.close_time_ms + 1
        if target_available_ms != daily_boundary_ms + DAY_MS:
            raise RuntimeError("target exit availability boundary mismatch")
        records.append(
            {
                "daily_open_date": pd.Timestamp(
                    current.open_time_ms, unit="ms", tz="UTC"
                ).strftime("%Y-%m-%d"),
                "daily_open_ms": current.open_time_ms,
                "decision_time_ms": decision_ms,
                "target_available_ms": target_available_ms,
                "r_d": math.log(float(current.close / previous.close)),
                "dlog_qv_d": math.log(
                    float(current.quote_volume / previous.quote_volume)
                ),
                "of_d": math.log(float(buy_quote)) - math.log(float(sell_quote)),
                "target": math.log(float(exit_bar.close / entry.open)),
            }
        )
    frame = pd.DataFrame.from_records(records, columns=INPUT_COLUMNS)
    if frame.empty:
        raise RuntimeError("no model input rows were constructed")
    numeric = frame.loc[:, INPUT_COLUMNS[1:]].to_numpy(dtype=float)
    if not np.isfinite(numeric).all():
        raise RuntimeError("model input contains non-finite values")
    if frame["decision_time_ms"].duplicated().any() or not frame["decision_time_ms"].is_monotonic_increasing:
        raise RuntimeError("model input decisions are not unique and ordered")
    return frame


def write_csv_atomic(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    frame.to_csv(partial, index=False, lineterminator="\n", float_format="%.17g")
    partial.replace(path)


def command_prepare_phase(args: argparse.Namespace) -> None:
    checkpoint = assert_checkpoint()
    phase = args.phase
    config = require_phase(phase)
    inherited_sign = ensure_phase_unlocked(phase)
    artifacts = {kind: phase_path(phase, kind) for kind in ("preflight", "input", "lock", "main", "replay", "gate")}
    if any(path.exists() for path in artifacts.values()):
        raise RuntimeError("phase prepared/outcome evidence already exists; refusing overwrite")
    manifest, records = read_verified_manifest(phase)

    grouped: dict[str, list[Kline]] = {"1d": [], "1h": []}
    for record in records:
        grouped[record["interval"]].extend(parse_archive(record))
    daily = grouped["1d"]
    hourly = grouped["1h"]
    daily_quality = validate_global_bars(daily, "1d", config["archive_end_month"])
    hourly_quality = validate_global_bars(hourly, "1h", config["archive_end_month"])
    if not (
        daily[0].open_time_ms
        <= hourly[0].open_time_ms
        <= daily[0].close_time_ms
    ):
        raise RuntimeError(
            "first actual 1h bar is outside the first official daily bucket"
        )
    reconciliation = reconcile_daily_hourly(daily, hourly)
    frame = build_model_input(daily, hourly)

    phase_end = pd.Timestamp(config["decision_end"], tz="UTC") + pd.Timedelta(
        hours=23, minutes=59, seconds=59, milliseconds=999
    )
    phase_end_ms = int(phase_end.timestamp() * 1000)
    rows_before_stage_truncation = len(frame)
    future_decision_count = int((frame["decision_time_ms"] > phase_end_ms).sum())
    if future_decision_count != 0:
        raise RuntimeError(
            "source-bounded input construction exposed decisions beyond the unlocked stage"
        )
    frame = frame.loc[frame["decision_time_ms"] <= phase_end_ms].copy()
    if frame.empty:
        raise RuntimeError("stage-truncated input is empty")
    last_scored_date = pd.Timestamp(config["decision_end"], tz="UTC")
    last_scored_ms = int(
        (last_scored_date + pd.Timedelta(minutes=5)).timestamp() * 1000
    )
    if int(frame["decision_time_ms"].max()) != last_scored_ms:
        raise RuntimeError("materialized input does not reach the frozen phase end")
    write_csv_atomic(artifacts["input"], frame)

    preflight = {
        "artifact": "PREFLIGHT",
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": config["role"],
        "inherited_locked_sign": inherited_sign,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "manifest_sha256": sha256_path(phase_path(phase, "manifest")),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "input_sha256": sha256_path(artifacts["input"]),
        "input_rows": len(frame),
        "rows_before_stage_truncation": rows_before_stage_truncation,
        "future_decision_rows_detected_before_truncation": future_decision_count,
        "input_first_decision_utc": pd.Timestamp(
            int(frame["decision_time_ms"].min()), unit="ms", tz="UTC"
        ).isoformat(),
        "input_last_decision_utc": pd.Timestamp(
            int(frame["decision_time_ms"].max()), unit="ms", tz="UTC"
        ).isoformat(),
        "daily_quality": daily_quality,
        "hourly_quality": hourly_quality,
        "daily_hourly_reconciliation": reconciliation,
        "timestamp_rule": "archive_month_expected_ms_through_2024_12_us_from_2025_01",
        "missing_policy": "STOP_NO_FILL_NO_REST_PATCH",
        "outcome_metrics_calculated": False,
        "generated_at_utc": utc_now(),
    }
    write_json(artifacts["preflight"], preflight)
    lock = {
        "artifact": "PRE_RESULT_LOCK",
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": config["role"],
        "inherited_locked_sign": inherited_sign,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "manifest_sha256": sha256_path(phase_path(phase, "manifest")),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "preflight_sha256": sha256_path(artifacts["preflight"]),
        "preflight_canonical_digest": read_json(artifacts["preflight"])["canonical_digest"],
        "input_sha256": sha256_path(artifacts["input"]),
        "input_rows": len(frame),
        "code_sha256": sha256_path(HERE / "study.py"),
        "research_requirements_sha256": sha256_path(research_requirements_path()),
        "allowed_post_lock_fixes": (
            "mechanical defects only; any change must preserve feature, target, timing, "
            "monthly expanding fit, sign-lock, stages, losses, gates and no-rescue policy"
        ),
        "generated_at_utc": utc_now(),
    }
    write_json(artifacts["lock"], lock)
    print(
        json.dumps(
            {
                "status": "PREPARED_AND_LOCKED_NO_METRICS",
                "phase": phase,
                "input_rows": len(frame),
                "input_sha256": lock["input_sha256"],
            }
        )
    )


def read_phase_lock(phase: str) -> tuple[dict[str, Any], pd.DataFrame]:
    checkpoint = assert_checkpoint()
    config = require_phase(phase)
    inherited_sign = ensure_phase_unlocked(phase)
    paths = {kind: phase_path(phase, kind) for kind in ("manifest", "preflight", "input", "lock")}
    lock = read_json(paths["lock"])
    verify_self_digest(lock, f"{phase} pre-result lock")
    preflight = read_json(paths["preflight"])
    verify_self_digest(preflight, f"{phase} preflight")
    manifest = read_json(paths["manifest"])
    verify_self_digest(manifest, f"{phase} manifest")
    expected = {
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": config["role"],
        "inherited_locked_sign": inherited_sign,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "manifest_sha256": sha256_path(paths["manifest"]),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "preflight_sha256": sha256_path(paths["preflight"]),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "input_sha256": sha256_path(paths["input"]),
        "code_sha256": sha256_path(HERE / "study.py"),
        "research_requirements_sha256": sha256_path(research_requirements_path()),
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock binding mismatch: {key}")
    frame = pd.read_csv(paths["input"])
    if tuple(frame.columns) != INPUT_COLUMNS:
        raise RuntimeError("phase input schema mismatch")
    if len(frame) != lock.get("input_rows"):
        raise RuntimeError("phase input row-count mismatch")
    numeric = frame.loc[:, INPUT_COLUMNS[1:]].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise RuntimeError("phase input contains non-finite values")
    frame.loc[:, INPUT_COLUMNS[1:]] = numeric
    if frame["decision_time_ms"].duplicated().any() or not frame["decision_time_ms"].is_monotonic_increasing:
        raise RuntimeError("phase input decision order mismatch")
    end_ms = int(
        (
            pd.Timestamp(config["decision_end"], tz="UTC")
            + pd.Timedelta(minutes=5)
        ).timestamp()
        * 1000
    )
    if int(frame["decision_time_ms"].max()) != end_ms:
        raise RuntimeError("phase input physical cutoff mismatch")
    return lock, frame


@dataclass(frozen=True)
class FitOutcome:
    success: bool
    params: tuple[float, ...] | None
    reason: str | None


def design_matrix(frame: pd.DataFrame, features: Sequence[str]) -> np.ndarray:
    raw = frame.loc[:, features].to_numpy(dtype=float)
    return np.column_stack([np.ones(len(raw), dtype=float), raw])


def fit_ols(frame: pd.DataFrame, features: Sequence[str]) -> FitOutcome:
    matrix = design_matrix(frame, features)
    target = frame["target"].to_numpy(dtype=float)
    if len(frame) < matrix.shape[1] or np.linalg.matrix_rank(matrix) != matrix.shape[1]:
        return FitOutcome(False, None, "RANK_DEFICIENT")
    try:
        result = sm.OLS(target, matrix, hasconst=True).fit()
    except Exception as exc:  # statsmodels failure is evidence, not an origin deletion
        return FitOutcome(False, None, f"STATSMODELS_ERROR:{type(exc).__name__}")
    params = np.asarray(result.params, dtype=float)
    if params.shape != (matrix.shape[1],) or not np.isfinite(params).all():
        return FitOutcome(False, None, "NONFINITE_OR_WRONG_SHAPE")
    return FitOutcome(True, tuple(float(value) for value in params), None)


def fit_lad(frame: pd.DataFrame, features: Sequence[str]) -> FitOutcome:
    matrix = design_matrix(frame, features)
    target = frame["target"].to_numpy(dtype=float)
    if len(frame) < matrix.shape[1] or np.linalg.matrix_rank(matrix) != matrix.shape[1]:
        return FitOutcome(False, None, "RANK_DEFICIENT")
    caught: list[warnings.WarningMessage]
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = sm.QuantReg(target, matrix).fit(
                q=0.5,
                max_iter=10000,
                p_tol=1e-8,
            )
    except Exception as exc:  # statsmodels failure is evidence, not an origin deletion
        return FitOutcome(False, None, f"STATSMODELS_ERROR:{type(exc).__name__}")
    if any(issubclass(item.category, IterationLimitWarning) for item in caught):
        return FitOutcome(False, None, "ITERATION_LIMIT_WARNING")
    if any(issubclass(item.category, ConvergenceWarning) for item in caught):
        return FitOutcome(False, None, "CONVERGENCE_WARNING")
    iterations = getattr(result, "iterations", None)
    if isinstance(iterations, int) and iterations >= 10000:
        return FitOutcome(False, None, "ITERATION_LIMIT")
    params = np.asarray(result.params, dtype=float)
    if params.shape != (matrix.shape[1],) or not np.isfinite(params).all():
        return FitOutcome(False, None, "NONFINITE_OR_WRONG_SHAPE")
    return FitOutcome(True, tuple(float(value) for value in params), None)


def predict_origin(
    outcome: FitOutcome,
    row: pd.Series,
    features: Sequence[str],
) -> tuple[float | None, str | None]:
    if not outcome.success or outcome.params is None:
        return None, "FIT_FAILED:" + str(outcome.reason)
    values = np.asarray([1.0, *(float(row[name]) for name in features)], dtype=float)
    with np.errstate(over="ignore", invalid="ignore"):
        result = float(np.dot(np.asarray(outcome.params), values))
    if not math.isfinite(result):
        return None, "NONFINITE_ORIGIN_PREDICTION"
    return result, None


def loss_skill(
    target: np.ndarray,
    candidate: np.ndarray,
    benchmark: np.ndarray,
    power: int,
) -> float | None:
    if power == 2:
        candidate_loss = float(np.mean(np.square(target - candidate)))
        benchmark_loss = float(np.mean(np.square(target - benchmark)))
    elif power == 1:
        candidate_loss = float(np.mean(np.abs(target - candidate)))
        benchmark_loss = float(np.mean(np.abs(target - benchmark)))
    else:
        raise RuntimeError("unsupported loss power")
    if (
        not math.isfinite(candidate_loss)
        or not math.isfinite(benchmark_loss)
        or benchmark_loss <= 0
    ):
        return None
    return float(1.0 - candidate_loss / benchmark_loss)


def maximum_failure_run(values: Sequence[bool]) -> int:
    longest = 0
    current = 0
    for value in values:
        if value:
            current = 0
        else:
            current += 1
            longest = max(longest, current)
    return longest


def coverage_summary(refits: list[dict[str, Any]], method: str) -> dict[str, Any]:
    key = f"{method}_add_fit_success"
    values = [bool(item[key]) for item in refits]
    by_year: dict[str, dict[str, Any]] = {}
    for year in sorted({item["month"][:4] for item in refits}):
        selected = [bool(item[key]) for item in refits if item["month"][:4] == year]
        required = math.ceil(0.83 * len(selected))
        successful = sum(selected)
        by_year[year] = {
            "available_refit_months": len(selected),
            "successful_refit_months": successful,
            "minimum_required": required,
            "passes": successful >= required,
        }
    return {
        "unit": "UNIQUE_MONTHLY_REFIT",
        "phase_success_fraction": float(sum(values) / len(values)),
        "by_year": by_year,
        "maximum_consecutive_failure_months": maximum_failure_run(values),
    }


def coefficient_summary(refits: list[dict[str, Any]], method: str) -> dict[str, Any]:
    key = f"{method}_add_of_coefficient"
    success_key = f"{method}_add_fit_success"
    values = [
        float(item[key])
        for item in refits
        if item[success_key] and item.get(key) is not None
    ]
    final = refits[-1]
    return {
        "successful_monthly_fits": len(values),
        "median": float(np.median(values)) if values else None,
        "stage_end": float(final[key])
        if final[success_key] and final.get(key) is not None
        else None,
        "stage_end_month": final["month"],
        "stage_end_fit_success": bool(final[success_key]),
    }


def calculate_point_metrics(observations: list[dict[str, Any]]) -> dict[str, Any]:
    target = np.asarray([item["target"] for item in observations], dtype=float)
    zero = np.zeros(len(observations), dtype=float)
    ols_add = np.asarray([item["ols_add_prediction"] for item in observations], dtype=float)
    ols_base = np.asarray([item["ols_base_prediction"] for item in observations], dtype=float)
    hist_mean = np.asarray([item["hist_mean_prediction"] for item in observations], dtype=float)
    lad_add = np.asarray([item["lad_add_prediction"] for item in observations], dtype=float)
    lad_base = np.asarray([item["lad_base_prediction"] for item in observations], dtype=float)
    hist_median = np.asarray([item["hist_median_prediction"] for item in observations], dtype=float)
    return {
        "ols_mse_skills": {
            "ADD_vs_BASE": loss_skill(target, ols_add, ols_base, 2),
            "ADD_vs_ZERO": loss_skill(target, ols_add, zero, 2),
            "ADD_vs_HIST_MEAN": loss_skill(target, ols_add, hist_mean, 2),
        },
        "lad_mae_skills": {
            "ADD_vs_BASE": loss_skill(target, lad_add, lad_base, 1),
            "ADD_vs_ZERO": loss_skill(target, lad_add, zero, 1),
            "ADD_vs_HIST_MEDIAN": loss_skill(target, lad_add, hist_median, 1),
        },
    }


def fit_monthly_models(frame: pd.DataFrame, phase: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    config = require_phase(phase)
    decision_dates = pd.to_datetime(frame["decision_time_ms"], unit="ms", utc=True)
    start = pd.Timestamp(config["decision_start"], tz="UTC")
    end = pd.Timestamp(config["decision_end"], tz="UTC") + pd.Timedelta(days=1)
    evaluation = frame.loc[(decision_dates >= start) & (decision_dates < end)].copy()
    if evaluation.empty:
        raise RuntimeError("phase has no evaluation origins")
    expected_days = (pd.Timestamp(config["decision_end"]) - pd.Timestamp(config["decision_start"])).days + 1
    if len(evaluation) != expected_days:
        raise RuntimeError("phase evaluation origins are not complete calendar days")

    observations: list[dict[str, Any]] = []
    refits: list[dict[str, Any]] = []
    active_month: str | None = None
    active: dict[str, Any] = {}
    for _, row in evaluation.iterrows():
        decision = pd.Timestamp(int(row["decision_time_ms"]), unit="ms", tz="UTC")
        month = decision.strftime("%Y-%m")
        if month != active_month:
            mature = frame.loc[frame["target_available_ms"] <= int(row["decision_time_ms"])].copy()
            if len(mature) < MIN_TRAINING_ROWS:
                raise RuntimeError(
                    f"{phase} monthly refit has {len(mature)} mature rows, below {MIN_TRAINING_ROWS}"
                )
            history = mature["target"].to_numpy(dtype=float)
            hist_mean = float(np.mean(history))
            hist_median = float(np.median(history))
            active = {
                "hist_mean": hist_mean,
                "hist_median": hist_median,
                "ols_base": fit_ols(mature, OLS_FEATURES),
                "ols_add": fit_ols(mature, ADD_FEATURES),
                "lad_base": fit_lad(mature, OLS_FEATURES),
                "lad_add": fit_lad(mature, ADD_FEATURES),
                "training_rows": len(mature),
                "refit_decision_utc": decision.isoformat(),
            }
            for method in ("ols", "lad"):
                base: FitOutcome = active[f"{method}_base"]
                if not base.success:
                    active[f"{method}_add"] = FitOutcome(
                        False,
                        None,
                        "BASE_FAILED:" + str(base.reason),
                    )
            refit_record: dict[str, Any] = {
                "month": month,
                "refit_decision_utc": active["refit_decision_utc"],
                "training_rows": active["training_rows"],
            }
            for method in ("ols", "lad"):
                base = active[f"{method}_base"]
                add = active[f"{method}_add"]
                refit_record[f"{method}_base_fit_success"] = base.success
                refit_record[f"{method}_base_failure_reason"] = base.reason
                refit_record[f"{method}_add_fit_success"] = bool(base.success and add.success)
                refit_record[f"{method}_add_failure_reason"] = add.reason
                refit_record[f"{method}_add_of_coefficient"] = (
                    float(add.params[-1])
                    if base.success and add.success and add.params is not None
                    else None
                )
            refits.append(refit_record)
            active_month = month

        record: dict[str, Any] = {
            "decision_date": decision.strftime("%Y-%m-%d"),
            "decision_time_utc": decision.isoformat(),
            "target_available_utc": pd.Timestamp(
                int(row["target_available_ms"]), unit="ms", tz="UTC"
            ).isoformat(),
            "target": float(row["target"]),
            "hist_mean_prediction": float(active["hist_mean"]),
            "hist_median_prediction": float(active["hist_median"]),
        }
        for method in ("ols", "lad"):
            base: FitOutcome = active[f"{method}_base"]
            add: FitOutcome = active[f"{method}_add"]
            fallback = active["hist_mean"] if method == "ols" else active["hist_median"]
            base_prediction, base_prediction_reason = predict_origin(
                base, row, OLS_FEATURES
            )
            if base_prediction is None:
                base_prediction = fallback
            add_prediction, add_prediction_reason = predict_origin(
                add, row, ADD_FEATURES
            )
            if add_prediction is None:
                add_prediction = base_prediction
            record[f"{method}_base_prediction"] = float(base_prediction)
            record[f"{method}_add_prediction"] = float(add_prediction)
            record[f"{method}_base_fit_success"] = base.success
            record[f"{method}_add_fit_success"] = bool(base.success and add.success)
            record[f"{method}_base_prediction_fallback"] = (
                base_prediction_reason is not None
            )
            record[f"{method}_base_prediction_fallback_reason"] = (
                base_prediction_reason
            )
            record[f"{method}_add_prediction_fallback"] = (
                add_prediction_reason is not None
            )
            record[f"{method}_add_prediction_fallback_reason"] = (
                add_prediction_reason
            )
        observations.append(record)

    return observations, refits


def build_phase_result(phase: str, lock: dict[str, Any], frame: pd.DataFrame) -> dict[str, Any]:
    config = require_phase(phase)
    observations, refits = fit_monthly_models(frame, phase)
    metrics = calculate_point_metrics(observations)
    coefficient = {
        "ols": coefficient_summary(refits, "ols"),
        "lad": coefficient_summary(refits, "lad"),
    }
    coverage = {
        "ols": coverage_summary(refits, "ols"),
        "lad": coverage_summary(refits, "lad"),
    }
    return {
        "artifact": "PHASE_RESULT",
        "question_id": QUESTION_ID,
        "research_kind": "PREDICTIVE",
        "phase": phase,
        "phase_role": config["role"],
        "inherited_locked_sign": lock["inherited_locked_sign"],
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": lock["checkpoint_canonical_digest"],
        "manifest_sha256": lock["manifest_sha256"],
        "manifest_canonical_digest": lock["manifest_canonical_digest"],
        "preflight_sha256": lock["preflight_sha256"],
        "preflight_canonical_digest": lock["preflight_canonical_digest"],
        "lock_sha256": sha256_path(phase_path(phase, "lock")),
        "lock_canonical_digest": lock["canonical_digest"],
        "input_sha256": lock["input_sha256"],
        "code_sha256": lock["code_sha256"],
        "environment": environment_identity(),
        "scored_origins": len(observations),
        "monthly_refits": len(refits),
        "point_metrics": metrics,
        "coefficient_summary": coefficient,
        "coverage": coverage,
        "refits": refits,
        "observations_digest": canonical_digest(observations),
        "observations": observations,
        "generated_at_utc": utc_now(),
    }


def command_run_phase(args: argparse.Namespace) -> None:
    phase = args.phase
    require_phase(phase)
    main_name = phase_path(phase, "main").name
    replay_name = phase_path(phase, "replay").name
    if args.output not in {main_name, replay_name}:
        raise RuntimeError(f"output must be {main_name!r} or {replay_name!r}")
    output = HERE / args.output
    main_path = phase_path(phase, "main")
    replay_path = phase_path(phase, "replay")
    gate_path = phase_path(phase, "gate")
    if output.exists() or gate_path.exists():
        raise RuntimeError("phase output or gate already exists; refusing overwrite")
    if args.output == main_name and replay_path.exists():
        raise RuntimeError("orphan replay exists; refusing main run")
    if args.output == replay_name and not main_path.exists():
        raise RuntimeError("main phase result must exist before replay")
    lock, frame = read_phase_lock(phase)
    result = build_phase_result(phase, lock, frame)
    write_json(output, result)
    print(
        json.dumps(
            {
                "status": "PHASE_RESULT_WRITTEN",
                "phase": phase,
                "output": output.name,
                "canonical_digest": read_json(output)["canonical_digest"],
                "observations_digest": result["observations_digest"],
            }
        )
    )


def strict_positive(value: Any) -> bool:
    return isinstance(value, (int, float)) and math.isfinite(float(value)) and float(value) > 0


def nonzero_sign(value: Any) -> int | None:
    if not isinstance(value, (int, float)) or not math.isfinite(float(value)) or float(value) == 0:
        return None
    return 1 if float(value) > 0 else -1


def result_identity_checks(
    result: dict[str, Any],
    phase: str,
    lock: dict[str, Any],
    label: str,
) -> dict[str, bool]:
    expected = {
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": PHASES[phase]["role"],
        "inherited_locked_sign": lock["inherited_locked_sign"],
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": lock["checkpoint_canonical_digest"],
        "manifest_sha256": lock["manifest_sha256"],
        "manifest_canonical_digest": lock["manifest_canonical_digest"],
        "preflight_sha256": lock["preflight_sha256"],
        "preflight_canonical_digest": lock["preflight_canonical_digest"],
        "lock_sha256": sha256_path(phase_path(phase, "lock")),
        "lock_canonical_digest": lock["canonical_digest"],
        "input_sha256": lock["input_sha256"],
        "code_sha256": lock["code_sha256"],
    }
    checks = {
        f"{label}_identity_{key}_matches": result.get(key) == value
        for key, value in expected.items()
    }
    observations = result.get("observations")
    checks[f"{label}_observations_are_list"] = isinstance(observations, list)
    checks[f"{label}_observation_digest_matches"] = bool(
        isinstance(observations, list)
        and result.get("observations_digest") == canonical_digest(observations)
    )
    return checks


def command_qualify_phase(args: argparse.Namespace) -> None:
    phase = args.phase
    lock, _frame = read_phase_lock(phase)
    main_path = phase_path(phase, "main")
    replay_path = phase_path(phase, "replay")
    gate_path = phase_path(phase, "gate")
    if gate_path.exists():
        raise RuntimeError("phase gate already exists; refusing overwrite")
    main = read_json(main_path)
    replay = read_json(replay_path)
    verify_self_digest(main, f"{phase} main")
    verify_self_digest(replay, f"{phase} replay")
    identity_checks = {
        **result_identity_checks(main, phase, lock, "main"),
        **result_identity_checks(replay, phase, lock, "replay"),
    }

    metrics = main["point_metrics"]
    coef = main["coefficient_summary"]
    coverage = main["coverage"]
    replay_checks = {
        "canonical_digest_equal": main["canonical_digest"] == replay["canonical_digest"],
        "observations_digest_equal": (
            main.get("observations_digest") == replay.get("observations_digest")
        ),
        **identity_checks,
    }
    point_checks = {
        f"ols_{name}_positive": strict_positive(value)
        for name, value in metrics["ols_mse_skills"].items()
    }
    point_checks.update(
        {
            f"lad_{name}_positive": strict_positive(value)
            for name, value in metrics["lad_mae_skills"].items()
        }
    )
    coverage_checks: dict[str, bool] = {}
    for method in ("ols", "lad"):
        coverage_checks[f"{method}_refit_phase_at_least_0_90"] = (
            coverage[method]["phase_success_fraction"] >= 0.90
        )
        coverage_checks[f"{method}_each_year_meets_ceil_0_83_months"] = all(
            value["passes"] for value in coverage[method]["by_year"].values()
        )
        coverage_checks[f"{method}_max_consecutive_failed_refit_months_at_most_1"] = (
            coverage[method]["maximum_consecutive_failure_months"] <= 1
        )
    stage_end_fit_checks = {
        "ols_stage_end_add_fit_success": bool(coef["ols"]["stage_end_fit_success"]),
        "lad_stage_end_add_fit_success": bool(coef["lad"]["stage_end_fit_success"]),
    }

    sign_values = {
        "ols_median": nonzero_sign(coef["ols"]["median"]),
        "ols_stage_end": nonzero_sign(coef["ols"]["stage_end"]),
        "lad_median": nonzero_sign(coef["lad"]["median"]),
        "lad_stage_end": nonzero_sign(coef["lad"]["stage_end"]),
    }
    locked_sign: int | None
    if phase == PHASE_ORDER[0]:
        unique_signs = {value for value in sign_values.values() if value is not None}
        sign_checks = {
            "all_four_direction_statistics_nonzero": all(
                value is not None for value in sign_values.values()
            ),
            "ols_lad_median_and_end_consensus": len(unique_signs) == 1,
        }
        locked_sign = next(iter(unique_signs)) if all(sign_checks.values()) else None
    else:
        inherited = lock["inherited_locked_sign"]
        sign_checks = {
            f"{name}_matches_development_sign": value == inherited
            for name, value in sign_values.items()
        }
        locked_sign = int(inherited) if all(sign_checks.values()) else None

    checks = {
        **replay_checks,
        **point_checks,
        **coverage_checks,
        **stage_end_fit_checks,
        **sign_checks,
    }
    evidence_valid = (
        all(replay_checks.values())
        and all(coverage_checks.values())
        and all(stage_end_fit_checks.values())
    )
    predictive_gate_pass = all(point_checks.values()) and all(sign_checks.values())
    if not evidence_valid:
        status = "CANNOT_DETERMINE"
        bounded_conclusion = "CANNOT_DETERMINE"
    elif not predictive_gate_pass:
        status = "FAIL"
        bounded_conclusion = "DOES_NOT_SUPPORT"
    else:
        status = "PASS"
        bounded_conclusion = "PROCEED_TO_NEXT_FIXED_STAGE"
    gate = {
        "artifact": "PHASE_GATE",
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": PHASES[phase]["role"],
        "status": status,
        "bounded_conclusion": bounded_conclusion,
        "locked_sign": locked_sign if status == "PASS" else None,
        "locked_sign_label": (
            "POSITIVE" if locked_sign == 1 else "NEGATIVE" if locked_sign == -1 else None
        ),
        "sign_statistics": sign_values,
        "checks": checks,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": lock["checkpoint_canonical_digest"],
        "main_sha256": sha256_path(main_path),
        "main_canonical_digest": main["canonical_digest"],
        "replay_sha256": sha256_path(replay_path),
        "replay_canonical_digest": replay["canonical_digest"],
        "observations_digest": main["observations_digest"],
        "failure_policy": (
            "IDENTITY_OR_COVERAGE_FAILURE_CANNOT_DETERMINE_VALID_SIGN_OR_POINT_SKILL_"
            "FAILURE_DOES_NOT_SUPPORT_ALL_FAILURES_STOP_NO_RESCUE"
        ),
        "generated_at_utc": utc_now(),
    }
    write_json(gate_path, gate)
    print(
        json.dumps(
            {
                "status": status,
                "phase": phase,
                "locked_sign": gate["locked_sign_label"],
                "failed_checks": [key for key, value in checks.items() if not value],
            }
        )
    )


def all_phase_gates_pass() -> tuple[int, list[dict[str, Any]]]:
    gates = [verify_gate_artifact(phase) for phase in PHASE_ORDER]
    if any(gate.get("status") != "PASS" for gate in gates):
        raise RuntimeError("final analysis remains sealed until all three phase gates pass")
    signs = {gate.get("locked_sign") for gate in gates}
    if len(signs) != 1 or next(iter(signs)) not in {-1, 1}:
        raise RuntimeError("phase gates do not carry one consistent development sign")
    return int(next(iter(signs))), gates


def block_bootstrap_skills(
    observations: list[dict[str, Any]],
    draws: int = BOOTSTRAP_DRAWS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any]:
    n = len(observations)
    if n < BOOTSTRAP_BLOCK * 2:
        raise RuntimeError("too few pooled observations for fixed block bootstrap")
    target = np.asarray([item["target"] for item in observations], dtype=float)
    ols_add = np.asarray([item["ols_add_prediction"] for item in observations], dtype=float)
    ols_base = np.asarray([item["ols_base_prediction"] for item in observations], dtype=float)
    lad_add = np.asarray([item["lad_add_prediction"] for item in observations], dtype=float)
    lad_base = np.asarray([item["lad_base_prediction"] for item in observations], dtype=float)
    rng = np.random.default_rng(seed)
    blocks_needed = math.ceil(n / BOOTSTRAP_BLOCK)
    max_start = n - BOOTSTRAP_BLOCK
    ols_skills = np.empty(draws, dtype=float)
    lad_skills = np.empty(draws, dtype=float)
    for draw in range(draws):
        starts = rng.integers(0, max_start + 1, size=blocks_needed)
        indices = np.concatenate(
            [np.arange(start, start + BOOTSTRAP_BLOCK, dtype=int) for start in starts]
        )[:n]
        ols_value = loss_skill(
            target[indices],
            ols_add[indices],
            ols_base[indices],
            2,
        )
        lad_value = loss_skill(
            target[indices],
            lad_add[indices],
            lad_base[indices],
            1,
        )
        if ols_value is None or lad_value is None:
            raise RuntimeError("bootstrap produced an undefined paired skill")
        ols_skills[draw] = ols_value
        lad_skills[draw] = lad_value
    return {
        "type": "paired_noncircular_moving_block",
        "block_length_scored_days": BOOTSTRAP_BLOCK,
        "repetitions": draws,
        "seed": seed,
        "ols_add_vs_base_mse_skill_q05": float(np.quantile(ols_skills, 0.05)),
        "ols_add_vs_base_mse_skill_median": float(np.median(ols_skills)),
        "lad_add_vs_base_mae_skill_q05": float(np.quantile(lad_skills, 0.05)),
        "lad_add_vs_base_mae_skill_median": float(np.median(lad_skills)),
        "draw_digest": canonical_digest(
            {
                "ols": [float(value) for value in ols_skills],
                "lad": [float(value) for value in lad_skills],
            }
        ),
    }


def delete_year_metrics(
    observations: list[dict[str, Any]],
) -> dict[str, Any]:
    years = sorted({item["decision_date"][:4] for item in observations})
    results: dict[str, Any] = {}
    for deleted in years:
        remaining = [
            item for item in observations if item["decision_date"][:4] != deleted
        ]
        if not remaining:
            raise RuntimeError("delete-year leaves no observations")
        point = calculate_point_metrics(remaining)
        results[deleted] = {
            "remaining_origins": len(remaining),
            "ols_add_vs_base_mse_skill": point["ols_mse_skills"]["ADD_vs_BASE"],
            "lad_add_vs_base_mae_skill": point["lad_mae_skills"]["ADD_vs_BASE"],
        }
    return results


def collect_pooled_inputs() -> tuple[int, list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    locked_sign, gates = all_phase_gates_pass()
    observations: list[dict[str, Any]] = []
    refits: list[dict[str, Any]] = []
    bindings: list[dict[str, Any]] = []
    for phase, gate in zip(PHASE_ORDER, gates, strict=True):
        result_path = phase_path(phase, "main")
        result = read_json(result_path)
        verify_self_digest(result, f"{phase} main")
        if result.get("observations_digest") != canonical_digest(result.get("observations")):
            raise RuntimeError(f"{phase} main observation digest mismatch")
        observations.extend(result["observations"])
        refits.extend(result["refits"])
        bindings.append(
            {
                "phase": phase,
                "result_sha256": sha256_path(result_path),
                "result_canonical_digest": result["canonical_digest"],
                "result_observations_digest": result["observations_digest"],
                "gate_sha256": sha256_path(phase_path(phase, "gate")),
                "gate_canonical_digest": gate["canonical_digest"],
            }
        )
    dates = [item["decision_date"] for item in observations]
    if dates != sorted(dates) or len(dates) != len(set(dates)):
        raise RuntimeError("pooled phase observations are not unique and ordered")
    expected = pd.date_range(
        PHASES[PHASE_ORDER[0]]["decision_start"],
        PHASES[PHASE_ORDER[-1]]["decision_end"],
        freq="D",
    ).strftime("%Y-%m-%d").tolist()
    if dates != expected:
        raise RuntimeError("pooled phase observations are not a complete daily sequence")
    return locked_sign, observations, refits, bindings


def build_final_result() -> dict[str, Any]:
    checkpoint = assert_checkpoint()
    locked_sign, observations, refits, bindings = collect_pooled_inputs()
    point = calculate_point_metrics(observations)
    bootstrap = block_bootstrap_skills(observations)
    delete_year = delete_year_metrics(observations)
    return {
        "artifact": "POOLED_FINAL_RESULT",
        "question_id": QUESTION_ID,
        "research_kind": "PREDICTIVE",
        "locked_development_sign": locked_sign,
        "locked_development_sign_label": "POSITIVE" if locked_sign == 1 else "NEGATIVE",
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "phase_bindings": bindings,
        "phase_bindings_digest": canonical_digest(bindings),
        "environment": environment_identity(),
        "pooled_origins": len(observations),
        "pooled_point_metrics": point,
        "bootstrap": bootstrap,
        "delete_year": delete_year,
        "observations_digest": canonical_digest(observations),
        "refits_digest": canonical_digest(refits),
        "generated_at_utc": utc_now(),
    }


def command_run_final(args: argparse.Namespace) -> None:
    main_path = HERE / "pooled_final.json"
    replay_path = HERE / "pooled_final_replay.json"
    gate_path = HERE / "pooled_final_gate.json"
    if args.output not in {main_path.name, replay_path.name}:
        raise RuntimeError(
            f"output must be {main_path.name!r} or {replay_path.name!r}"
        )
    output = HERE / args.output
    if output.exists() or gate_path.exists():
        raise RuntimeError("final output or gate already exists; refusing overwrite")
    if output == main_path and replay_path.exists():
        raise RuntimeError("orphan final replay exists")
    if output == replay_path and not main_path.exists():
        raise RuntimeError("final main result must exist before replay")
    result = build_final_result()
    write_json(output, result)
    print(
        json.dumps(
            {
                "status": "FINAL_RESULT_WRITTEN",
                "output": output.name,
                "canonical_digest": read_json(output)["canonical_digest"],
            }
        )
    )


def final_identity_checks(
    result: dict[str, Any],
    label: str,
) -> tuple[dict[str, bool], int]:
    checkpoint = assert_checkpoint()
    locked_sign, observations, refits, bindings = collect_pooled_inputs()
    expected = {
        "question_id": QUESTION_ID,
        "locked_development_sign": locked_sign,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "phase_bindings": bindings,
        "phase_bindings_digest": canonical_digest(bindings),
        "observations_digest": canonical_digest(observations),
        "refits_digest": canonical_digest(refits),
    }
    checks = {
        f"{label}_identity_{key}_matches": result.get(key) == value
        for key, value in expected.items()
    }
    return checks, locked_sign


def command_qualify_final(_args: argparse.Namespace) -> None:
    main_path = HERE / "pooled_final.json"
    replay_path = HERE / "pooled_final_replay.json"
    gate_path = HERE / "pooled_final_gate.json"
    if gate_path.exists():
        raise RuntimeError("final gate already exists; refusing overwrite")
    main = read_json(main_path)
    replay = read_json(replay_path)
    verify_self_digest(main, "final main")
    verify_self_digest(replay, "final replay")
    main_identity_checks, locked_sign = final_identity_checks(main, "main")
    replay_identity_checks, replay_expected_sign = final_identity_checks(
        replay, "replay"
    )
    if replay_expected_sign != locked_sign:
        raise RuntimeError("trusted phase gates disagree during final qualification")
    bootstrap = main["bootstrap"]
    checks: dict[str, bool] = {
        **main_identity_checks,
        **replay_identity_checks,
        "main_replay_canonical_digest_equal": (
            main["canonical_digest"] == replay["canonical_digest"]
        ),
        "main_replay_observations_digest_equal": (
            main.get("observations_digest") == replay.get("observations_digest")
        ),
        "ols_bootstrap_q05_positive": strict_positive(
            bootstrap["ols_add_vs_base_mse_skill_q05"]
        ),
        "lad_bootstrap_q05_positive": strict_positive(
            bootstrap["lad_add_vs_base_mae_skill_q05"]
        ),
    }
    for year, item in main["delete_year"].items():
        checks[f"delete_{year}_ols_skill_positive"] = strict_positive(
            item["ols_add_vs_base_mse_skill"]
        )
        checks[f"delete_{year}_lad_skill_positive"] = strict_positive(
            item["lad_add_vs_base_mae_skill"]
        )
    identity_checks = {
        **main_identity_checks,
        **replay_identity_checks,
        "main_replay_canonical_digest_equal": checks[
            "main_replay_canonical_digest_equal"
        ],
        "main_replay_observations_digest_equal": checks[
            "main_replay_observations_digest_equal"
        ],
    }
    predictive_checks = {
        key: value
        for key, value in checks.items()
        if key not in identity_checks
    }
    if not all(identity_checks.values()):
        status = "CANNOT_DETERMINE"
        bounded_conclusion = "CANNOT_DETERMINE"
    elif not all(predictive_checks.values()):
        status = "FAIL"
        bounded_conclusion = "DOES_NOT_SUPPORT"
    else:
        status = "PASS"
        bounded_conclusion = "SUPPORTS_WITHIN_SCOPE"
    gate = {
        "artifact": "POOLED_FINAL_GATE",
        "question_id": QUESTION_ID,
        "status": status,
        "bounded_conclusion": bounded_conclusion,
        "claim": (
            "The fixed Binance BTCUSDT log buy/sell quote-flow measure adds "
            "cross-stage reproducible next-session return prediction conditional on "
            "same-day return and quote-volume change."
        ),
        "locked_development_sign": locked_sign,
        "locked_development_sign_label": "POSITIVE" if locked_sign == 1 else "NEGATIVE",
        "checks": checks,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "main_sha256": sha256_path(main_path),
        "main_canonical_digest": main["canonical_digest"],
        "replay_sha256": sha256_path(replay_path),
        "replay_canonical_digest": replay["canonical_digest"],
        "failure_policy": (
            "IDENTITY_FAILURE_CANNOT_DETERMINE_VALID_BOOTSTRAP_OR_DELETE_YEAR_SKILL_"
            "FAILURE_DOES_NOT_SUPPORT_ALL_FAILURES_STOP_NO_RESCUE"
        ),
        "product_effects": "NONE",
        "generated_at_utc": utc_now(),
    }
    write_json(gate_path, gate)
    print(
        json.dumps(
            {
                "status": status,
                "bounded_conclusion": gate["bounded_conclusion"],
                "failed_checks": [key for key, value in checks.items() if not value],
            }
        )
    )


def command_self_check(_args: argparse.Namespace) -> None:
    # No network, checkpoint, cache, or real market file is touched in this command.
    ms_open = 1_735_689_600_000
    us_open = 1_735_689_600_000_000
    us_close = 1_735_693_199_999_999
    if normalize_timestamp(ms_open, "2024-12", "open_time") != ms_open:
        raise RuntimeError("synthetic millisecond normalization failed")
    if normalize_timestamp(us_open, "2025-01", "open_time") != ms_open:
        raise RuntimeError("synthetic microsecond open normalization failed")
    if normalize_timestamp(us_close, "2025-01", "close_time") != 1_735_693_199_999:
        raise RuntimeError("synthetic microsecond close normalization failed")

    rng = np.random.default_rng(12345)
    rows = 600
    r_d = rng.normal(0.0, 0.02, rows)
    dlog_qv = rng.normal(0.0, 0.2, rows)
    of_d = rng.normal(0.0, 0.7, rows)
    noise = rng.normal(0.0, 0.003, rows)
    target = 0.15 * r_d - 0.01 * dlog_qv + 0.004 * of_d + noise
    synthetic = pd.DataFrame(
        {
            "r_d": r_d,
            "dlog_qv_d": dlog_qv,
            "of_d": of_d,
            "target": target,
        }
    )
    ols = fit_ols(synthetic, ADD_FEATURES)
    lad = fit_lad(synthetic, ADD_FEATURES)
    if not ols.success or not lad.success or ols.params is None or lad.params is None:
        raise RuntimeError("synthetic OLS/LAD qualification failed")
    if nonzero_sign(ols.params[-1]) != 1 or nonzero_sign(lad.params[-1]) != 1:
        raise RuntimeError("synthetic OLS/LAD sign recovery failed")

    observations: list[dict[str, Any]] = []
    for index in range(80):
        actual = float(target[index])
        base = actual + float(noise[index]) * 2.0 + 0.001
        add = actual + float(noise[index]) * 0.5
        observations.append(
            {
                "target": float(actual),
                "ols_base_prediction": float(base),
                "ols_add_prediction": float(add),
                "lad_base_prediction": float(base),
                "lad_add_prediction": float(add),
            }
        )
    first = block_bootstrap_skills(observations, draws=25, seed=7)
    second = block_bootstrap_skills(observations, draws=25, seed=7)
    if first != second:
        raise RuntimeError("synthetic bootstrap replay is not deterministic")

    exact = Decimal("1.00000000")
    hourly = [Decimal("0.04166667")] * 24
    if abs(exact - sum(hourly, Decimal(0))) > Decimal("0.0000002"):
        raise RuntimeError("synthetic Decimal reconciliation tolerance failed")
    print(
        json.dumps(
            {
                "status": "PASS",
                "scope": "SYNTHETIC_ONLY_NO_NETWORK_NO_MARKET_DATA_NO_OUTCOME",
                "ols_of_coefficient": rounded(ols.params[-1]),
                "lad_of_coefficient": rounded(lad.params[-1]),
                "bootstrap_replay_digest": first["draw_digest"],
            }
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Frozen sequential predictive study of Binance BTCUSDT daily log "
            "buy/sell quote flow and next-session return."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    seal = subparsers.add_parser("seal-checkpoint")
    seal.set_defaults(func=command_seal_checkpoint)
    for name, function in (
        ("fetch", command_fetch),
        ("prepare-phase", command_prepare_phase),
        ("run-phase", command_run_phase),
        ("qualify-phase", command_qualify_phase),
    ):
        command = subparsers.add_parser(name)
        command.add_argument("--phase", required=True, choices=PHASE_ORDER)
        if name == "run-phase":
            command.add_argument("--output", required=True)
        command.set_defaults(func=function)
    run_final = subparsers.add_parser("run-final")
    run_final.add_argument("--output", required=True)
    run_final.set_defaults(func=command_run_final)
    qualify_final = subparsers.add_parser("qualify-final")
    qualify_final.set_defaults(func=command_qualify_final)
    self_check = subparsers.add_parser("self-check")
    self_check.set_defaults(func=command_self_check)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
