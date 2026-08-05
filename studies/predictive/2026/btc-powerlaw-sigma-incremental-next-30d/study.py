from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import http.client
import json
import math
import os
import platform
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.linear_model import QuantileRegressor


HERE = Path(__file__).resolve().parent
CHECKPOINT_PATH = HERE / "checkpoint.json"
MANIFEST_PATH = HERE / "source_manifest.json"
PREFLIGHT_PATH = HERE / "preflight.json"
LOCK_PATH = HERE / "pre_result_lock.json"
RESULT_PATH = HERE / "development.json"
REPLAY_PATH = HERE / "development_replay.json"
GATE_PATH = HERE / "development_gate.json"

DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-powerlaw-sigma-incremental-next-30d/2026-07-23-v1"
RAW_PATH = DATA_ROOT / "coinmetrics-btc-priceusd-1d-2010-07-01-2026-07-21.json"
API_ROOT = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
REQUEST_PARAMS = {
    "assets": "btc",
    "metrics": "PriceUSD",
    "frequency": "1d",
    "start_time": "2010-07-01",
    "end_time": "2026-07-21",
    "page_size": "10000",
}
REQUEST_URL = API_ROOT + "?" + urllib.parse.urlencode(REQUEST_PARAMS)

GENESIS = pd.Timestamp("2009-01-03", tz="UTC")
SHIFTS = (-365, 0, 365)
SHIFT_COLUMNS = {-365: "sigma_minus_365", 0: "sigma_0", 365: "sigma_plus_365"}
FEATURE_COLUMNS = [
    "momentum_365",
    "rv_90",
    "log_price_level",
    "log_age_0",
    "sigma_minus_365",
    "sigma_0",
    "sigma_plus_365",
]
MODEL_COLUMNS = {
    "PRICE_STATE": (0, 1),
    "GENERIC_PRICE_TIME_STATE": (0, 1, 2, 3),
    "POWERLAW_SIGMA_STATE": (0, 1, 5),
    "POWERLAW_SIGMA_SHIFT_MINUS_365": (0, 1, 4),
    "POWERLAW_SIGMA_SHIFT_PLUS_365": (0, 1, 6),
}
QUANTILES = np.asarray([0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95], dtype=float)
TRAINING_ROWS = 1460
MIN_TREND_OBSERVATIONS = 730
BOOTSTRAP_DRAWS = 5000
BOOTSTRAP_BLOCKS = (3, 6, 12)
BOOTSTRAP_SEED = 1729
MAX_WORKERS = min(4, max(1, os.cpu_count() or 1))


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
        "scipy": scipy.__version__,
        "scikit_learn": sklearn.__version__,
    }


def assert_checkpoint() -> dict[str, Any]:
    checkpoint = read_json(CHECKPOINT_PATH)
    if checkpoint.get("canonical_digest") in {None, "PENDING"}:
        raise RuntimeError("checkpoint is not sealed")
    verify_self_digest(checkpoint, "checkpoint")
    if checkpoint.get("question_id") != "BTC_POWERLAW_SIGMA_INCREMENTAL_NEXT_30D_V1":
        raise RuntimeError("checkpoint question identity mismatch")
    if checkpoint["model"]["training_window_rows"] != TRAINING_ROWS:
        raise RuntimeError("training window drift")
    if checkpoint["model"]["quantiles"] != QUANTILES.tolist():
        raise RuntimeError("quantile grid drift")
    if checkpoint["factor"]["age_shifts_days"] != list(SHIFTS):
        raise RuntimeError("time-origin sensitivity grid drift")
    if checkpoint["factor"]["min_trend_observations"] != MIN_TREND_OBSERVATIONS:
        raise RuntimeError("recursive trend warm-up drift")
    if checkpoint["model"].get("alpha") != 0.0 or checkpoint["model"].get("fit_intercept") is not True:
        raise RuntimeError("quantile model intercept or regularization drift")
    bootstrap = checkpoint["evaluation"]["bootstrap"]
    if (
        bootstrap.get("block_length_origins") != list(BOOTSTRAP_BLOCKS)
        or bootstrap.get("repetitions") != BOOTSTRAP_DRAWS
        or bootstrap.get("base_seed") != BOOTSTRAP_SEED
    ):
        raise RuntimeError("bootstrap configuration drift")
    expected_data = {
        "asset": REQUEST_PARAMS["assets"],
        "metric": REQUEST_PARAMS["metrics"],
        "frequency": REQUEST_PARAMS["frequency"],
        "request_start": REQUEST_PARAMS["start_time"],
        "cutoff": REQUEST_PARAMS["end_time"],
    }
    for key, expected in expected_data.items():
        if checkpoint["data"].get(key) != expected:
            raise RuntimeError(f"source request configuration drift for {key}")
    return checkpoint


def fetch_url(url: str, attempts: int = 4) -> tuple[bytes, int, dict[str, str]]:
    request = urllib.request.Request(url, headers={"User-Agent": "Halpha-research/1.0"})
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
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
            time.sleep(0.75 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}: {last_error}")


