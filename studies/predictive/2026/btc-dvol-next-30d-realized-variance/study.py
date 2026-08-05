from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import math
import platform
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
CHECKPOINT_PATH = HERE / "checkpoint.json"
MANIFEST_PATH = HERE / "source_manifest.json"
PREFLIGHT_PATH = HERE / "preflight.json"
LOCK_PATH = HERE / "pre_result_lock.json"
RESULT_PATH = HERE / "development.json"
REPLAY_PATH = HERE / "development_replay.json"
GATE_PATH = HERE / "development_gate.json"
RESULT_NOTE_PATH = HERE / "result.md"

DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-dvol-next-30d-realized-variance/2026-07-23-v1"
DERIBIT_RAW_DIR = DATA_ROOT / "deribit"
COINBASE_RAW_DIR = DATA_ROOT / "coinbase"

QUESTION_ID = "BTC_DVOL_INCREMENTAL_NEXT_30D_REALIZED_VARIANCE_V1"
DERIBIT_API = "https://www.deribit.com/api/v2/public/get_volatility_index_data"
COINBASE_API = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
DVOL_FIRST = pd.Timestamp("2021-04-01T00:00:00Z")
PRICE_FIRST = pd.Timestamp("2021-03-31T23:00:00Z")
LAST_HOUR = pd.Timestamp("2026-07-21T23:00:00Z")
TRAINING_ROWS = 730
TARGET_DAYS = 30
TARGET_FIRST_OFFSET_DAYS = 2
TARGET_LAST_OFFSET_DAYS = 31
BOOTSTRAP_BLOCKS = (8, 13)
BOOTSTRAP_DRAWS = 5000
BOOTSTRAP_SEED = 2718
COINBASE_CHUNK_HOURS = 250
MODEL_COLUMNS = {
    "DVOL_ONLY": ("dvol_log_variance",),
    "HAR_RV": ("log_rv_1d", "log_rv_7d", "log_rv_30d"),
    "HAR_RV_DVOL": (
        "log_rv_1d",
        "log_rv_7d",
        "log_rv_30d",
        "dvol_log_variance",
    ),
}
SEMANTIC_FILES = ("README.md", "checkpoint.json", "preregistration.md", "sources.md", "study.py")
OUTCOME_ARTIFACTS = (RESULT_PATH, REPLAY_PATH, GATE_PATH, RESULT_NOTE_PATH)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def iso_z(value: pd.Timestamp) -> str:
    return value.tz_convert("UTC").isoformat().replace("+00:00", "Z")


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
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_self_digest(value: dict[str, Any], label: str) -> None:
    expected = canonical_digest(digest_payload(value))
    if value.get("canonical_digest") != expected:
        raise RuntimeError(f"{label} canonical digest mismatch")


def environment_identity() -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
    }


def validate_checkpoint_config(checkpoint: dict[str, Any], require_sealed: bool) -> None:
    if checkpoint.get("question_id") != QUESTION_ID:
        raise RuntimeError("checkpoint question identity mismatch")
    if require_sealed:
        if checkpoint.get("canonical_digest") in {None, "PENDING"}:
            raise RuntimeError("checkpoint is not sealed")
        verify_self_digest(checkpoint, "checkpoint")
    data = checkpoint["data"]
    expected_data = {
        "dvol_provider": "Deribit production public/get_volatility_index_data",
        "dvol_currency": "BTC",
        "dvol_resolution_seconds": 3600,
        "dvol_first_hour": iso_z(DVOL_FIRST),
        "price_provider": "Coinbase Exchange product candles",
        "price_product": "BTC-USD",
        "price_granularity_seconds": 3600,
        "price_first_hour_including_return_lag": iso_z(PRICE_FIRST),
        "last_hour": iso_z(LAST_HOUR),
        "hourly_availability_delay_minutes_after_bucket_end": 5,
        "fetch_not_before": "2026-07-22T00:05:00Z",
        "coinbase_request_envelope_end_after_last_accepted_bucket_hours": 1,
        "raw_reuse_requires_verified_acquisition_sidecar": True,
        "missing_policy": "STOP_NO_FILL",
        "vintage_semantics": "CURRENT_VINTAGE_SEQUENTIAL_REPLAY",
        "external_cache": DATA_ROOT.as_posix(),
    }
    if data != expected_data:
        raise RuntimeError("checkpoint data configuration drift")
    expected_features = {
        "daily_variance": "sum_24_hourly_log_returns_squared",
        "annualization_days": 365,
        "har_columns": ["log_rv_1d", "log_rv_7d", "log_rv_30d"],
        "candidate_column": "2_times_log_raw_dvol_close_at_23_utc",
        "dvol_unit_multiplier": "NONE_SCALE_ABSORBED_BY_INTERCEPT",
    }
    if checkpoint.get("features") != expected_features:
        raise RuntimeError("feature semantics drift")
    expected_target = {
        "formula": "365_over_30_times_sum_raw_hourly_variance_over_feature_day_plus_2_through_plus_31",
        "horizon_complete_utc_days": TARGET_DAYS,
        "first_target_day_relative_to_monday_origin": 1,
        "last_target_day_relative_to_monday_origin": 30,
        "model_target": "natural_log_annualized_variance",
        "training_maturity_rule": "feature_date_plus_31_label_end_strictly_before_monday_origin_date",
    }
    if checkpoint.get("target") != expected_target:
        raise RuntimeError("target or maturity semantics drift")
    expected_model = {
        "evaluation_origins": "mondays_at_00_05_utc_with_complete_target",
        "training_rows": "last_730_joint_complete_mature_consecutive_calendar_daily_rows",
        "training_window_rows": TRAINING_ROWS,
        "models": {"LOG_HISTORY": [], **{key: list(value) for key, value in MODEL_COLUMNS.items()}},
        "implementation": "numpy.linalg.lstsq_with_intercept",
        "scaling": "per_origin_training_median_and_iqr_fail_if_nonpositive",
        "variance_back_transform": "direct_exp_no_smearing_no_clipping",
        "hyperparameter_search_count": 0,
    }
    if checkpoint.get("model") != expected_model:
        raise RuntimeError("model grid or implementation semantics drift")
    expected_evaluation = {
        "primary_metric": "QLIKE",
        "auxiliary_metric": "LOG_MSE",
        "primary_comparison": "HAR_RV_DVOL_vs_HAR_RV",
        "chronological_eras": "numpy_array_split_three_equal_ordered_parts",
        "bootstrap": {
            "type": "paired_noncircular_moving_block",
            "block_length_weekly_origins": list(BOOTSTRAP_BLOCKS),
            "repetitions": BOOTSTRAP_DRAWS,
            "base_seed": BOOTSTRAP_SEED,
            "seed_rule": "base_seed_plus_block_length",
        },
        "delete_period": "each_complete_calendar_year_without_refit",
    }
    if checkpoint.get("evaluation") != expected_evaluation:
        raise RuntimeError("evaluation semantics drift")
    expected_gate = {
        "min_paired_origins": 150,
        "min_origins_per_chronological_third": 45,
        "min_primary_qlike_skill": 0.05,
        "log_mse_skill_strictly_positive": True,
        "candidate_beats_dvol_only_qlike": True,
        "candidate_beats_log_history_qlike": True,
        "all_chronological_third_skills_strictly_positive": True,
        "all_bootstrap_skill_q05_strictly_positive": True,
        "min_complete_delete_years": 2,
        "min_delete_year_skill": 0.0,
        "main_replay_canonical_digest_equal": True,
    }
    if checkpoint.get("gate") != expected_gate:
        raise RuntimeError("gate semantics drift")


def assert_checkpoint() -> dict[str, Any]:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint_config(checkpoint, require_sealed=True)
    return checkpoint


def command_seal_checkpoint() -> None:
    if (
        MANIFEST_PATH.exists()
        or PREFLIGHT_PATH.exists()
        or LOCK_PATH.exists()
        or any(path.exists() for path in OUTCOME_ARTIFACTS)
    ):
        raise RuntimeError("evidence already exists; checkpoint cannot be sealed or changed")
    checkpoint = read_json(CHECKPOINT_PATH)
    if checkpoint.get("canonical_digest") != "PENDING":
        raise RuntimeError("checkpoint is already sealed")
    validate_checkpoint_config(checkpoint, require_sealed=False)
    write_json(CHECKPOINT_PATH, checkpoint)
    sealed = assert_checkpoint()
    print(json.dumps({"status": "SEALED", "canonical_digest": sealed["canonical_digest"]}))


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


def parse_deribit_payload(raw: bytes) -> tuple[list[list[Any]], int | None]:
    payload = json.loads(raw)
    if not isinstance(payload, dict):
        raise RuntimeError("Deribit response is not an object")
    if payload.get("error") is not None:
        raise RuntimeError(f"Deribit API error: {payload['error']}")
    result = payload.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("data"), list):
        raise RuntimeError("Deribit response lacks result.data")
    continuation = result.get("continuation")
    if continuation is not None and (
        isinstance(continuation, bool) or not isinstance(continuation, int)
    ):
        raise RuntimeError("Deribit continuation is not an integer or null")
    return result["data"], continuation


def acquisition_sidecar_path(path: Path) -> Path:
    return path.with_suffix(path.suffix + ".acquisition.json")