def write_bytes_atomic(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_bytes(raw)
    partial.replace(path)


def parse_raw(raw: bytes) -> tuple[pd.DataFrame, dict[str, Any]]:
    payload = json.loads(raw)
    rows = payload.get("data")
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("Coin Metrics response contains no data rows")
    if payload.get("next_page_url") not in {None, ""}:
        raise RuntimeError("Coin Metrics response is paginated despite frozen page size")

    normalized: list[tuple[pd.Timestamp, float]] = []
    raw_timestamps: list[str] = []
    for row in rows:
        if not isinstance(row, dict) or "time" not in row or "PriceUSD" not in row:
            raise RuntimeError("Coin Metrics row lacks time or PriceUSD")
        timestamp_text = str(row["time"])
        timestamp = pd.Timestamp(timestamp_text)
        if timestamp.tzinfo is None:
            raise RuntimeError(f"naive source timestamp: {timestamp_text}")
        timestamp = timestamp.tz_convert("UTC")
        if any((timestamp.hour, timestamp.minute, timestamp.second, timestamp.microsecond, timestamp.nanosecond)):
            raise RuntimeError(f"source timestamp is not UTC midnight: {timestamp_text}")
        price = float(row["PriceUSD"])
        if not math.isfinite(price) or price <= 0:
            raise RuntimeError(f"invalid PriceUSD at {timestamp_text}")
        normalized.append((timestamp, price))
        raw_timestamps.append(timestamp_text)

    frame = pd.DataFrame(normalized, columns=["date", "price"]).sort_values("date").reset_index(drop=True)
    duplicate_count = int(frame["date"].duplicated().sum())
    if duplicate_count:
        raise RuntimeError(f"duplicate daily timestamps: {duplicate_count}")
    deltas = frame["date"].diff().dropna()
    gap_count = int((deltas != pd.Timedelta(days=1)).sum())
    if gap_count:
        raise RuntimeError(f"non-contiguous daily grid: {gap_count} gaps")
    if frame.iloc[-1]["date"] != pd.Timestamp("2026-07-21", tz="UTC"):
        raise RuntimeError(f"unexpected final date: {frame.iloc[-1]['date']}")

    metadata = {
        "rows": int(len(frame)),
        "first_date": frame.iloc[0]["date"].date().isoformat(),
        "last_date": frame.iloc[-1]["date"].date().isoformat(),
        "duplicates": duplicate_count,
        "daily_grid_gaps": gap_count,
        "all_prices_positive_finite": True,
        "all_timestamps_utc_midnight": True,
        "next_page_url": payload.get("next_page_url"),
        "raw_timestamp_digest": canonical_digest(raw_timestamps),
    }
    return frame, metadata


def source_identity(manifest: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": manifest["provider"],
        "request_url": manifest["request_url"],
        "raw_sha256": manifest["raw_sha256"],
        "raw_bytes": manifest["raw_bytes"],
        "data": manifest["data"],
    }


def command_fetch() -> None:
    checkpoint = assert_checkpoint()
    if MANIFEST_PATH.exists():
        raise RuntimeError("source manifest already exists; refusing evidence overwrite")
    if RAW_PATH.exists():
        raw = RAW_PATH.read_bytes()
        status = None
        response_headers: dict[str, str] = {}
        acquisition = "REUSED_PREEXISTING_EXACT_RAW_BYTES"
    else:
        raw, status, response_headers = fetch_url(REQUEST_URL)
        write_bytes_atomic(RAW_PATH, raw)
        acquisition = "DOWNLOADED"
    _frame, metadata = parse_raw(raw)
    manifest = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "provider": "Coin Metrics Community API",
        "metric": "PriceUSD",
        "asset": "btc",
        "frequency": "1d",
        "request_url": REQUEST_URL,
        "request_parameters": REQUEST_PARAMS,
        "http_status": status,
        "response_headers": response_headers,
        "acquisition": acquisition,
        "raw_path": str(RAW_PATH),
        "raw_sha256": sha256_bytes(raw),
        "raw_bytes": len(raw),
        "data": metadata,
        "vintage_semantics": "CURRENT_VINTAGE_SEQUENTIAL_REPLAY",
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "product_effects": "NONE",
    }
    manifest["source_identity_digest"] = canonical_digest(source_identity(manifest))
    write_json(MANIFEST_PATH, manifest)
    written = read_json(MANIFEST_PATH)
    print(json.dumps({
        "rows": metadata["rows"],
        "first_date": metadata["first_date"],
        "last_date": metadata["last_date"],
        "raw_sha256": manifest["raw_sha256"],
        "canonical_digest": written["canonical_digest"],
    }))


def verify_manifest() -> tuple[dict[str, Any], pd.DataFrame]:
    checkpoint = assert_checkpoint()
    manifest = read_json(MANIFEST_PATH)
    verify_self_digest(manifest, "source manifest")
    if manifest.get("checkpoint_sha256") != sha256_path(CHECKPOINT_PATH):
        raise RuntimeError("manifest checkpoint SHA-256 mismatch")
    if manifest.get("checkpoint_canonical_digest") != checkpoint["canonical_digest"]:
        raise RuntimeError("manifest checkpoint digest mismatch")
    raw = RAW_PATH.read_bytes()
    if manifest.get("raw_sha256") != sha256_bytes(raw) or manifest.get("raw_bytes") != len(raw):
        raise RuntimeError("raw source identity mismatch")
    frame, metadata = parse_raw(raw)
    if manifest.get("data") != metadata:
        raise RuntimeError("source manifest structural metadata mismatch")
    if manifest.get("source_identity_digest") != canonical_digest(source_identity(manifest)):
        raise RuntimeError("source identity digest mismatch")
    return manifest, frame