def get_or_fetch(
    path: Path,
    url: str,
    checkpoint: dict[str, Any],
) -> tuple[bytes, int | None, dict[str, str], str, str]:
    sidecar_path = acquisition_sidecar_path(path)
    if path.exists() != sidecar_path.exists():
        raise RuntimeError(f"raw evidence and acquisition sidecar must coexist: {path}")
    if path.exists():
        raw = path.read_bytes()
        sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
        expected = {
            "request_url": url,
            "raw_sha256": sha256_bytes(raw),
            "raw_bytes": len(raw),
            "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
            "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        }
        for key, value in expected.items():
            if sidecar.get(key) != value:
                raise RuntimeError(f"acquisition sidecar mismatch for {key}: {path}")
        acquired_at = sidecar.get("acquired_at_utc")
        if not isinstance(acquired_at, str) or pd.Timestamp(acquired_at) < pd.Timestamp(
            "2026-07-22T00:05:00Z"
        ):
            raise RuntimeError(f"raw evidence lacks a trustworthy post-cutoff acquisition time: {path}")
        return (
            raw,
            sidecar.get("http_status"),
            sidecar.get("response_headers", {}),
            "REUSED_WITH_VERIFIED_ACQUISITION_SIDECAR",
            acquired_at,
        )
    raw, status, headers = http_get(url)
    acquired_at = utc_now()
    write_bytes_atomic(path, raw)
    sidecar = {
        "request_url": url,
        "acquired_at_utc": acquired_at,
        "http_status": status,
        "response_headers": headers,
        "raw_sha256": sha256_bytes(raw),
        "raw_bytes": len(raw),
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
    }
    sidecar_path.write_text(
        json.dumps(sidecar, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return raw, status, headers, "DOWNLOADED", acquired_at


def fetch_deribit_pages(checkpoint: dict[str, Any]) -> list[dict[str, Any]]:
    start_ms = int(DVOL_FIRST.timestamp() * 1000)
    current_end = int(LAST_HOUR.timestamp() * 1000)
    pages: list[dict[str, Any]] = []
    seen_ends: set[int] = set()
    for page_index in range(1000):
        if current_end in seen_ends:
            raise RuntimeError("Deribit pagination end repeated")
        seen_ends.add(current_end)
        params = {
            "currency": "BTC",
            "start_timestamp": str(start_ms),
            "end_timestamp": str(current_end),
            "resolution": "3600",
        }
        url = DERIBIT_API + "?" + urllib.parse.urlencode(params)
        path = DERIBIT_RAW_DIR / f"page-{page_index:03d}-end-{current_end}.json"
        raw, status, headers, acquisition, acquired_at = get_or_fetch(path, url, checkpoint)
        rows, continuation = parse_deribit_payload(raw)
        pages.append({
            "page_index": page_index,
            "request_url": url,
            "request_end_timestamp_ms": current_end,
            "http_status": status,
            "response_headers": headers,
            "acquisition": acquisition,
            "acquired_at_utc": acquired_at,
            "raw_path": str(path),
            "raw_sha256": sha256_bytes(raw),
            "raw_bytes": len(raw),
            "acquisition_sidecar_path": str(acquisition_sidecar_path(path)),
            "acquisition_sidecar_sha256": sha256_path(acquisition_sidecar_path(path)),
            "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
            "checkpoint_canonical_digest": checkpoint["canonical_digest"],
            "returned_rows": len(rows),
            "continuation": continuation,
        })
        if continuation is None:
            break
        if continuation >= current_end:
            raise RuntimeError("Deribit continuation is not strictly decreasing")
        if continuation < start_ms:
            raise RuntimeError("Deribit continuation moved before fixed start instead of terminating")
        current_end = continuation
        time.sleep(1.0)
    else:
        raise RuntimeError("Deribit pagination exceeded frozen safety bound")
    return pages


def coinbase_chunks() -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    chunks: list[tuple[pd.Timestamp, pd.Timestamp]] = []
    cursor = PRICE_FIRST
    while cursor <= LAST_HOUR:
        end = min(cursor + pd.Timedelta(hours=COINBASE_CHUNK_HOURS - 1), LAST_HOUR)
        chunks.append((cursor, end))
        cursor = end + pd.Timedelta(hours=1)
    return chunks


def fetch_coinbase_pages(checkpoint: dict[str, Any]) -> list[dict[str, Any]]:
    pages: list[dict[str, Any]] = []
    for page_index, (accepted_start, accepted_end) in enumerate(coinbase_chunks()):
        request_end = accepted_end + pd.Timedelta(hours=1)
        params = {
            "granularity": "3600",
            "start": iso_z(accepted_start),
            "end": iso_z(request_end),
        }
        url = COINBASE_API + "?" + urllib.parse.urlencode(params)
        start_s = int(accepted_start.timestamp())
        end_s = int(request_end.timestamp())
        path = COINBASE_RAW_DIR / f"chunk-{page_index:03d}-{start_s}-{end_s}.json"
        raw, status, headers, acquisition, acquired_at = get_or_fetch(path, url, checkpoint)
        payload = json.loads(raw)
        if not isinstance(payload, list):
            raise RuntimeError(f"Coinbase response {page_index} is not an array")
        pages.append({
            "page_index": page_index,
            "request_url": url,
            "request_start": iso_z(accepted_start),
            "request_end": iso_z(request_end),
            "accepted_first_bucket": iso_z(accepted_start),
            "accepted_last_bucket": iso_z(accepted_end),
            "accepted_bucket_count": int(
                (accepted_end - accepted_start) / pd.Timedelta(hours=1)
            ) + 1,
            "http_status": status,
            "response_headers": headers,
            "acquisition": acquisition,
            "acquired_at_utc": acquired_at,
            "raw_path": str(path),
            "raw_sha256": sha256_bytes(raw),
            "raw_bytes": len(raw),
            "acquisition_sidecar_path": str(acquisition_sidecar_path(path)),
            "acquisition_sidecar_sha256": sha256_path(acquisition_sidecar_path(path)),
            "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
            "checkpoint_canonical_digest": checkpoint["canonical_digest"],
            "returned_rows": len(payload),
        })
        time.sleep(0.12)
    return pages


def verify_page_bytes(item: dict[str, Any]) -> bytes:
    path = Path(item["raw_path"])
    raw = path.read_bytes()
    if sha256_bytes(raw) != item["raw_sha256"] or len(raw) != item["raw_bytes"]:
        raise RuntimeError(f"raw evidence identity mismatch: {path}")
    sidecar_path = Path(item["acquisition_sidecar_path"])
    if sha256_path(sidecar_path) != item["acquisition_sidecar_sha256"]:
        raise RuntimeError(f"acquisition sidecar identity mismatch: {sidecar_path}")
    sidecar = json.loads(sidecar_path.read_text(encoding="utf-8"))
    expected = {
        "request_url": item["request_url"],
        "acquired_at_utc": item["acquired_at_utc"],
        "http_status": item["http_status"],
        "response_headers": item["response_headers"],
        "raw_sha256": item["raw_sha256"],
        "raw_bytes": item["raw_bytes"],
        "checkpoint_sha256": item["checkpoint_sha256"],
        "checkpoint_canonical_digest": item["checkpoint_canonical_digest"],
    }
    for key, value in expected.items():
        if sidecar.get(key) != value:
            raise RuntimeError(f"acquisition sidecar content mismatch for {key}: {sidecar_path}")
    return raw


def parse_deribit_pages(pages: list[dict[str, Any]]) -> tuple[pd.DataFrame, dict[str, Any]]:
    by_timestamp: dict[int, tuple[float, float, float, float]] = {}
    excluded_before_start = 0
    duplicate_identical = 0
    for page in pages:
        raw = verify_page_bytes(page)
        rows, continuation = parse_deribit_payload(raw)
        if continuation != page["continuation"] or len(rows) != page["returned_rows"]:
            raise RuntimeError("Deribit page structure changed")
        for row in rows:
            if not isinstance(row, list) or len(row) != 5:
                raise RuntimeError("Deribit row does not have five fields")
            timestamp = row[0]
            if isinstance(timestamp, bool) or not isinstance(timestamp, int):
                raise RuntimeError("Deribit timestamp is not integer milliseconds")
            if timestamp % 3_600_000 != 0:
                raise RuntimeError("Deribit timestamp is not aligned to an hour")
            values = tuple(float(value) for value in row[1:])
            if any(not math.isfinite(value) or value <= 0.0 for value in values):
                raise RuntimeError("Deribit OHLC contains invalid values")
            open_, high, low, close = values
            if low > high or not (low <= open_ <= high and low <= close <= high):
                raise RuntimeError("Deribit OHLC ordering is invalid")
            timestamp_value = pd.Timestamp(timestamp, unit="ms", tz="UTC")
            if timestamp_value > LAST_HOUR:
                raise RuntimeError("Deribit returned a row after the frozen cutoff")
            if timestamp_value < DVOL_FIRST:
                excluded_before_start += 1
                continue
            prior = by_timestamp.get(timestamp)
            if prior is not None:
                if prior != values:
                    raise RuntimeError("Deribit duplicate timestamp has conflicting OHLC")
                duplicate_identical += 1
            else:
                by_timestamp[timestamp] = values
    if not by_timestamp:
        raise RuntimeError("Deribit source contains no in-range rows")
    records = [
        (pd.Timestamp(timestamp, unit="ms", tz="UTC"), *values)
        for timestamp, values in sorted(by_timestamp.items())
    ]
    frame = pd.DataFrame(records, columns=["timestamp", "open", "high", "low", "close"])
    expected = pd.date_range(DVOL_FIRST, LAST_HOUR, freq="h", tz="UTC")
    actual = pd.DatetimeIndex(frame["timestamp"])
    missing = expected.difference(actual)
    extra = actual.difference(expected)
    metadata = {
        "rows": len(frame),
        "first_hour": iso_z(actual[0]),
        "last_hour": iso_z(actual[-1]),
        "expected_rows": len(expected),
        "missing_hour_count": len(missing),
        "extra_hour_count": len(extra),
        "duplicate_identical_count": duplicate_identical,
        "excluded_before_fixed_start_count": excluded_before_start,
        "all_ohlc_positive_finite_and_ordered": True,
        "timestamp_digest": canonical_digest([iso_z(value) for value in actual]),
    }
    return frame, metadata


def parse_coinbase_pages(pages: list[dict[str, Any]]) -> tuple[pd.DataFrame, dict[str, Any]]:
    by_timestamp: dict[int, tuple[float, float, float, float, float]] = {}
    excluded_outside_global = 0
    duplicate_identical = 0
    for page in pages:
        raw = verify_page_bytes(page)
        payload = json.loads(raw)
        if not isinstance(payload, list) or len(payload) != page["returned_rows"]:
            raise RuntimeError("Coinbase page structure changed")
        for row in payload:
            if not isinstance(row, list) or len(row) != 6:
                raise RuntimeError("Coinbase candle does not have six fields")
            timestamp = row[0]
            if isinstance(timestamp, bool) or not isinstance(timestamp, int):
                raise RuntimeError("Coinbase timestamp is not integer seconds")
            if timestamp % 3600 != 0:
                raise RuntimeError("Coinbase timestamp is not aligned to an hour")
            values = tuple(float(value) for value in row[1:])
            low, high, open_, close, volume = values
            if any(
                not math.isfinite(value) or value <= 0.0
                for value in (low, high, open_, close)
            ) or not math.isfinite(volume) or volume < 0.0:
                raise RuntimeError("Coinbase candle contains invalid OHLC or volume")
            if low > high or not (low <= open_ <= high and low <= close <= high):
                raise RuntimeError("Coinbase OHLC ordering is invalid")
            timestamp_value = pd.Timestamp(timestamp, unit="s", tz="UTC")
            if timestamp_value < PRICE_FIRST or timestamp_value > LAST_HOUR:
                excluded_outside_global += 1
                continue
            prior = by_timestamp.get(timestamp)
            if prior is not None:
                if prior != values:
                    raise RuntimeError("Coinbase duplicate timestamp has conflicting candle values")
                duplicate_identical += 1
            else:
                by_timestamp[timestamp] = values
    if not by_timestamp:
        raise RuntimeError("Coinbase source contains no in-range rows")
    records = [
        (pd.Timestamp(timestamp, unit="s", tz="UTC"), *values)
        for timestamp, values in sorted(by_timestamp.items())
    ]
    frame = pd.DataFrame(
        records,
        columns=["timestamp", "low", "high", "open", "close", "volume"],
    )
    expected = pd.date_range(PRICE_FIRST, LAST_HOUR, freq="h", tz="UTC")
    actual = pd.DatetimeIndex(frame["timestamp"])
    missing = expected.difference(actual)
    extra = actual.difference(expected)
    metadata = {
        "rows": len(frame),
        "first_hour": iso_z(actual[0]),
        "last_hour": iso_z(actual[-1]),
        "expected_rows": len(expected),
        "missing_hour_count": len(missing),
        "extra_hour_count": len(extra),
        "duplicate_identical_count": duplicate_identical,
        "excluded_outside_global_count": excluded_outside_global,
        "all_ohlc_positive_finite_volume_nonnegative_and_ohlc_ordered": True,
        "timestamp_digest": canonical_digest([iso_z(value) for value in actual]),
    }
    return frame, metadata


def source_identity(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": manifest["schema_version"],
        "providers": manifest["providers"],
        "fixed_range": manifest["fixed_range"],
        "deribit_pages": [
            {
                key: page[key]
                for key in (
                    "page_index",
                    "request_url",
                    "raw_sha256",
                    "raw_bytes",
                    "acquired_at_utc",
                    "acquisition_sidecar_sha256",
                    "checkpoint_sha256",
                    "checkpoint_canonical_digest",
                    "returned_rows",
                    "continuation",
                )
            }
            for page in manifest["deribit_pages"]
        ],
        "coinbase_pages": [
            {
                key: page[key]
                for key in (
                    "page_index",
                    "request_url",
                    "raw_sha256",
                    "raw_bytes",
                    "acquired_at_utc",
                    "acquisition_sidecar_sha256",
                    "checkpoint_sha256",
                    "checkpoint_canonical_digest",
                    "returned_rows",
                )
            }
            for page in manifest["coinbase_pages"]
        ],
        "data": manifest["data"],
    }


def command_fetch() -> None:
    checkpoint = assert_checkpoint()
    if MANIFEST_PATH.exists():
        raise RuntimeError("source manifest already exists; refusing evidence overwrite")
    if pd.Timestamp.now(tz="UTC") < pd.Timestamp(checkpoint["data"]["fetch_not_before"]):
        raise RuntimeError("frozen final hour is not yet conservatively available")
    deribit_pages = fetch_deribit_pages(checkpoint)
    coinbase_pages = fetch_coinbase_pages(checkpoint)
    _dvol, dvol_metadata = parse_deribit_pages(deribit_pages)
    _price, price_metadata = parse_coinbase_pages(coinbase_pages)
    manifest = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "providers": {
            "dvol": "Deribit production public/get_volatility_index_data",
            "price": "Coinbase Exchange BTC-USD product candles",
        },
        "fixed_range": {
            "dvol_first_hour": iso_z(DVOL_FIRST),
            "price_first_hour": iso_z(PRICE_FIRST),
            "last_hour": iso_z(LAST_HOUR),
        },
        "deribit_pages": deribit_pages,
        "coinbase_pages": coinbase_pages,
        "data": {"dvol": dvol_metadata, "price": price_metadata},
        "vintage_semantics": "CURRENT_VINTAGE_SEQUENTIAL_REPLAY",
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "product_effects": "NONE",
    }
    manifest["source_identity_digest"] = canonical_digest(source_identity(manifest))
    write_json(MANIFEST_PATH, manifest)
    written = read_json(MANIFEST_PATH)
    print(json.dumps({
        "deribit_pages": len(deribit_pages),
        "coinbase_pages": len(coinbase_pages),
        "dvol_rows": dvol_metadata["rows"],
        "price_rows": price_metadata["rows"],
        "canonical_digest": written["canonical_digest"],
    }))


def verify_manifest() -> tuple[dict[str, Any], pd.DataFrame, pd.DataFrame]:
    checkpoint = assert_checkpoint()
    manifest = read_json(MANIFEST_PATH)
    verify_self_digest(manifest, "source manifest")
    if manifest.get("checkpoint_sha256") != sha256_path(CHECKPOINT_PATH):
        raise RuntimeError("manifest checkpoint SHA mismatch")
    if manifest.get("checkpoint_canonical_digest") != checkpoint["canonical_digest"]:
        raise RuntimeError("manifest checkpoint digest mismatch")
    dvol, dvol_metadata = parse_deribit_pages(manifest["deribit_pages"])
    price, price_metadata = parse_coinbase_pages(manifest["coinbase_pages"])
    if manifest.get("data") != {"dvol": dvol_metadata, "price": price_metadata}:
        raise RuntimeError("manifest structural metadata mismatch")
    if manifest.get("source_identity_digest") != canonical_digest(source_identity(manifest)):
        raise RuntimeError("source identity digest mismatch")
    return manifest, dvol, price


def origin_structure_from_dates() -> dict[str, Any]:
    first_feature = DVOL_FIRST.normalize() + pd.Timedelta(days=29)
    last_feature = LAST_HOUR.normalize() - pd.Timedelta(days=TARGET_LAST_OFFSET_DAYS)
    feature_dates = pd.date_range(first_feature, last_feature, freq="D", tz="UTC")
    origins: list[pd.Timestamp] = []
    for feature_day in feature_dates:
        origin = feature_day + pd.Timedelta(days=1)
        if origin.dayofweek != 0:
            continue
        last_mature_feature = origin - pd.Timedelta(days=TARGET_LAST_OFFSET_DAYS + 1)
        mature_rows = int((last_mature_feature - first_feature) / pd.Timedelta(days=1)) + 1
        if mature_rows >= TRAINING_ROWS:
            origins.append(origin)
    if not origins:
        raise RuntimeError("date structure produces no eligible origins")
    origin_strings = [value.date().isoformat() for value in origins]
    third_indices = np.array_split(np.arange(len(origins)), 3)
    thirds = {
        f"third_{index + 1}": {
            "origins": len(indices),
            "first_origin": origin_strings[int(indices[0])],
            "last_origin": origin_strings[int(indices[-1])],
        }
        for index, indices in enumerate(third_indices)
    }
    complete_years: list[str] = []
    first_origin = origins[0]
    last_origin = origins[-1]
    for year in range(first_origin.year, last_origin.year + 1):
        expected = pd.date_range(f"{year}-01-01", f"{year}-12-31", freq="W-MON", tz="UTC")
        if len(expected) and expected[0] >= first_origin and expected[-1] <= last_origin:
            observed = [origin for origin in origins if origin.year == year]
            if observed == list(expected):
                complete_years.append(str(year))
    return {
        "first_feature_date": first_feature.date().isoformat(),
        "last_feature_date_with_complete_target": last_feature.date().isoformat(),
        "eligible_weekly_origin_count": len(origins),
        "first_origin": origin_strings[0],
        "last_origin": origin_strings[-1],
        "origin_dates_digest": canonical_digest(origin_strings),
        "chronological_thirds": thirds,
        "complete_calendar_years": complete_years,
    }


def command_preflight() -> None:
    if PREFLIGHT_PATH.exists():
        raise RuntimeError("preflight already exists; refusing overwrite")
    checkpoint = assert_checkpoint()
    manifest, _dvol, _price = verify_manifest()
    dvol_quality = manifest["data"]["dvol"]
    price_quality = manifest["data"]["price"]
    origin_structure = origin_structure_from_dates()
    gate = checkpoint["gate"]
    structural_checks = {
        "dvol_exact_hour_grid": (
            dvol_quality["missing_hour_count"] == 0
            and dvol_quality["extra_hour_count"] == 0
            and dvol_quality["rows"] == dvol_quality["expected_rows"]
        ),
        "price_exact_hour_grid": (
            price_quality["missing_hour_count"] == 0
            and price_quality["extra_hour_count"] == 0
            and price_quality["rows"] == price_quality["expected_rows"]
        ),
        "enough_weekly_origins_by_dates_only": (
            origin_structure["eligible_weekly_origin_count"] >= gate["min_paired_origins"]
        ),
        "enough_origins_in_each_third_by_dates_only": all(
            item["origins"] >= gate["min_origins_per_chronological_third"]
            for item in origin_structure["chronological_thirds"].values()
        ),
        "enough_complete_delete_years_by_dates_only": (
            len(origin_structure["complete_calendar_years"]) >= gate["min_complete_delete_years"]
        ),
    }
    quality_status = "PASS" if all(structural_checks.values()) else "INSUFFICIENT_EVIDENCE_STOP"
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "question_id": QUESTION_ID,
        "quality_status": quality_status,
        "structural_checks": structural_checks,
        "dvol_structure": dvol_quality,
        "price_structure": price_quality,
        "origin_structure": origin_structure,
        "forbidden_computations_confirmed_absent": [
            "hourly_log_returns",
            "daily_realized_variance",
            "future_variance_target",
            "model_forecast",
            "forecast_loss",
        ],
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "product_effects": "NONE",
    }
    write_json(PREFLIGHT_PATH, payload)
    written = read_json(PREFLIGHT_PATH)
    print(json.dumps({
        "quality_status": quality_status,
        "eligible_weekly_origins": origin_structure["eligible_weekly_origin_count"],
        "complete_years": origin_structure["complete_calendar_years"],
        "canonical_digest": written["canonical_digest"],
    }))


def command_lock() -> None:
    if LOCK_PATH.exists():
        raise RuntimeError("pre-result lock already exists; refusing overwrite")
    existing_outcomes = [str(path) for path in OUTCOME_ARTIFACTS if path.exists()]
    if existing_outcomes:
        raise RuntimeError(f"outcome artifacts exist before lock: {existing_outcomes}")
    checkpoint = assert_checkpoint()
    manifest, _dvol, _price = verify_manifest()
    preflight = read_json(PREFLIGHT_PATH)
    verify_self_digest(preflight, "preflight")
    if preflight.get("quality_status") != "PASS":
        raise RuntimeError("preflight did not pass; analysis is forbidden")
    semantic_hashes = {name: sha256_path(HERE / name) for name in SEMANTIC_FILES}
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "question_id": QUESTION_ID,
        "lock_rule": "FROZEN_BEFORE_HOURLY_RETURN_OR_TARGET_OR_LOSS_COMPUTATION",
        "semantic_file_sha256": semantic_hashes,
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "environment": environment_identity(),
        "outcomes_computed_before_lock": False,
        "product_effects": "NONE",
    }
    write_json(LOCK_PATH, payload)
    lock = read_json(LOCK_PATH)
    print(json.dumps({"status": "LOCKED", "canonical_digest": lock["canonical_digest"]}))