def recursive_sigma(dates: pd.Series, prices: np.ndarray, shift_days: int) -> np.ndarray:
    ages = ((dates - GENESIS).dt.days.to_numpy(dtype=float) + float(shift_days))
    if np.any(ages <= 0):
        raise RuntimeError(f"non-positive age for shift {shift_days}")
    x = np.log10(ages)
    y = np.log10(prices)
    n = np.arange(1, len(y) + 1, dtype=float)
    sx = np.cumsum(x)
    sy = np.cumsum(y)
    sxx = np.cumsum(x * x)
    sxy = np.cumsum(x * y)
    syy = np.cumsum(y * y)
    centered_xx = sxx - sx * sx / n
    centered_xy = sxy - sx * sy / n
    centered_yy = syy - sy * sy / n
    with np.errstate(divide="ignore", invalid="ignore"):
        slope = centered_xy / centered_xx
        intercept = (sy - slope * sx) / n
        residual = y - intercept - slope * x
        sse = centered_yy - slope * centered_xy
        residual_se = np.sqrt(sse / (n - 2.0))
        sigma = residual / residual_se
    mature = n >= MIN_TREND_OBSERVATIONS
    invalid = mature & (
        ~np.isfinite(centered_xx)
        | (centered_xx <= 0.0)
        | ~np.isfinite(sse)
        | (sse <= 0.0)
        | ~np.isfinite(residual_se)
        | (residual_se <= 0.0)
        | ~np.isfinite(sigma)
    )
    if np.any(invalid):
        position = int(np.flatnonzero(invalid)[0])
        raise RuntimeError(
            f"invalid mature recursive regression for shift {shift_days} at row {position}"
        )
    sigma[~mature] = np.nan
    return sigma


def build_feature_frame(source: pd.DataFrame, *, include_target: bool) -> pd.DataFrame:
    frame = source.copy()
    prices = frame["price"].to_numpy(dtype=float)
    log_price = np.log(prices)
    daily_returns = pd.Series(log_price).diff()
    frame["momentum_365"] = pd.Series(log_price).diff(365)
    frame["rv_90"] = np.sqrt((365.0 / 90.0) * daily_returns.pow(2).rolling(90).sum())
    frame["log_price_level"] = log_price
    frame["log_age_0"] = np.log((frame["date"] - GENESIS).dt.days.to_numpy(dtype=float))
    for shift in SHIFTS:
        frame[SHIFT_COLUMNS[shift]] = recursive_sigma(frame["date"], prices, shift)
    frame["label_end"] = frame["date"] + pd.Timedelta(days=30)
    if include_target:
        frame["target"] = pd.Series(log_price).shift(-30) - pd.Series(log_price)
    return frame


def eligible_origin_positions(frame: pd.DataFrame) -> tuple[list[int], dict[str, Any]]:
    joint_complete = frame[FEATURE_COLUMNS].notna().all(axis=1)
    target_structurally_available = frame["label_end"] <= frame.iloc[-1]["date"]
    joint_complete &= target_structurally_available
    if "target" in frame:
        target_numeric_available = frame["target"].notna()
        if not bool((target_numeric_available == target_structurally_available).all()):
            raise RuntimeError("numeric target availability differs from structural date rule")
        joint_complete &= target_numeric_available
    positions: list[int] = []
    training_counts: list[int] = []
    selected_windows_consecutive: list[bool] = []
    month_end_candidates = 0
    mature_target_candidates = 0
    for position, row in frame.iterrows():
        if not bool(row["date"].is_month_end):
            continue
        month_end_candidates += 1
        if not bool(joint_complete.iloc[position]):
            continue
        mature_target_candidates += 1
        mature = joint_complete & (frame["label_end"] < row["date"])
        mature_positions = np.flatnonzero(mature.iloc[:position].to_numpy())
        count = int(len(mature_positions))
        if count >= TRAINING_ROWS:
            positions.append(int(position))
            training_counts.append(count)
            selected = mature_positions[-TRAINING_ROWS:]
            selected_windows_consecutive.append(bool(np.all(np.diff(selected) == 1)))
    diagnostics = {
        "month_end_candidates": month_end_candidates,
        "joint_complete_month_ends_with_mature_target": mature_target_candidates,
        "eligible_origins": len(positions),
        "first_eligible_origin": frame.iloc[positions[0]]["date"].date().isoformat() if positions else None,
        "last_eligible_origin": frame.iloc[positions[-1]]["date"].date().isoformat() if positions else None,
        "minimum_available_mature_training_rows": min(training_counts) if training_counts else 0,
        "maximum_available_mature_training_rows": max(training_counts) if training_counts else 0,
        "all_selected_training_windows_are_consecutive_calendar_days": (
            bool(all(selected_windows_consecutive)) if selected_windows_consecutive else False
        ),
    }
    return positions, diagnostics


def preflight_payload() -> tuple[dict[str, Any], pd.DataFrame, list[int], dict[str, Any]]:
    checkpoint = assert_checkpoint()
    manifest, source = verify_manifest()
    frame = build_feature_frame(source, include_target=False)
    positions, origin_diagnostics = eligible_origin_positions(frame)
    feature_availability = {
        column: {
            "finite_rows": int(np.isfinite(frame[column].to_numpy(dtype=float)).sum()),
            "first_finite_date": frame.loc[np.isfinite(frame[column]), "date"].iloc[0].date().isoformat(),
        }
        for column in FEATURE_COLUMNS
    }
    quality_checks = {
        "source_manifest_valid": True,
        "daily_grid_contiguous": manifest["data"]["daily_grid_gaps"] == 0,
        "no_duplicate_dates": manifest["data"]["duplicates"] == 0,
        "positive_finite_prices": manifest["data"]["all_prices_positive_finite"],
        "utc_midnight_timestamps": manifest["data"]["all_timestamps_utc_midnight"],
        "single_page_response": manifest["data"]["next_page_url"] in {None, ""},
        "cutoff_present": manifest["data"]["last_date"] == "2026-07-21",
        "minimum_origin_count_structurally_possible": len(positions) >= 96,
        "all_training_windows_consecutive_calendar_days": (
            origin_diagnostics["all_selected_training_windows_are_consecutive_calendar_days"]
        ),
    }
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "source_structure": manifest["data"],
        "feature_availability": feature_availability,
        "origin_structure": origin_diagnostics,
        "quality_checks": quality_checks,
        "quality_status": "PASS" if all(quality_checks.values()) else "FAIL",
        "prohibited_outcomes_in_preflight": [
            "prices", "returns", "model_coefficients", "predictions", "losses", "skills"
        ],
        "product_effects": "NONE",
    }
    return payload, frame, positions, manifest