def verify_lock() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    checkpoint = assert_checkpoint()
    manifest, _dvol, _price = verify_manifest()
    preflight = read_json(PREFLIGHT_PATH)
    lock = read_json(LOCK_PATH)
    verify_self_digest(preflight, "preflight")
    verify_self_digest(lock, "pre-result lock")
    if preflight.get("quality_status") != "PASS":
        raise RuntimeError("preflight quality status is not PASS")
    expected = {
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock identity mismatch for {key}")
    if lock.get("semantic_file_sha256") != {
        name: sha256_path(HERE / name) for name in SEMANTIC_FILES
    }:
        raise RuntimeError("a frozen semantic file changed after lock")
    if lock.get("environment") != environment_identity():
        raise RuntimeError("runtime environment changed after lock")
    return lock, manifest, preflight


def future_variance_targets(raw_values: np.ndarray) -> np.ndarray:
    cumulative = np.concatenate(([0.0], np.cumsum(raw_values)))
    targets = np.full(len(raw_values), np.nan, dtype=float)
    for position in range(len(raw_values) - TARGET_LAST_OFFSET_DAYS):
        targets[position] = (365.0 / TARGET_DAYS) * (
            cumulative[position + TARGET_LAST_OFFSET_DAYS + 1]
            - cumulative[position + TARGET_FIRST_OFFSET_DAYS]
        )
    return targets


def build_daily_frame(dvol: pd.DataFrame, price: pd.DataFrame) -> pd.DataFrame:
    prices = price.sort_values("timestamp").reset_index(drop=True).copy()
    log_close = np.log(prices["close"].to_numpy(dtype=float))
    returns = np.empty(len(prices), dtype=float)
    returns[0] = np.nan
    returns[1:] = np.diff(log_close)
    prices["hourly_return"] = returns
    prices["raw_variance"] = np.square(returns)
    in_study = prices[prices["timestamp"] >= DVOL_FIRST].copy()
    in_study["date"] = in_study["timestamp"].dt.normalize()
    counts = in_study.groupby("date", sort=True)["timestamp"].count()
    if not (counts == 24).all():
        raise RuntimeError("daily realized variance does not have exactly 24 hourly returns")
    daily_raw = in_study.groupby("date", sort=True)["raw_variance"].sum()
    if daily_raw.isna().any() or (daily_raw <= 0.0).any():
        raise RuntimeError("daily raw realized variance is invalid")

    dvol_23 = dvol[dvol["timestamp"].dt.hour == 23].copy()
    dvol_23["date"] = dvol_23["timestamp"].dt.normalize()
    if dvol_23["date"].duplicated().any():
        raise RuntimeError("multiple 23:00 DVOL values in a UTC day")
    dvol_daily = dvol_23.set_index("date")["close"].sort_index()
    if not daily_raw.index.equals(dvol_daily.index):
        raise RuntimeError("daily price and DVOL calendars differ")

    frame = pd.DataFrame(index=daily_raw.index)
    frame.index.name = "date"
    frame["raw_variance"] = daily_raw.to_numpy(dtype=float)
    frame["rv_1d"] = 365.0 * frame["raw_variance"]
    frame["rv_7d"] = (365.0 / 7.0) * frame["raw_variance"].rolling(7).sum()
    frame["rv_30d"] = (365.0 / 30.0) * frame["raw_variance"].rolling(30).sum()
    frame["dvol_raw_close"] = dvol_daily.to_numpy(dtype=float)
    raw_values = frame["raw_variance"].to_numpy(dtype=float)
    frame["target_variance"] = future_variance_targets(raw_values)
    frame["target_end"] = frame.index + pd.Timedelta(days=TARGET_LAST_OFFSET_DAYS)
    frame["log_rv_1d"] = np.log(frame["rv_1d"])
    frame["log_rv_7d"] = np.log(frame["rv_7d"])
    frame["log_rv_30d"] = np.log(frame["rv_30d"])
    frame["dvol_log_variance"] = 2.0 * np.log(frame["dvol_raw_close"])
    frame["log_target"] = np.log(frame["target_variance"])
    required = [
        "log_rv_1d",
        "log_rv_7d",
        "log_rv_30d",
        "dvol_log_variance",
        "log_target",
    ]
    usable = frame.dropna(subset=required).copy()
    values = usable[required].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise RuntimeError("feature or target matrix contains non-finite values")
    return usable


def fit_ols(
    train_x: np.ndarray,
    train_y: np.ndarray,
    origin_x: np.ndarray,
) -> tuple[float, list[float]]:
    medians = np.median(train_x, axis=0)
    q75 = np.quantile(train_x, 0.75, axis=0, method="linear")
    q25 = np.quantile(train_x, 0.25, axis=0, method="linear")
    iqrs = q75 - q25
    if not np.isfinite(iqrs).all() or np.any(iqrs <= 0.0):
        raise RuntimeError("training feature IQR is nonpositive or non-finite")
    scaled = (train_x - medians) / iqrs
    scaled_origin = (origin_x - medians) / iqrs
    design = np.column_stack([np.ones(len(train_y)), scaled])
    if np.linalg.matrix_rank(design) != design.shape[1]:
        raise RuntimeError("OLS design matrix is rank deficient")
    coefficients, _residuals, rank, _singular = np.linalg.lstsq(design, train_y, rcond=None)
    if rank != design.shape[1]:
        raise RuntimeError("OLS solver returned a rank-deficient fit")
    prediction = float(np.r_[1.0, scaled_origin] @ coefficients)
    if not math.isfinite(prediction):
        raise RuntimeError("OLS log-variance forecast is non-finite")
    return prediction, [rounded(value) for value in coefficients]


def qlike(actual: np.ndarray, forecast: np.ndarray) -> np.ndarray:
    if np.any(actual <= 0.0) or np.any(forecast <= 0.0):
        raise RuntimeError("QLIKE requires positive actuals and forecasts")
    ratio = actual / forecast
    return ratio - np.log(ratio) - 1.0


def forecast_origins(frame: pd.DataFrame, preflight: dict[str, Any]) -> list[dict[str, Any]]:
    start = pd.Timestamp(preflight["origin_structure"]["first_origin"], tz="UTC")
    end = pd.Timestamp(preflight["origin_structure"]["last_origin"], tz="UTC")
    origins = pd.date_range(start, end, freq="W-MON", tz="UTC")
    forecasts: list[dict[str, Any]] = []
    all_feature_columns = list(MODEL_COLUMNS["HAR_RV_DVOL"])
    for origin in origins:
        feature_day = origin - pd.Timedelta(days=1)
        if feature_day not in frame.index:
            raise RuntimeError(f"origin feature day is absent: {feature_day}")
        mature = frame[frame["target_end"] < origin]
        if len(mature) < TRAINING_ROWS:
            raise RuntimeError(f"origin unexpectedly lacks training rows: {origin}")
        train = mature.iloc[-TRAINING_ROWS:]
        expected_dates = pd.date_range(train.index[0], train.index[-1], freq="D", tz="UTC")
        if not train.index.equals(expected_dates) or len(expected_dates) != TRAINING_ROWS:
            raise RuntimeError("training window is not 730 consecutive calendar days")
        train_y = train["log_target"].to_numpy(dtype=float)
        origin_row = frame.loc[feature_day]
        predictions_log = {"LOG_HISTORY": float(np.mean(train_y))}
        coefficients: dict[str, list[float]] = {"LOG_HISTORY": []}
        for model, columns in MODEL_COLUMNS.items():
            predicted, model_coefficients = fit_ols(
                train.loc[:, list(columns)].to_numpy(dtype=float),
                train_y,
                origin_row.loc[list(columns)].to_numpy(dtype=float),
            )
            predictions_log[model] = predicted
            coefficients[model] = model_coefficients
        predictions = {name: math.exp(value) for name, value in predictions_log.items()}
        if any(not math.isfinite(value) or value <= 0.0 for value in predictions.values()):
            raise RuntimeError("variance back-transform is invalid")
        actual = float(origin_row["target_variance"])
        if not math.isfinite(actual) or actual <= 0.0:
            raise RuntimeError("origin target variance is invalid")
        forecasts.append({
            "origin": origin.date().isoformat(),
            "decision_time": f"{origin.date().isoformat()}T00:05:00Z",
            "feature_date": feature_day.date().isoformat(),
            "target_end": pd.Timestamp(origin_row["target_end"]).date().isoformat(),
            "train_first_feature_date": train.index[0].date().isoformat(),
            "train_last_feature_date": train.index[-1].date().isoformat(),
            "train_last_label_end": pd.Timestamp(train.iloc[-1]["target_end"]).date().isoformat(),
            "training_rows": TRAINING_ROWS,
            "actual_variance": rounded(actual),
            "actual_log_variance": rounded(float(origin_row["log_target"])),
            "predictions": {name: rounded(value) for name, value in predictions.items()},
            "predictions_log": {name: rounded(value) for name, value in predictions_log.items()},
            "coefficients_scaled_with_intercept": coefficients,
            "feature_columns": all_feature_columns,
        })
    expected_count = preflight["origin_structure"]["eligible_weekly_origin_count"]
    if len(forecasts) != expected_count:
        raise RuntimeError("numeric forecast origin count differs from preflight")
    if canonical_digest([item["origin"] for item in forecasts]) != preflight["origin_structure"]["origin_dates_digest"]:
        raise RuntimeError("numeric forecast origin dates differ from preflight")
    return forecasts


def skill(candidate: np.ndarray, baseline: np.ndarray) -> float:
    baseline_mean = float(np.mean(baseline))
    if not math.isfinite(baseline_mean) or baseline_mean <= 0.0:
        raise RuntimeError("baseline loss mean is not positive and finite")
    return float(1.0 - float(np.mean(candidate)) / baseline_mean)


def bootstrap_skill(candidate: np.ndarray, baseline: np.ndarray, block: int) -> dict[str, Any]:
    n = len(candidate)
    starts = np.arange(0, n - block + 1)
    blocks_needed = int(math.ceil(n / block))
    if len(starts) <= 0:
        raise RuntimeError("too few origins for frozen bootstrap block")
    rng = np.random.default_rng(BOOTSTRAP_SEED + block)
    samples = np.empty(BOOTSTRAP_DRAWS, dtype=float)
    for draw in range(BOOTSTRAP_DRAWS):
        selected_starts = rng.choice(starts, size=blocks_needed, replace=True)
        indices = np.concatenate(
            [np.arange(start, start + block) for start in selected_starts]
        )[:n]
        samples[draw] = 1.0 - (
            float(np.mean(candidate[indices])) / float(np.mean(baseline[indices]))
        )
    return {
        "type": "paired_noncircular_moving_block",
        "block_length_weekly_origins": block,
        "draws": BOOTSTRAP_DRAWS,
        "seed": BOOTSTRAP_SEED + block,
        "skill_q05": float(np.quantile(samples, 0.05, method="linear")),
        "skill_median": float(np.quantile(samples, 0.50, method="linear")),
        "skill_q95": float(np.quantile(samples, 0.95, method="linear")),
        "probability_skill_positive": float(np.mean(samples > 0.0)),
    }


def calculate_metrics(forecasts: list[dict[str, Any]], preflight: dict[str, Any]) -> dict[str, Any]:
    model_names = ["LOG_HISTORY", *MODEL_COLUMNS.keys()]
    actual = np.asarray([item["actual_variance"] for item in forecasts], dtype=float)
    actual_log = np.log(actual)
    predicted = {
        model: np.asarray([item["predictions"][model] for item in forecasts], dtype=float)
        for model in model_names
    }
    qlike_losses = {model: qlike(actual, values) for model, values in predicted.items()}
    log_mse_losses = {
        model: np.square(actual_log - np.log(values))
        for model, values in predicted.items()
    }
    candidate_q = qlike_losses["HAR_RV_DVOL"]
    baseline_q = qlike_losses["HAR_RV"]
    candidate_mse = log_mse_losses["HAR_RV_DVOL"]
    baseline_mse = log_mse_losses["HAR_RV"]
    overall = {
        model: {
            "mean_qlike": rounded(float(np.mean(qlike_losses[model]))),
            "mean_log_mse": rounded(float(np.mean(log_mse_losses[model]))),
            "qlike_skill_vs_har_rv": 0.0 if model == "HAR_RV" else skill(qlike_losses[model], baseline_q),
            "log_mse_skill_vs_har_rv": 0.0 if model == "HAR_RV" else skill(log_mse_losses[model], baseline_mse),
        }
        for model in model_names
    }
    third_indices = np.array_split(np.arange(len(forecasts)), 3)
    thirds = {
        f"third_{index + 1}": {
            "origins": len(indices),
            "first_origin": forecasts[int(indices[0])]["origin"],
            "last_origin": forecasts[int(indices[-1])]["origin"],
            "qlike_skill_vs_har_rv": skill(candidate_q[indices], baseline_q[indices]),
        }
        for index, indices in enumerate(third_indices)
    }
    years = np.asarray([item["origin"][:4] for item in forecasts])
    complete_years = preflight["origin_structure"]["complete_calendar_years"]
    delete_year = {
        year: skill(candidate_q[years != year], baseline_q[years != year])
        for year in complete_years
    }
    dvol_coefficients = np.asarray(
        [item["coefficients_scaled_with_intercept"]["HAR_RV_DVOL"][-1] for item in forecasts],
        dtype=float,
    )
    return {
        "paired_origins": len(forecasts),
        "first_origin": forecasts[0]["origin"],
        "last_origin": forecasts[-1]["origin"],
        "overall": overall,
        "primary_qlike_skill_vs_har_rv": skill(candidate_q, baseline_q),
        "auxiliary_log_mse_skill_vs_har_rv": skill(candidate_mse, baseline_mse),
        "candidate_qlike_skill_vs_dvol_only": skill(candidate_q, qlike_losses["DVOL_ONLY"]),
        "candidate_qlike_skill_vs_log_history": skill(candidate_q, qlike_losses["LOG_HISTORY"]),
        "chronological_thirds": thirds,
        "bootstrap": {
            str(block): bootstrap_skill(candidate_q, baseline_q, block)
            for block in BOOTSTRAP_BLOCKS
        },
        "complete_calendar_years": complete_years,
        "delete_complete_year_skills": delete_year,
        "worst_delete_year_skill": min(delete_year.values()) if delete_year else None,
        "candidate_dvol_scaled_coefficient_diagnostic": {
            "median": rounded(float(np.median(dvol_coefficients))),
            "mean": rounded(float(np.mean(dvol_coefficients))),
            "positive_share": rounded(float(np.mean(dvol_coefficients > 0.0))),
            "minimum": rounded(float(np.min(dvol_coefficients))),
            "maximum": rounded(float(np.max(dvol_coefficients))),
            "not_a_gate": True,
        },
    }


def common_result_identity(
    checkpoint: dict[str, Any],
    lock: dict[str, Any],
    manifest: dict[str, Any],
    preflight: dict[str, Any],
) -> dict[str, Any]:
    return {
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "pre_result_lock_sha256": sha256_path(LOCK_PATH),
        "pre_result_lock_canonical_digest": lock["canonical_digest"],
    }


def calculate_result() -> dict[str, Any]:
    checkpoint = assert_checkpoint()
    lock, manifest, preflight = verify_lock()
    _verified_manifest, dvol, price = verify_manifest()
    frame = build_daily_frame(dvol, price)
    forecasts = forecast_origins(frame, preflight)
    metrics = calculate_metrics(forecasts, preflight)
    return {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "research_kind": "PREDICTIVE",
        "question_id": QUESTION_ID,
        **common_result_identity(checkpoint, lock, manifest, preflight),
        "configuration": {
            "decision_time": "MONDAY_00_05_UTC",
            "feature_day": "PRECEDING_SUNDAY",
            "training_rows": TRAINING_ROWS,
            "target_days": TARGET_DAYS,
            "target": "ANNUALIZED_30_COMPLETE_UTC_DAYS_BEGINNING_DAY_AFTER_MONDAY_ORIGIN",
            "training_maturity": "TARGET_END_DATE_STRICTLY_BEFORE_ORIGIN_DATE",
            "models": {"LOG_HISTORY": [], **{key: list(value) for key, value in MODEL_COLUMNS.items()}},
            "solver": "NUMPY_LINALG_LSTSQ_WITH_INTERCEPT",
            "scaling": "PER_ORIGIN_TRAINING_MEDIAN_IQR_FAIL_IF_NONPOSITIVE",
            "back_transform": "DIRECT_EXP_NO_SMEARING_NO_CLIPPING",
        },
        "origin_structure": preflight["origin_structure"],
        "forecast_digest": canonical_digest(forecasts),
        "forecasts": forecasts,
        "metrics": metrics,
        "interpretation_scope": "incremental next-30-day BTC realized-variance prediction only",
        "product_effects": "NONE",
    }


def command_analyze(output_path: Path) -> None:
    if output_path.exists():
        raise RuntimeError(f"result already exists; refusing overwrite: {output_path.name}")
    payload = calculate_result()
    write_json(output_path, payload)
    written = read_json(output_path)
    print(json.dumps({
        "output": output_path.name,
        "paired_origins": written["metrics"]["paired_origins"],
        "primary_qlike_skill": written["metrics"]["primary_qlike_skill_vs_har_rv"],
        "canonical_digest": written["canonical_digest"],
    }))


def command_qualify() -> None:
    if GATE_PATH.exists():
        raise RuntimeError("gate already exists; refusing evidence overwrite")
    checkpoint = assert_checkpoint()
    lock, manifest, preflight = verify_lock()
    result = read_json(RESULT_PATH)
    replay = read_json(REPLAY_PATH)
    verify_self_digest(result, "development result")
    verify_self_digest(replay, "development replay")
    expected_identity = common_result_identity(checkpoint, lock, manifest, preflight)
    for label, artifact in (("result", result), ("replay", replay)):
        for key, expected in expected_identity.items():
            if artifact.get(key) != expected:
                raise RuntimeError(f"{label} identity mismatch for {key}")
    metrics = result["metrics"]
    gate_config = checkpoint["gate"]
    main_replay_equal = (
        result["canonical_digest"] == replay["canonical_digest"]
        and result["forecast_digest"] == replay["forecast_digest"]
        and result["metrics"] == replay["metrics"]
    )
    third_values = list(metrics["chronological_thirds"].values())
    bootstrap_q05 = [
        metrics["bootstrap"][str(block)]["skill_q05"] for block in BOOTSTRAP_BLOCKS
    ]
    checks = {
        "identity_and_structural_quality": preflight["quality_status"] == "PASS",
        "main_replay_canonical_digest_equal": main_replay_equal,
        "minimum_paired_origins": metrics["paired_origins"] >= gate_config["min_paired_origins"],
        "minimum_origins_per_chronological_third": all(
            item["origins"] >= gate_config["min_origins_per_chronological_third"]
            for item in third_values
        ),
        "minimum_primary_qlike_skill": (
            metrics["primary_qlike_skill_vs_har_rv"] >= gate_config["min_primary_qlike_skill"]
        ),
        "log_mse_skill_strictly_positive": metrics["auxiliary_log_mse_skill_vs_har_rv"] > 0.0,
        "candidate_beats_dvol_only_qlike": metrics["candidate_qlike_skill_vs_dvol_only"] > 0.0,
        "candidate_beats_log_history_qlike": metrics["candidate_qlike_skill_vs_log_history"] > 0.0,
        "all_chronological_third_skills_strictly_positive": all(
            item["qlike_skill_vs_har_rv"] > 0.0 for item in third_values
        ),
        "all_bootstrap_skill_q05_strictly_positive": all(value > 0.0 for value in bootstrap_q05),
        "minimum_complete_delete_years": (
            len(metrics["complete_calendar_years"]) >= gate_config["min_complete_delete_years"]
        ),
        "minimum_delete_year_skill": (
            metrics["worst_delete_year_skill"] is not None
            and metrics["worst_delete_year_skill"] >= gate_config["min_delete_year_skill"]
        ),
    }
    passed = all(checks.values())
    status = (
        "SUPPORTS_WITHIN_SCOPE_FOR_NEXT_30D_VARIANCE_PREDICTION"
        if passed
        else "DOES_NOT_SUPPORT_STOP"
    )
    gate = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "status": status,
        "checks": checks,
        "failed_checks": [name for name, passed_check in checks.items() if not passed_check],
        "thresholds": gate_config,
        "primary_metrics": {
            "paired_origins": metrics["paired_origins"],
            "primary_qlike_skill_vs_har_rv": metrics["primary_qlike_skill_vs_har_rv"],
            "auxiliary_log_mse_skill_vs_har_rv": metrics["auxiliary_log_mse_skill_vs_har_rv"],
            "candidate_qlike_skill_vs_dvol_only": metrics["candidate_qlike_skill_vs_dvol_only"],
            "candidate_qlike_skill_vs_log_history": metrics["candidate_qlike_skill_vs_log_history"],
            "chronological_thirds": metrics["chronological_thirds"],
            "bootstrap_skill_q05": {
                str(block): metrics["bootstrap"][str(block)]["skill_q05"]
                for block in BOOTSTRAP_BLOCKS
            },
            "complete_calendar_years": metrics["complete_calendar_years"],
            "worst_delete_year_skill": metrics["worst_delete_year_skill"],
        },
        "input_sha256": sha256_path(RESULT_PATH),
        "input_canonical_digest": result["canonical_digest"],
        "replay_sha256": sha256_path(REPLAY_PATH),
        "replay_canonical_digest": replay["canonical_digest"],
        **expected_identity,
        "separate_strategy_research_may_be_proposed": passed,
        "demo_or_live_authorized": False,
        "product_effects": "NONE",
    }
    write_json(GATE_PATH, gate)
    written = read_json(GATE_PATH)
    print(json.dumps({
        "status": status,
        "failed_checks": written["failed_checks"],
        "canonical_digest": written["canonical_digest"],
    }))


def command_self_check() -> None:
    actual = np.asarray([0.2, 0.4, 0.8], dtype=float)
    if not np.allclose(qlike(actual, actual), 0.0):
        raise RuntimeError("QLIKE identity self-check failed")
    if np.any(qlike(actual, actual * 1.2) <= 0.0):
        raise RuntimeError("QLIKE positive-error self-check failed")

    x = np.arange(1.0, 101.0).reshape(-1, 1)
    y = 0.5 + 0.03 * x[:, 0]
    prediction, coefficients = fit_ols(x, y, np.asarray([101.0]))
    if not math.isclose(prediction, 0.5 + 0.03 * 101.0, rel_tol=1e-10, abs_tol=1e-10):
        raise RuntimeError("OLS self-check failed")
    if len(coefficients) != 2:
        raise RuntimeError("OLS coefficient shape self-check failed")

    daily_returns = np.log(np.asarray([2.0, 4.0, 8.0, 16.0])) - np.log(
        np.asarray([1.0, 2.0, 4.0, 8.0])
    )
    expected_raw = 4.0 * math.log(2.0) ** 2
    if not math.isclose(float(np.sum(np.square(daily_returns))), expected_raw):
        raise RuntimeError("realized-variance self-check failed")
    synthetic_daily_raw = np.arange(1.0, 50.0)
    synthetic_targets = future_variance_targets(synthetic_daily_raw)
    expected_target = (365.0 / 30.0) * float(np.sum(synthetic_daily_raw[2:32]))
    if not math.isclose(float(synthetic_targets[0]), expected_target):
        raise RuntimeError("future complete-day target alignment self-check failed")

    bootstrap = bootstrap_skill(np.full(40, 0.8), np.ones(40), 8)
    if bootstrap["skill_q05"] <= 0.0:
        raise RuntimeError("paired moving-block bootstrap self-check failed")
    structure = origin_structure_from_dates()
    if structure["eligible_weekly_origin_count"] < 150:
        raise RuntimeError("frozen date structure cannot meet minimum origins")
    print(json.dumps({
        "status": "PASS",
        "qlike_checked": True,
        "ols_checked": True,
        "realized_variance_checked": True,
        "future_complete_day_target_alignment_checked": True,
        "bootstrap_checked": True,
        "date_only_eligible_origins": structure["eligible_weekly_origin_count"],
        "date_only_complete_years": structure["complete_calendar_years"],
    }))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=(
            "self-check",
            "seal-checkpoint",
            "fetch",
            "preflight",
            "lock",
            "analyze",
            "replay",
            "qualify",
        ),
    )
    args = parser.parse_args()
    if args.command == "self-check":
        command_self_check()
    elif args.command == "seal-checkpoint":
        command_seal_checkpoint()
    elif args.command == "fetch":
        command_fetch()
    elif args.command == "preflight":
        command_preflight()
    elif args.command == "lock":
        command_lock()
    elif args.command == "analyze":
        command_analyze(RESULT_PATH)
    elif args.command == "replay":
        command_analyze(REPLAY_PATH)
    elif args.command == "qualify":
        command_qualify()


if __name__ == "__main__":
    main()