def command_preflight() -> None:
    if PREFLIGHT_PATH.exists():
        raise RuntimeError("preflight already exists; refusing evidence overwrite")
    payload, _frame, _positions, _manifest = preflight_payload()
    write_json(PREFLIGHT_PATH, payload)
    written = read_json(PREFLIGHT_PATH)
    print(json.dumps({
        "quality_status": payload["quality_status"],
        "eligible_origins": payload["origin_structure"]["eligible_origins"],
        "first_eligible_origin": payload["origin_structure"]["first_eligible_origin"],
        "last_eligible_origin": payload["origin_structure"]["last_eligible_origin"],
        "canonical_digest": written["canonical_digest"],
    }))


def command_lock() -> None:
    checkpoint = assert_checkpoint()
    if LOCK_PATH.exists():
        raise RuntimeError("pre-result lock already exists; refusing overwrite")
    manifest, _source = verify_manifest()
    preflight = read_json(PREFLIGHT_PATH)
    verify_self_digest(preflight, "preflight")
    if preflight.get("quality_status") != "PASS":
        raise RuntimeError("cannot lock a failed structural preflight")
    if preflight.get("checkpoint_sha256") != sha256_path(CHECKPOINT_PATH):
        raise RuntimeError("preflight checkpoint identity mismatch")
    if preflight.get("study_sha256") != sha256_path(Path(__file__)):
        raise RuntimeError("study changed after preflight; rerun preflight before lock")
    if preflight.get("manifest_sha256") != sha256_path(MANIFEST_PATH):
        raise RuntimeError("manifest changed after preflight")
    frozen_docs = ["README.md", "preregistration.md", "sources.md"]
    lock = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "rule_state": "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION",
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "frozen_document_sha256": {name: sha256_path(HERE / name) for name in frozen_docs},
        "requirements_sha256": sha256_path(HERE.parents[3] / "requirements.txt"),
        "environment": environment_identity(),
        "result_files_absent": {
            "development": not RESULT_PATH.exists(),
            "replay": not REPLAY_PATH.exists(),
            "gate": not GATE_PATH.exists(),
        },
        "product_effects": "NONE",
    }
    if not all(lock["result_files_absent"].values()):
        raise RuntimeError("cannot create pre-result lock after result artifacts exist")
    write_json(LOCK_PATH, lock)
    print(json.dumps({"canonical_digest": read_json(LOCK_PATH)["canonical_digest"]}))


def verify_lock() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    checkpoint = assert_checkpoint()
    manifest, _source = verify_manifest()
    preflight = read_json(PREFLIGHT_PATH)
    lock = read_json(LOCK_PATH)
    verify_self_digest(preflight, "preflight")
    verify_self_digest(lock, "pre-result lock")
    expected = {
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "requirements_sha256": sha256_path(HERE.parents[3] / "requirements.txt"),
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock identity mismatch for {key}")
    for name, expected_sha in lock["frozen_document_sha256"].items():
        if sha256_path(HERE / name) != expected_sha:
            raise RuntimeError(f"frozen document changed after lock: {name}")
    if lock.get("rule_state") != "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION":
        raise RuntimeError("invalid pre-result lock state")
    if lock.get("environment") != environment_identity():
        raise RuntimeError(
            f"runtime environment differs from lock: locked={lock.get('environment')} "
            f"current={environment_identity()}"
        )
    return lock, manifest, preflight


def rounded(value: float) -> float:
    if not math.isfinite(float(value)):
        raise RuntimeError(f"non-finite numeric result: {value}")
    return float(round(float(value), 15))


def quantile_model_predictions(
    train_x: np.ndarray,
    train_y: np.ndarray,
    origin_x: np.ndarray,
) -> tuple[list[float], bool, int]:
    medians = np.median(train_x, axis=0)
    q25, q75 = np.quantile(train_x, [0.25, 0.75], axis=0, method="linear")
    scales = q75 - q25
    degenerate_iqr_features = int(np.sum(scales <= 0.0))
    scales = np.where(scales > 0.0, scales, 1.0)
    scaled_train = (train_x - medians) / scales
    scaled_origin = ((origin_x - medians) / scales).reshape(1, -1)
    raw_predictions: list[float] = []
    for tau in QUANTILES:
        model = QuantileRegressor(
            quantile=float(tau), alpha=0.0, fit_intercept=True, solver="highs"
        )
        model.fit(scaled_train, train_y)
        raw_predictions.append(rounded(model.predict(scaled_origin)[0]))
    crossing = any(
        raw_predictions[index] > raw_predictions[index + 1]
        for index in range(len(raw_predictions) - 1)
    )
    return [rounded(item) for item in sorted(raw_predictions)], crossing, degenerate_iqr_features


def forecast_origin(task: dict[str, Any]) -> dict[str, Any]:
    train_x = np.asarray(task["train_x"], dtype=float)
    train_y = np.asarray(task["train_y"], dtype=float)
    origin_x = np.asarray(task["origin_x"], dtype=float)
    unconditional = [rounded(item) for item in np.quantile(train_y, QUANTILES, method="linear")]
    predictions: dict[str, list[float]] = {"UNCONDITIONAL": unconditional}
    crossings: dict[str, bool] = {"UNCONDITIONAL": False}
    degenerate_iqr: dict[str, int] = {"UNCONDITIONAL": 0}
    for model_name, column_positions in MODEL_COLUMNS.items():
        columns = list(column_positions)
        predicted, crossing, degenerate_count = quantile_model_predictions(
            train_x[:, columns], train_y, origin_x[columns]
        )
        predictions[model_name] = predicted
        crossings[model_name] = crossing
        degenerate_iqr[model_name] = degenerate_count
    return {
        "origin": task["origin"],
        "forecast_available": task["forecast_available"],
        "target_log_return": rounded(task["target"]),
        "training_rows": int(len(train_y)),
        "last_mature_training_label_end": task["last_mature_training_label_end"],
        "predictions": predictions,
        "raw_quantile_crossing": crossings,
        "degenerate_training_iqr_features": degenerate_iqr,
    }


def build_forecast_tasks(frame: pd.DataFrame, positions: list[int]) -> list[dict[str, Any]]:
    joint_complete = frame[FEATURE_COLUMNS + ["target"]].notna().all(axis=1)
    tasks: list[dict[str, Any]] = []
    for position in positions:
        origin_date = frame.iloc[position]["date"]
        mature_positions = np.flatnonzero(
            (joint_complete & (frame["label_end"] < origin_date)).to_numpy()
        )
        mature_positions = mature_positions[mature_positions < position]
        selected = mature_positions[-TRAINING_ROWS:]
        if len(selected) != TRAINING_ROWS:
            raise RuntimeError(f"unexpected training count at {origin_date}")
        if not np.all(np.diff(selected) == 1):
            raise RuntimeError(f"training rows are not consecutive calendar days at {origin_date}")
        tasks.append({
            "origin": origin_date.date().isoformat(),
            "forecast_available": (origin_date + pd.Timedelta(days=1)).isoformat(),
            "train_x": frame.loc[selected, FEATURE_COLUMNS].to_numpy(dtype=float),
            "train_y": frame.loc[selected, "target"].to_numpy(dtype=float),
            "origin_x": frame.loc[position, FEATURE_COLUMNS].to_numpy(dtype=float),
            "target": float(frame.loc[position, "target"]),
            "last_mature_training_label_end": frame.loc[selected[-1], "label_end"].date().isoformat(),
        })
    return tasks


def pinball_losses(actual: np.ndarray, forecasts: np.ndarray) -> np.ndarray:
    errors = actual[:, None] - forecasts
    return np.maximum(QUANTILES * errors, (QUANTILES - 1.0) * errors)


def skill(candidate: np.ndarray, baseline: np.ndarray) -> float:
    baseline_mean = float(np.mean(baseline))
    if baseline_mean <= 0:
        raise RuntimeError("baseline pinball loss is not positive")
    return rounded(1.0 - float(np.mean(candidate)) / baseline_mean)


def bootstrap_skill(
    candidate_origin_loss: np.ndarray,
    baseline_origin_loss: np.ndarray,
    block_length: int,
) -> dict[str, Any]:
    n = len(candidate_origin_loss)
    if n < block_length:
        raise RuntimeError("too few origins for block bootstrap")
    starts = np.arange(0, n - block_length + 1)
    blocks_needed = int(math.ceil(n / block_length))
    rng = np.random.default_rng(BOOTSTRAP_SEED + block_length)
    samples = np.empty(BOOTSTRAP_DRAWS, dtype=float)
    for draw in range(BOOTSTRAP_DRAWS):
        chosen_starts = rng.choice(starts, size=blocks_needed, replace=True)
        indices = np.concatenate(
            [np.arange(start, start + block_length) for start in chosen_starts]
        )[:n]
        samples[draw] = 1.0 - (
            float(np.mean(candidate_origin_loss[indices]))
            / float(np.mean(baseline_origin_loss[indices]))
        )
    return {
        "method": "noncircular_moving_block",
        "block_length_origins": block_length,
        "draws": BOOTSTRAP_DRAWS,
        "seed": BOOTSTRAP_SEED + block_length,
        "skill_q05": rounded(np.quantile(samples, 0.05, method="linear")),
        "skill_median": rounded(np.quantile(samples, 0.50, method="linear")),
        "skill_q95": rounded(np.quantile(samples, 0.95, method="linear")),
        "probability_skill_positive": rounded(float(np.mean(samples > 0.0))),
    }


def calculate_metrics(forecasts: list[dict[str, Any]]) -> dict[str, Any]:
    actual = np.asarray([item["target_log_return"] for item in forecasts], dtype=float)
    model_names = ["UNCONDITIONAL", *MODEL_COLUMNS.keys()]
    predictions = {
        model: np.asarray([item["predictions"][model] for item in forecasts], dtype=float)
        for model in model_names
    }
    losses = {model: pinball_losses(actual, predictions[model]) for model in model_names}
    baseline = losses["PRICE_STATE"]
    candidate = losses["POWERLAW_SIGMA_STATE"]
    origins = np.asarray([item["origin"] for item in forecasts])

    overall = {
        model: {
            "mean_pinball_loss": rounded(float(np.mean(losses[model]))),
            "skill_vs_price_state": (
                0.0 if model == "PRICE_STATE" else skill(losses[model], baseline)
            ),
        }
        for model in model_names
    }
    overall["POWERLAW_SIGMA_STATE"]["skill_vs_unconditional"] = skill(
        candidate, losses["UNCONDITIONAL"]
    )
    overall["POWERLAW_SIGMA_STATE"]["skill_vs_generic_price_time_state"] = skill(
        candidate, losses["GENERIC_PRICE_TIME_STATE"]
    )

    era_masks = {
        "early": origins <= "2019-12-31",
        "middle": (origins >= "2020-01-01") & (origins <= "2023-12-31"),
        "later": origins >= "2024-01-01",
    }
    era_skills = {
        name: {
            "origins": int(mask.sum()),
            "skill_vs_price_state": skill(candidate[mask], baseline[mask]) if mask.any() else None,
        }
        for name, mask in era_masks.items()
    }
    quantile_skills = {
        f"{tau:.2f}": skill(candidate[:, index], baseline[:, index])
        for index, tau in enumerate(QUANTILES)
    }

    years = np.asarray([origin[:4] for origin in origins])
    year_counts = {year: int(np.sum(years == year)) for year in sorted(set(years.tolist()))}
    complete_years = [year for year, count in year_counts.items() if count == 12]
    delete_year_skills = {
        year: skill(candidate[years != year], baseline[years != year])
        for year in complete_years
    }

    coverage_specs = {
        "central_50": (2, 4, 0.50),
        "central_80": (1, 5, 0.80),
        "central_90": (0, 6, 0.90),
    }
    def coverage_for(mask: np.ndarray) -> dict[str, dict[str, float]]:
        subset: dict[str, dict[str, float]] = {}
        for name, (lower_index, upper_index, nominal) in coverage_specs.items():
            empirical = float(np.mean(
                (actual[mask] >= predictions["POWERLAW_SIGMA_STATE"][mask, lower_index])
                & (actual[mask] <= predictions["POWERLAW_SIGMA_STATE"][mask, upper_index])
            ))
            subset[name] = {
                "nominal": nominal,
                "empirical": rounded(empirical),
                "absolute_error": rounded(abs(empirical - nominal)),
            }
        return subset

    coverage = coverage_for(np.ones(len(actual), dtype=bool))
    coverage_errors = [item["absolute_error"] for item in coverage.values()]
    era_coverage: dict[str, dict[str, Any]] = {}
    for era_name, mask in era_masks.items():
        subset = coverage_for(mask)
        errors = [item["absolute_error"] for item in subset.values()]
        era_coverage[era_name] = {
            "origins": int(mask.sum()),
            "intervals": subset,
            "mean_absolute_error": rounded(float(np.mean(errors))),
            "max_single_error": max(errors),
        }

    candidate_origin_loss = candidate.mean(axis=1)
    baseline_origin_loss = baseline.mean(axis=1)
    raw_crossings = {
        model: {
            "origins_with_crossing": int(sum(item["raw_quantile_crossing"][model] for item in forecasts)),
            "rate": rounded(float(np.mean([item["raw_quantile_crossing"][model] for item in forecasts]))),
        }
        for model in model_names
    }
    degenerate_iqr = {
        model: {
            "origin_feature_occurrences": int(sum(
                item["degenerate_training_iqr_features"][model] for item in forecasts
            )),
            "origins_affected": int(sum(
                item["degenerate_training_iqr_features"][model] > 0 for item in forecasts
            )),
        }
        for model in model_names
    }
    return {
        "paired_origins": len(forecasts),
        "first_origin": forecasts[0]["origin"],
        "last_origin": forecasts[-1]["origin"],
        "overall": overall,
        "primary_skill_vs_price_state": skill(candidate, baseline),
        "candidate_skill_vs_unconditional": skill(candidate, losses["UNCONDITIONAL"]),
        "candidate_skill_vs_generic_price_time_state": skill(
            candidate, losses["GENERIC_PRICE_TIME_STATE"]
        ),
        "era_skills": era_skills,
        "quantile_skills": quantile_skills,
        "worst_quantile_skill": min(quantile_skills.values()),
        "positive_quantile_skill_count": sum(value > 0.0 for value in quantile_skills.values()),
        "median_quantile_skill": rounded(float(np.median(list(quantile_skills.values())))),
        "calendar_year_origin_counts": year_counts,
        "delete_complete_year_skills": delete_year_skills,
        "worst_delete_year_skill": min(delete_year_skills.values()) if delete_year_skills else None,
        "shift_sensitivity_skills": {
            "minus_365": skill(losses["POWERLAW_SIGMA_SHIFT_MINUS_365"], baseline),
            "plus_365": skill(losses["POWERLAW_SIGMA_SHIFT_PLUS_365"], baseline),
        },
        "coverage": coverage,
        "era_coverage": era_coverage,
        "mean_absolute_coverage_error": rounded(float(np.mean(coverage_errors))),
        "max_single_coverage_error": max(coverage_errors),
        "bootstrap": {
            str(block): bootstrap_skill(candidate_origin_loss, baseline_origin_loss, block)
            for block in BOOTSTRAP_BLOCKS
        },
        "raw_quantile_crossings": raw_crossings,
        "degenerate_training_iqr": degenerate_iqr,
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
    _verified_manifest, source = verify_manifest()
    frame = build_feature_frame(source, include_target=True)
    positions, origin_diagnostics = eligible_origin_positions(frame)
    if origin_diagnostics != preflight["origin_structure"]:
        raise RuntimeError("origin structure changed after lock")
    tasks = build_forecast_tasks(frame, positions)
    print(f"fitting {len(tasks)} monthly origins with {MAX_WORKERS} workers", flush=True)
    forecasts: list[dict[str, Any]] = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=MAX_WORKERS) as executor:
        for index, forecast in enumerate(executor.map(forecast_origin, tasks), start=1):
            forecasts.append(forecast)
            if index == 1 or index % 12 == 0 or index == len(tasks):
                print(f"completed {index}/{len(tasks)} origins", flush=True)
    metrics = calculate_metrics(forecasts)
    return {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "research_kind": "PREDICTIVE",
        "question_id": checkpoint["question_id"],
        **common_result_identity(checkpoint, lock, manifest, preflight),
        "configuration": {
            "origin_frequency": "complete_utc_calendar_month_end",
            "target": "log_price_return_t_plus_30_calendar_days",
            "training_maturity": "label_end_strictly_before_origin",
            "forecast_availability": "origin_plus_one_day_00_00_utc_after_daily_record_completion",
            "training_rows": TRAINING_ROWS,
            "quantiles": QUANTILES.tolist(),
            "model_columns": {key: list(value) for key, value in MODEL_COLUMNS.items()},
            "feature_column_order": FEATURE_COLUMNS,
            "raw_crossing_policy": "record_then_sort_once",
            "fit_intercept": True,
            "max_workers_nonsemantic": MAX_WORKERS,
        },
        "origin_structure": origin_diagnostics,
        "forecast_digest": canonical_digest(forecasts),
        "forecasts": forecasts,
        "metrics": metrics,
        "interpretation_scope": "incremental 30-day BTC return-distribution prediction only",
        "product_effects": "NONE",
    }


def command_analyze(output_path: Path) -> None:
    if output_path.exists() or GATE_PATH.exists():
        raise RuntimeError(f"result or gate already exists; refusing overwrite: {output_path.name}")
    payload = calculate_result()
    write_json(output_path, payload)
    result = read_json(output_path)
    print(json.dumps({
        "output": output_path.name,
        "paired_origins": result["metrics"]["paired_origins"],
        "primary_skill": result["metrics"]["primary_skill_vs_price_state"],
        "canonical_digest": result["canonical_digest"],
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
    digest_equal = result["canonical_digest"] == replay["canonical_digest"]
    forecast_digest_equal = result["forecast_digest"] == replay["forecast_digest"]
    metrics = result["metrics"]
    gate_config = checkpoint["gate"]
    era_values = [item["skill_vs_price_state"] for item in metrics["era_skills"].values()]
    shift_values = list(metrics["shift_sensitivity_skills"].values())
    bootstrap_q05_values = [
        metrics["bootstrap"][str(block)]["skill_q05"] for block in BOOTSTRAP_BLOCKS
    ]
    era_coverage_values = list(metrics["era_coverage"].values())
    checks = {
        "identity_and_structural_quality": (
            preflight["quality_status"] == "PASS" and verify_manifest()[0]["canonical_digest"] == manifest["canonical_digest"]
        ),
        "main_replay_canonical_digest_equal": digest_equal and forecast_digest_equal,
        "minimum_paired_origins": metrics["paired_origins"] >= gate_config["min_paired_origins"],
        "minimum_primary_skill": metrics["primary_skill_vs_price_state"] >= gate_config["min_primary_skill"],
        "candidate_beats_unconditional": metrics["candidate_skill_vs_unconditional"] > 0.0,
        "candidate_beats_generic_price_time_state": (
            metrics["candidate_skill_vs_generic_price_time_state"] > 0.0
        ),
        "minimum_origins_per_era": all(
            item["origins"] >= gate_config["min_origins_per_era"]
            for item in metrics["era_skills"].values()
        ),
        "all_era_skills_strictly_positive": all(value is not None and value > 0.0 for value in era_values),
        "all_bootstrap_skill_q05_strictly_positive": all(value > 0.0 for value in bootstrap_q05_values),
        "minimum_quantile_skill": metrics["worst_quantile_skill"] >= gate_config["min_quantile_skill"],
        "majority_quantile_skills_positive": (
            metrics["positive_quantile_skill_count"] >= gate_config["min_positive_quantile_count"]
            and metrics["median_quantile_skill"] > 0.0
        ),
        "minimum_delete_year_skill": (
            metrics["worst_delete_year_skill"] is not None
            and metrics["worst_delete_year_skill"] >= gate_config["min_delete_year_skill"]
        ),
        "both_shift_sensitivity_skills_retain_primary_fraction": all(
            value > 0.0
            and value >= metrics["primary_skill_vs_price_state"] * gate_config["min_shift_skill_retention"]
            for value in shift_values
        ),
        "mean_absolute_coverage_error": (
            metrics["mean_absolute_coverage_error"] <= gate_config["max_mean_absolute_coverage_error"]
        ),
        "max_single_coverage_error": (
            metrics["max_single_coverage_error"] <= gate_config["max_single_coverage_error"]
        ),
        "era_coverage_errors": all(
            item["mean_absolute_error"] <= gate_config["max_era_mean_absolute_coverage_error"]
            and item["max_single_error"] <= gate_config["max_era_single_coverage_error"]
            for item in era_coverage_values
        ),
    }
    passed = all(checks.values())
    status = (
        "SUPPORTS_WITHIN_SCOPE_FOR_30D_DISTRIBUTION_PREDICTION"
        if passed else "DOES_NOT_SUPPORT_STOP"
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
            "primary_skill_vs_price_state": metrics["primary_skill_vs_price_state"],
            "candidate_skill_vs_unconditional": metrics["candidate_skill_vs_unconditional"],
            "candidate_skill_vs_generic_price_time_state": metrics["candidate_skill_vs_generic_price_time_state"],
            "bootstrap_skill_q05": {
                str(block): metrics["bootstrap"][str(block)]["skill_q05"]
                for block in BOOTSTRAP_BLOCKS
            },
            "worst_quantile_skill": metrics["worst_quantile_skill"],
            "worst_delete_year_skill": metrics["worst_delete_year_skill"],
            "shift_sensitivity_skills": metrics["shift_sensitivity_skills"],
            "era_skills": metrics["era_skills"],
            "mean_absolute_coverage_error": metrics["mean_absolute_coverage_error"],
            "max_single_coverage_error": metrics["max_single_coverage_error"],
        },
        "input_sha256": sha256_path(RESULT_PATH),
        "input_canonical_digest": result["canonical_digest"],
        "replay_sha256": sha256_path(REPLAY_PATH),
        "replay_canonical_digest": replay["canonical_digest"],
        **expected_identity,
        "strategy_research_authorized": passed,
        "demo_or_live_authorized": False,
        "product_effects": "NONE",
    }
    write_json(GATE_PATH, gate)
    print(json.dumps({
        "status": status,
        "failed_checks": gate["failed_checks"],
        "canonical_digest": read_json(GATE_PATH)["canonical_digest"],
    }))


def command_self_check() -> None:
    dates = pd.Series(pd.date_range("2011-01-01", periods=900, freq="D", tz="UTC"))
    ages = (dates - GENESIS).dt.days.to_numpy(dtype=float)
    log10_price = -11.0 + 4.2 * np.log10(ages) + 0.05 * np.sin(np.arange(900) / 19.0)
    prices = np.power(10.0, log10_price)
    sigma = recursive_sigma(dates, prices, 0)
    for position in (729, 800, 899):
        x = np.log10(ages[: position + 1])
        y = log10_price[: position + 1]
        design = np.column_stack([np.ones(len(x)), x])
        coefficients, _residuals, rank, _singular = np.linalg.lstsq(design, y, rcond=None)
        if rank != 2:
            raise RuntimeError("self-check reference regression is rank deficient")
        errors = y - design @ coefficients
        expected = errors[-1] / math.sqrt(float(errors @ errors) / (len(y) - 2))
        if not math.isclose(float(sigma[position]), float(expected), rel_tol=1e-8, abs_tol=1e-8):
            raise RuntimeError(f"recursive sigma self-check failed at {position}")
    tiny_y = np.asarray([-0.2, -0.1, 0.0, 0.1, 0.2])
    tiny_q = np.tile(np.quantile(tiny_y, QUANTILES), (len(tiny_y), 1))
    losses = pinball_losses(tiny_y, tiny_q)
    if losses.shape != (5, 7) or np.any(losses < 0):
        raise RuntimeError("pinball self-check failed")
    rng = np.random.default_rng(41)
    train_x = rng.normal(size=(120, len(FEATURE_COLUMNS)))
    train_y = 0.04 * train_x[:, 0] - 0.02 * train_x[:, 5] + rng.normal(scale=0.08, size=120)
    forecast = forecast_origin({
        "origin": "2020-01-31",
        "forecast_available": "2020-02-01T00:00:00+00:00",
        "train_x": train_x,
        "train_y": train_y,
        "origin_x": train_x[-1],
        "target": train_y[-1],
        "last_mature_training_label_end": "2020-01-30",
    })
    if set(forecast["predictions"]) != {"UNCONDITIONAL", *MODEL_COLUMNS.keys()}:
        raise RuntimeError("forecast model-grid self-check failed")
    if any(
        np.any(np.diff(np.asarray(values, dtype=float)) < 0)
        for values in forecast["predictions"].values()
    ):
        raise RuntimeError("quantile rearrangement self-check failed")
    paired_candidate = np.linspace(0.8, 1.0, 36)
    paired_baseline = np.ones(36)
    bootstrap = bootstrap_skill(paired_candidate, paired_baseline, 12)
    if bootstrap["skill_q05"] <= 0.0:
        raise RuntimeError("paired bootstrap self-check failed")
    print(json.dumps({
        "status": "PASS",
        "recursive_sigma_positions_checked": [729, 800, 899],
        "forecast_models_checked": sorted(forecast["predictions"]),
        "paired_bootstrap_checked": True,
    }))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase",
        required=True,
        choices=["self-check", "fetch", "preflight", "lock", "analyze", "replay", "qualify"],
    )
    return parser


def main() -> None:
    phase = build_parser().parse_args().phase
    if phase == "self-check":
        command_self_check()
    elif phase == "fetch":
        command_fetch()
    elif phase == "preflight":
        command_preflight()
    elif phase == "lock":
        command_lock()
    elif phase == "analyze":
        command_analyze(RESULT_PATH)
    elif phase == "replay":
        command_analyze(REPLAY_PATH)
    elif phase == "qualify":
        command_qualify()
    else:
        raise AssertionError(phase)


if __name__ == "__main__":
    main()
