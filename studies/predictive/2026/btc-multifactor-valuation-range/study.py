"""Frozen walk-forward study for BTC multi-factor reachable price ranges.

This module deliberately contains no strategy, position sizing, or trading return
calculation.  It scores probabilistic future-path extrema only.  Run
``--validate-only`` before opening any outcome-bearing phase.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import QuantileRegressor
from sklearn.preprocessing import RobustScaler


STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
CHECKPOINT_PATH = STUDY_DIR / "checkpoint.json"
DATA_MANIFEST_PATH = EVIDENCE_DIR / "data-manifest.json"
RESULT_PATH = STUDY_DIR / "result.md"

HORIZONS = (6, 12, 18)
QUANTILES = (0.10, 0.25, 0.50, 0.75, 0.90)
CORE_FEATURES = (
    "log_mvrv",
    "realized_price_growth_365d",
    "price_momentum_365d",
    "realized_volatility_90d",
    "hashrate_growth_365d",
    "real_yield_change_90d",
    "broad_usd_change_90d",
)
VALUE_FEATURES = ("log_mvrv", "realized_price_growth_365d")
SATELLITE_FEATURE = "stablecoin_cap_growth_365d"
LINEAR_ALPHAS = (0.0, 0.01, 0.05)
GBR_DEPTHS = (1, 2)
MIN_TRAIN = 60
DEVELOPMENT_END = pd.Timestamp("2021-12-31")
LATER_START = pd.Timestamp("2022-01-01")
TIE_TOLERANCE = 1e-12
BOOTSTRAP_BLOCK = 18
BOOTSTRAP_RESAMPLES = 5000
RANDOM_SEED = 1729
FIXED_SUBPERIODS = (
    ("2017-2019", pd.Timestamp("2017-01-01"), pd.Timestamp("2019-12-31")),
    ("2020-2021", pd.Timestamp("2020-01-01"), pd.Timestamp("2021-12-31")),
)
GBR_COMMON = {
    "n_estimators": 60,
    "learning_rate": 0.03,
    "min_samples_leaf": 12,
    "subsample": 1.0,
    "random_state": RANDOM_SEED,
}

M0 = "M0_EMPIRICAL"
B_VOL = "B_VOL_SCALED"
B_ANCHOR = "B_REALIZED_ANCHOR"
M1_V = "M1_LINEAR_V"
M1_CORE = "M1_LINEAR_CORE"
M2_CORE = "M2_GBR_CORE"
M3 = "M3_EQUAL_ENSEMBLE"
S1 = "S1_LINEAR_LIQUIDITY"
S1_PAIRED_CORE = "S1_PAIRED_CORE"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(canonical_json(value), encoding="utf-8")


def q_column(quantile: float, raw: bool = False) -> str:
    suffix = "_raw" if raw else ""
    return f"q{int(round(quantile * 100)):02d}{suffix}"


def linear_variant(alpha: float) -> str:
    return f"M1_LINEAR_CORE__alpha={alpha:g}"


def gbr_variant(depth: int) -> str:
    return f"M2_GBR_CORE__depth={depth}"


def load_checkpoint(path: Path) -> dict[str, Any]:
    checkpoint = json.loads(path.read_text(encoding="utf-8"))
    expected: dict[str, Any] = {
        "checkpoint_version": 3,
        "research_type": "PREDICTIVE",
        "horizon_months": list(HORIZONS),
        "quantiles": list(QUANTILES),
        "core_features": list(CORE_FEATURES),
    }
    for key, value in expected.items():
        if checkpoint.get(key) != value:
            raise ValueError(f"Checkpoint drift for {key}: {checkpoint.get(key)!r}")
    search = checkpoint.get("search", {})
    if search.get("linear_alpha") != list(LINEAR_ALPHAS):
        raise ValueError("Checkpoint linear alpha search differs from study.py")
    if search.get("gbr_max_depth") != list(GBR_DEPTHS):
        raise ValueError("Checkpoint GBR depth search differs from study.py")
    if search.get("gbr_common") != GBR_COMMON:
        raise ValueError("Checkpoint GBR common parameters differ from study.py")
    if checkpoint.get("availability", {}).get("minimum_mature_training_origins") != MIN_TRAIN:
        raise ValueError("Checkpoint minimum training count differs from study.py")
    if checkpoint.get("time_segments", {}).get("development_end") != "2021-12-31":
        raise ValueError("Checkpoint development endpoint differs from study.py")
    bootstrap = checkpoint.get("bootstrap", {})
    required_bootstrap = {
        "block_length_months": BOOTSTRAP_BLOCK,
        "resamples": BOOTSTRAP_RESAMPLES,
        "random_seed": RANDOM_SEED,
    }
    for key, value in required_bootstrap.items():
        if bootstrap.get(key) != value:
            raise ValueError(f"Checkpoint bootstrap setting differs for {key}")
    later_gate = checkpoint.get("later_era_gate", {})
    required_later_gate = {
        "required_only_after_development_pass": True,
        "pooled_wis_skill_strictly_positive": True,
        "low_and_high_direction_skill_non_negative": True,
        "worst_horizon_target_skill_min": -0.05,
        "mean_absolute_coverage_error_max": 0.1,
        "worst_leave_one_score_year_out_skill_min": -0.05,
    }
    for key, value in required_later_gate.items():
        if later_gate.get(key) != value:
            raise ValueError(f"Checkpoint later-era gate differs for {key}")
    expected_phase = (
        "for each horizon H report every (calendar year * 12 + calendar month) "
        "modulo H phase with at least three observations"
    )
    if (
        checkpoint.get("robustness_definitions", {}).get("non_overlapping_phases")
        != expected_phase
    ):
        raise ValueError("Checkpoint non-overlapping phase definition differs from study.py")
    return checkpoint


def manifest_panel_path(manifest: dict[str, Any], override: Path | None) -> Path:
    recorded = Path(manifest["processed"]["path"])
    path = override if override is not None else recorded
    if not path.exists():
        raise FileNotFoundError(f"Missing processed monthly panel: {path}")
    actual_hash = sha256_file(path)
    if actual_hash != manifest["processed"]["sha256"]:
        raise ValueError("Monthly panel SHA-256 differs from data-manifest.json")
    return path


def validate_frozen_identities(
    checkpoint: dict[str, Any], manifest_path: Path, panel_path: Path
) -> None:
    """Enforce optional hashes once the parent freezes them in checkpoint v3."""
    input_identity = checkpoint.get("input_identity", {})
    expected_panel = input_identity.get("processed_panel_sha256")
    if expected_panel and expected_panel != sha256_file(panel_path):
        raise ValueError("Frozen processed panel SHA-256 does not match")
    expected_manifest = input_identity.get("data_manifest_sha256")
    if expected_manifest and expected_manifest != sha256_file(manifest_path):
        raise ValueError("Frozen data manifest SHA-256 does not match")
    expected_raw = input_identity.get("raw_files_sha256", {})
    if expected_raw:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        recorded_raw = {
            item["filename"]: item["sha256"] for item in manifest.get("raw_files", [])
        }
        if expected_raw != recorded_raw:
            raise ValueError("Frozen raw-file identities differ from data manifest")
    expected_source_manifest = input_identity.get("source_manifest_sha256")
    source_manifest_path = panel_path.parent.parent / "source-manifest.json"
    if expected_source_manifest:
        if not source_manifest_path.exists():
            raise FileNotFoundError(f"Missing frozen source manifest: {source_manifest_path}")
        if expected_source_manifest != sha256_file(source_manifest_path):
            raise ValueError("Frozen source-manifest SHA-256 does not match")
    method_identity = checkpoint.get("method_identity", {})
    expected_code = method_identity.get("study_py_sha256")
    if expected_code and expected_code != sha256_file(Path(__file__).resolve()):
        raise ValueError("Frozen study.py SHA-256 does not match")
    expected_prepare = method_identity.get("prepare_data_py_sha256")
    prepare_path = STUDY_DIR / "prepare_data.py"
    if expected_prepare and expected_prepare != sha256_file(prepare_path):
        raise ValueError("Frozen prepare_data.py SHA-256 does not match")


def read_panel(path: Path, checkpoint: dict[str, Any]) -> pd.DataFrame:
    date_columns = [
        "origin_date",
        "forecast_available_date",
        "target_start_date",
        *[f"label_end_{h}m" for h in HORIZONS],
        *[f"label_available_date_{h}m" for h in HORIZONS],
    ]
    panel = pd.read_csv(path, parse_dates=date_columns)
    required = {
        "origin_date",
        "origin_kind",
        "forecast_available_date",
        "target_start_date",
        "origin_price",
        "realized_price",
        "realized_volatility_90d",
        SATELLITE_FEATURE,
        *CORE_FEATURES,
        *[f"label_end_{h}m" for h in HORIZONS],
        *[f"target_{d}_{h}m" for h in HORIZONS for d in ("low", "high")],
    }
    missing = sorted(required - set(panel.columns))
    if missing:
        raise ValueError(f"Monthly panel is missing columns: {missing}")
    panel = panel.sort_values("origin_date").reset_index(drop=True)
    if panel["origin_date"].duplicated().any():
        raise ValueError("Monthly panel contains duplicate origin dates")
    if not panel["origin_date"].is_monotonic_increasing:
        raise ValueError("Monthly panel is not chronological")
    allowed_kinds = {"month_end", "cutoff_snapshot"}
    if not set(panel["origin_kind"]).issubset(allowed_kinds):
        raise ValueError("Monthly panel contains an unknown origin kind")
    month_end = panel["origin_kind"].eq("month_end")
    if not (
        panel.loc[month_end, "origin_date"].dt.day
        == panel.loc[month_end, "origin_date"].dt.days_in_month
    ).all():
        raise ValueError("A month_end row is not a complete calendar month end")
    if not (
        panel["forecast_available_date"]
        == panel["origin_date"] + pd.Timedelta(days=1)
    ).all():
        raise ValueError("Forecast availability date is not origin + 1 day")
    if not (
        panel["target_start_date"]
        == panel["origin_date"] + pd.Timedelta(days=1)
    ).all():
        raise ValueError("Target start date is not origin + 1 day")
    for horizon in HORIZONS:
        expected_end = panel["origin_date"] + pd.DateOffset(months=horizon)
        if not (panel[f"label_end_{horizon}m"] == expected_end).all():
            raise ValueError(f"Unexpected {horizon}m label end")
        if not (
            panel[f"label_available_date_{horizon}m"]
            == panel[f"label_end_{horizon}m"] + pd.Timedelta(days=1)
        ).all():
            raise ValueError(f"Unexpected {horizon}m label availability date")
        low = panel[f"target_low_{horizon}m"].dropna()
        high = panel[f"target_high_{horizon}m"].dropna()
        if (
            not np.isfinite(low.to_numpy(dtype=float)).all()
            or not np.isfinite(high.to_numpy(dtype=float)).all()
        ):
            raise ValueError(f"Non-finite {horizon}m target")
        if (low > 1e-12).any() or (high < -1e-12).any():
            raise ValueError(f"Target support is invalid for {horizon}m")
    cutoff = pd.Timestamp(checkpoint["cutoff"])
    if panel["origin_date"].max() != cutoff:
        raise ValueError("Panel endpoint differs from checkpoint cutoff")
    snapshots = panel[panel["origin_kind"].eq("cutoff_snapshot")]
    if len(snapshots) > 1:
        raise ValueError("Panel has more than one cutoff snapshot")
    if not snapshots.empty and snapshots.iloc[0]["origin_date"] != cutoff:
        raise ValueError("Cutoff snapshot has the wrong date")
    numeric = ["origin_price", "realized_price", *CORE_FEATURES]
    for column in numeric:
        values = panel[column].dropna().to_numpy(dtype=float)
        if not np.isfinite(values).all():
            raise ValueError(f"Panel has non-finite values in {column}")
    return panel


def eligible_training(
    panel: pd.DataFrame,
    origin: pd.Timestamp,
    horizon: int,
    direction: str,
    features: Sequence[str],
) -> pd.DataFrame:
    target = f"target_{direction}_{horizon}m"
    label_end = f"label_end_{horizon}m"
    mask = (
        panel["origin_kind"].eq("month_end")
        & panel[list(features)].notna().all(axis=1)
        & panel[target].notna()
        & (panel[label_end] < origin)
    )
    return panel.loc[mask].copy()


def score_origins(
    panel: pd.DataFrame, start: pd.Timestamp | None, end: pd.Timestamp
) -> pd.DataFrame:
    mask = (
        panel["origin_kind"].eq("month_end")
        & panel[list(CORE_FEATURES)].notna().all(axis=1)
        & (panel["origin_date"] <= end)
    )
    if start is not None:
        mask &= panel["origin_date"] >= start
    return panel.loc[mask].copy()


def empirical_quantiles(values: np.ndarray) -> np.ndarray:
    return np.quantile(values, QUANTILES, method="linear")


def predict_linear(
    train: pd.DataFrame,
    current: pd.Series,
    features: Sequence[str],
    target: str,
    alpha: float,
) -> np.ndarray:
    scaler = RobustScaler(with_centering=True, with_scaling=True, unit_variance=False)
    x_train = scaler.fit_transform(train[list(features)].to_numpy(dtype=float))
    x_current = scaler.transform(current[list(features)].to_numpy(dtype=float).reshape(1, -1))
    y_train = train[target].to_numpy(dtype=float)
    predictions = []
    for quantile in QUANTILES:
        model = QuantileRegressor(
            quantile=quantile,
            alpha=alpha,
            fit_intercept=True,
            solver="highs",
        )
        model.fit(x_train, y_train)
        predictions.append(float(model.predict(x_current)[0]))
    return np.asarray(predictions, dtype=float)


def predict_gbr(
    train: pd.DataFrame,
    current: pd.Series,
    target: str,
    depth: int,
) -> np.ndarray:
    x_train = train[list(CORE_FEATURES)].to_numpy(dtype=float)
    x_current = current[list(CORE_FEATURES)].to_numpy(dtype=float).reshape(1, -1)
    y_train = train[target].to_numpy(dtype=float)
    predictions = []
    for quantile in QUANTILES:
        model = GradientBoostingRegressor(
            loss="quantile",
            alpha=quantile,
            max_depth=depth,
            **GBR_COMMON,
        )
        model.fit(x_train, y_train)
        predictions.append(float(model.predict(x_current)[0]))
    return np.asarray(predictions, dtype=float)


def predict_baselines(
    train: pd.DataFrame,
    current: pd.Series,
    target: str,
    horizon: int,
) -> dict[str, np.ndarray]:
    y_train = train[target].to_numpy(dtype=float)
    scale_train = (
        train["realized_volatility_90d"].to_numpy(dtype=float)
        * math.sqrt(horizon / 12.0)
    )
    if (scale_train <= 0).any() or not np.isfinite(scale_train).all():
        raise ValueError("Non-positive or invalid volatility scale in a training fold")
    current_scale = float(current["realized_volatility_90d"]) * math.sqrt(
        horizon / 12.0
    )
    anchor_train = y_train + np.log(
        train["origin_price"].to_numpy(dtype=float)
        / train["realized_price"].to_numpy(dtype=float)
    )
    current_anchor_shift = math.log(
        float(current["realized_price"]) / float(current["origin_price"])
    )
    return {
        M0: empirical_quantiles(y_train),
        B_VOL: empirical_quantiles(y_train / scale_train) * current_scale,
        B_ANCHOR: empirical_quantiles(anchor_train) + current_anchor_shift,
    }


def process_prediction(raw: np.ndarray, direction: str) -> tuple[np.ndarray, dict[str, Any]]:
    if raw.shape != (len(QUANTILES),) or not np.isfinite(raw).all():
        raise ValueError("A model returned invalid quantile predictions")
    adjacent = raw[:-1] > raw[1:]
    support = raw > 0 if direction == "low" else raw < 0
    ordered = np.sort(raw)
    processed = np.minimum(ordered, 0.0) if direction == "low" else np.maximum(ordered, 0.0)
    return processed, {
        "raw_crossing_any": bool(adjacent.any()),
        "raw_crossing_pairs": int(adjacent.sum()),
        "raw_support_violation_any": bool(support.any()),
        "raw_support_violation_count": int(support.sum()),
    }


def prediction_record(
    phase: str,
    model: str,
    current: pd.Series,
    horizon: int,
    direction: str,
    target_value: float,
    train_count: int,
    raw: np.ndarray,
) -> dict[str, Any]:
    processed, diagnostics = process_prediction(raw, direction)
    record: dict[str, Any] = {
        "phase": phase,
        "model": model,
        "origin_date": pd.Timestamp(current["origin_date"]),
        "origin_kind": current["origin_kind"],
        "forecast_available_date": pd.Timestamp(current["forecast_available_date"]),
        "horizon_months": horizon,
        "direction": direction,
        "target": target_value,
        "origin_price": float(current["origin_price"]),
        "train_count": train_count,
        **diagnostics,
    }
    for index, quantile in enumerate(QUANTILES):
        record[q_column(quantile, raw=True)] = float(raw[index])
        record[q_column(quantile)] = float(processed[index])
    return record


def generate_foundation_predictions(
    panel: pd.DataFrame,
    phase: str,
    start: pd.Timestamp | None,
    end: pd.Timestamp,
    alphas: Sequence[float],
    depths: Sequence[int],
) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    origins = score_origins(panel, start, end)
    for _, current in origins.iterrows():
        origin = pd.Timestamp(current["origin_date"])
        for horizon in HORIZONS:
            for direction in ("low", "high"):
                target = f"target_{direction}_{horizon}m"
                if pd.isna(current[target]):
                    continue
                train = eligible_training(panel, origin, horizon, direction, CORE_FEATURES)
                if len(train) < MIN_TRAIN:
                    continue
                raw_by_model: dict[str, np.ndarray] = predict_baselines(
                    train, current, target, horizon
                )
                for alpha in alphas:
                    raw_by_model[linear_variant(alpha)] = predict_linear(
                        train, current, CORE_FEATURES, target, alpha
                    )
                for depth in depths:
                    raw_by_model[gbr_variant(depth)] = predict_gbr(
                        train, current, target, depth
                    )
                for model, raw in raw_by_model.items():
                    records.append(
                        prediction_record(
                            phase,
                            model,
                            current,
                            horizon,
                            direction,
                            float(current[target]),
                            len(train),
                            raw,
                        )
                    )
    frame = pd.DataFrame(records)
    if frame.empty:
        raise ValueError(f"No eligible {phase} forecasts after the {MIN_TRAIN}-origin rule")
    return frame.sort_values(
        ["origin_date", "horizon_months", "direction", "model"]
    ).reset_index(drop=True)


def generate_value_predictions(
    panel: pd.DataFrame,
    phase: str,
    start: pd.Timestamp | None,
    end: pd.Timestamp,
    alpha: float,
) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    origins = score_origins(panel, start, end)
    for _, current in origins.iterrows():
        origin = pd.Timestamp(current["origin_date"])
        for horizon in HORIZONS:
            for direction in ("low", "high"):
                target = f"target_{direction}_{horizon}m"
                if pd.isna(current[target]):
                    continue
                # The core-complete fold is intentional: M1_V must share the main
                # comparison sample rather than benefiting from earlier coverage.
                train = eligible_training(panel, origin, horizon, direction, CORE_FEATURES)
                if len(train) < MIN_TRAIN:
                    continue
                raw = predict_linear(train, current, VALUE_FEATURES, target, alpha)
                records.append(
                    prediction_record(
                        phase,
                        M1_V,
                        current,
                        horizon,
                        direction,
                        float(current[target]),
                        len(train),
                        raw,
                    )
                )
    return pd.DataFrame(records)


def select_variants(
    foundation: pd.DataFrame,
) -> tuple[float, int, pd.DataFrame]:
    rows: list[dict[str, Any]] = []
    for family, parameters in (
        ("linear_alpha", LINEAR_ALPHAS),
        ("gbr_depth", GBR_DEPTHS),
    ):
        for parameter in parameters:
            model = (
                linear_variant(float(parameter))
                if family == "linear_alpha"
                else gbr_variant(int(parameter))
            )
            subset = foundation[foundation["model"].eq(model)]
            losses = compute_losses(subset)
            rows.append(
                {
                    "variant_family": family,
                    "parameter": float(parameter),
                    "model": model,
                    "pooled_wis": equal_cell_wis(losses),
                    "pooled_skill_vs_m0": np.nan,
                    "selected": False,
                }
            )
    table = pd.DataFrame(rows)
    m0_losses = compute_losses(foundation[foundation["model"].eq(M0)])
    for index, row in table.iterrows():
        candidate = compute_losses(foundation[foundation["model"].eq(row["model"])])
        table.loc[index, "pooled_skill_vs_m0"] = pooled_skill(candidate, m0_losses)

    linear = table[table["variant_family"].eq("linear_alpha")]
    best_linear_wis = float(linear["pooled_wis"].min())
    linear_ties = linear[np.abs(linear["pooled_wis"] - best_linear_wis) <= TIE_TOLERANCE]
    selected_alpha = float(linear_ties["parameter"].max())
    gbr = table[table["variant_family"].eq("gbr_depth")]
    best_gbr_wis = float(gbr["pooled_wis"].min())
    gbr_ties = gbr[np.abs(gbr["pooled_wis"] - best_gbr_wis) <= TIE_TOLERANCE]
    selected_depth = int(gbr_ties["parameter"].min())
    table.loc[
        table["variant_family"].eq("linear_alpha")
        & np.isclose(table["parameter"], selected_alpha, atol=0.0, rtol=0.0),
        "selected",
    ] = True
    table.loc[
        table["variant_family"].eq("gbr_depth")
        & np.isclose(table["parameter"], selected_depth, atol=0.0, rtol=0.0),
        "selected",
    ] = True
    return selected_alpha, selected_depth, table


def add_selected_aliases_and_ensemble(
    foundation: pd.DataFrame, selected_alpha: float, selected_depth: int
) -> pd.DataFrame:
    linear_id = linear_variant(selected_alpha)
    gbr_id = gbr_variant(selected_depth)
    linear_alias = foundation[foundation["model"].eq(linear_id)].copy()
    linear_alias["model"] = M1_CORE
    gbr_alias = foundation[foundation["model"].eq(gbr_id)].copy()
    gbr_alias["model"] = M2_CORE

    key = [
        "phase",
        "origin_date",
        "origin_kind",
        "forecast_available_date",
        "horizon_months",
        "direction",
    ]
    component_models = [M0, linear_id, gbr_id]
    components = foundation[foundation["model"].isin(component_models)].copy()
    ensemble_rows: list[dict[str, Any]] = []
    for _, group in components.groupby(key, sort=False):
        if set(group["model"]) != set(component_models):
            raise ValueError("An M3 component forecast is missing")
        first = group.iloc[0]
        raw = group[[q_column(q, raw=True) for q in QUANTILES]].to_numpy(dtype=float).mean(axis=0)
        ensemble_rows.append(
            prediction_record(
                str(first["phase"]),
                M3,
                first,
                int(first["horizon_months"]),
                str(first["direction"]),
                float(first["target"]),
                int(first["train_count"]),
                raw,
            )
        )
    ensemble = pd.DataFrame(ensemble_rows)
    return pd.concat([foundation, linear_alias, gbr_alias, ensemble], ignore_index=True)


def wis_values(frame: pd.DataFrame) -> np.ndarray:
    y = frame["target"].to_numpy(dtype=float)
    median = frame[q_column(0.50)].to_numpy(dtype=float)
    total = 0.5 * np.abs(y - median)
    for alpha, low_q, high_q in ((0.5, 0.25, 0.75), (0.2, 0.10, 0.90)):
        low = frame[q_column(low_q)].to_numpy(dtype=float)
        high = frame[q_column(high_q)].to_numpy(dtype=float)
        interval = high - low
        interval += (2.0 / alpha) * (low - y) * (y < low)
        interval += (2.0 / alpha) * (y - high) * (y > high)
        total += (alpha / 2.0) * interval
    return total / 2.5


def pinball(y: np.ndarray, prediction: np.ndarray, quantile: float) -> np.ndarray:
    error = y - prediction
    return np.maximum(quantile * error, (quantile - 1.0) * error)


def compute_losses(predictions: pd.DataFrame) -> pd.DataFrame:
    if predictions.empty:
        return pd.DataFrame()
    columns = [
        "phase",
        "model",
        "origin_date",
        "horizon_months",
        "direction",
        "target",
    ]
    result = predictions[columns].copy()
    result["wis"] = wis_values(predictions)
    y = predictions["target"].to_numpy(dtype=float)
    for quantile in QUANTILES:
        result[f"pinball_q{int(quantile * 100):02d}"] = pinball(
            y, predictions[q_column(quantile)].to_numpy(dtype=float), quantile
        )
    return result


def equal_cell_wis(losses: pd.DataFrame) -> float:
    values = losses.groupby(["direction", "horizon_months"])["wis"].mean()
    if len(values) != 6 or not np.isfinite(values.to_numpy(dtype=float)).all():
        raise ValueError("Pooled WIS does not contain all six target-horizon cells")
    return float(values.mean())


def align_candidate_baseline(
    candidate: pd.DataFrame, baseline: pd.DataFrame
) -> pd.DataFrame:
    key = ["phase", "origin_date", "horizon_months", "direction"]
    left = candidate[key + ["wis"]].rename(columns={"wis": "candidate_wis"})
    right = baseline[key + ["wis"]].rename(columns={"wis": "baseline_wis"})
    merged = left.merge(right, on=key, how="inner", validate="one_to_one")
    if len(merged) != len(left) or len(merged) != len(right):
        raise ValueError("Candidate and baseline scoring samples differ")
    return merged


def cell_skill_table(candidate: pd.DataFrame, baseline: pd.DataFrame) -> pd.DataFrame:
    aligned = align_candidate_baseline(candidate, baseline)
    rows: list[dict[str, Any]] = []
    for (direction, horizon), group in aligned.groupby(["direction", "horizon_months"]):
        baseline_wis = float(group["baseline_wis"].mean())
        if baseline_wis <= 0:
            raise ValueError("M0 mean WIS must be positive")
        candidate_wis = float(group["candidate_wis"].mean())
        rows.append(
            {
                "direction": direction,
                "horizon_months": int(horizon),
                "n": int(len(group)),
                "candidate_mean_wis": candidate_wis,
                "m0_mean_wis": baseline_wis,
                "skill": 1.0 - candidate_wis / baseline_wis,
            }
        )
    table = pd.DataFrame(rows)
    if len(table) != 6:
        raise ValueError("Skill table does not contain six cells")
    return table.sort_values(["direction", "horizon_months"]).reset_index(drop=True)


def pooled_skill(candidate: pd.DataFrame, baseline: pd.DataFrame) -> float:
    return float(cell_skill_table(candidate, baseline)["skill"].mean())


def metrics_tables(
    predictions: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    summary_rows: list[dict[str, Any]] = []
    pinball_rows: list[dict[str, Any]] = []
    for (model, direction, horizon), group in predictions.groupby(
        ["model", "direction", "horizon_months"]
    ):
        losses = compute_losses(group)
        row: dict[str, Any] = {
            "model": model,
            "direction": direction,
            "horizon_months": int(horizon),
            "n": int(len(group)),
            "mean_wis": float(losses["wis"].mean()),
            "raw_crossing_any_rate": float(group["raw_crossing_any"].mean()),
            "raw_crossing_adjacent_pair_rate": float(
                group["raw_crossing_pairs"].sum()
                / (len(group) * (len(QUANTILES) - 1))
            ),
            "raw_support_violation_any_rate": float(
                group["raw_support_violation_any"].mean()
            ),
        }
        y = group["target"].to_numpy(dtype=float)
        for nominal, low_q, high_q in ((0.5, 0.25, 0.75), (0.8, 0.10, 0.90)):
            low = group[q_column(low_q)].to_numpy(dtype=float)
            high = group[q_column(high_q)].to_numpy(dtype=float)
            key = int(nominal * 100)
            row[f"coverage_{key}"] = float(np.mean((y >= low) & (y <= high)))
            row[f"width_{key}"] = float(np.mean(high - low))
        summary_rows.append(row)
        for quantile in QUANTILES:
            pinball_rows.append(
                {
                    "model": model,
                    "direction": direction,
                    "horizon_months": int(horizon),
                    "quantile": quantile,
                    "n": int(len(group)),
                    "mean_pinball_loss": float(
                        pinball(
                            y,
                            group[q_column(quantile)].to_numpy(dtype=float),
                            quantile,
                        ).mean()
                    ),
                }
            )

    joint_rows: list[dict[str, Any]] = []
    join_key = ["model", "origin_date", "horizon_months"]
    low = predictions[predictions["direction"].eq("low")]
    high = predictions[predictions["direction"].eq("high")]
    paired = low.merge(high, on=join_key, suffixes=("_low", "_high"), validate="one_to_one")
    for (model, horizon), group in paired.groupby(["model", "horizon_months"]):
        for nominal, low_q, high_q in ((0.5, 0.25, 0.75), (0.8, 0.10, 0.90)):
            low_inside = (
                (group["target_low"] >= group[f"{q_column(low_q)}_low"])
                & (group["target_low"] <= group[f"{q_column(high_q)}_low"])
            )
            high_inside = (
                (group["target_high"] >= group[f"{q_column(low_q)}_high"])
                & (group["target_high"] <= group[f"{q_column(high_q)}_high"])
            )
            joint_rows.append(
                {
                    "model": model,
                    "horizon_months": int(horizon),
                    "nominal_marginal_coverage": nominal,
                    "n": int(len(group)),
                    "joint_path_envelope_coverage": float(np.mean(low_inside & high_inside)),
                }
            )

    nesting_rows: list[dict[str, Any]] = []
    for (model, origin, direction), group in predictions.groupby(
        ["model", "origin_date", "direction"]
    ):
        indexed = group.set_index("horizon_months")
        for from_h, to_h in zip(HORIZONS[:-1], HORIZONS[1:]):
            if from_h not in indexed.index or to_h not in indexed.index:
                continue
            for quantile in QUANTILES:
                shorter = float(indexed.loc[from_h, q_column(quantile)])
                longer = float(indexed.loc[to_h, q_column(quantile)])
                violation = longer > shorter if direction == "low" else longer < shorter
                nesting_rows.append(
                    {
                        "model": model,
                        "origin_date": origin,
                        "direction": direction,
                        "quantile": quantile,
                        "from_horizon": from_h,
                        "to_horizon": to_h,
                        "violation": bool(violation),
                    }
                )
    nesting_detail = pd.DataFrame(nesting_rows)
    if nesting_detail.empty:
        nesting_summary = pd.DataFrame(
            columns=["model", "direction", "quantile", "from_horizon", "to_horizon", "n", "violation_rate"]
        )
    else:
        nesting_summary = (
            nesting_detail.groupby(
                ["model", "direction", "quantile", "from_horizon", "to_horizon"]
            )["violation"]
            .agg([("n", "size"), ("violation_rate", "mean")])
            .reset_index()
        )
    return (
        pd.DataFrame(summary_rows),
        pd.DataFrame(pinball_rows),
        pd.DataFrame(joint_rows),
        nesting_summary,
    )


def coverage_error(summary: pd.DataFrame, model: str) -> float:
    selected = summary[summary["model"].eq(model)]
    if len(selected) != 6:
        raise ValueError(f"Coverage summary for {model} does not contain six cells")
    errors = []
    for nominal in (0.5, 0.8):
        errors.extend(np.abs(selected[f"coverage_{int(nominal * 100)}"] - nominal))
    return float(np.mean(errors))


def filtered_skill(
    candidate: pd.DataFrame, baseline: pd.DataFrame, mask: pd.Series
) -> dict[str, Any]:
    chosen_origins = set(candidate.loc[mask, "origin_date"])
    candidate_subset = candidate[candidate["origin_date"].isin(chosen_origins)]
    baseline_subset = baseline[baseline["origin_date"].isin(chosen_origins)]
    if candidate_subset.empty:
        return {"n_origins": 0, "pooled_skill": None}
    try:
        skill = pooled_skill(candidate_subset, baseline_subset)
    except ValueError:
        return {
            "n_origins": int(candidate_subset["origin_date"].nunique()),
            "pooled_skill": None,
        }
    return {
        "n_origins": int(candidate_subset["origin_date"].nunique()),
        "pooled_skill": skill,
    }


def moving_block_bootstrap(
    candidate: pd.DataFrame, baseline: pd.DataFrame
) -> dict[str, Any]:
    aligned = align_candidate_baseline(candidate, baseline)
    origins = np.array(sorted(aligned["origin_date"].unique()))
    periods = pd.PeriodIndex(pd.to_datetime(origins), freq="M").astype(int)
    if len(periods) > 1 and not np.all(np.diff(periods) == 1):
        raise ValueError("Bootstrap forecast origins are not consecutive calendar months")
    if len(origins) < BOOTSTRAP_BLOCK:
        raise ValueError("Fewer forecast origins than the frozen 18-month block")
    cells = [(direction, horizon) for direction in ("low", "high") for horizon in HORIZONS]
    candidate_matrix = np.full((len(origins), len(cells)), np.nan)
    baseline_matrix = np.full_like(candidate_matrix, np.nan)
    origin_position = {value: index for index, value in enumerate(origins)}
    cell_position = {value: index for index, value in enumerate(cells)}
    for row in aligned.itertuples(index=False):
        i = origin_position[row.origin_date]
        j = cell_position[(row.direction, int(row.horizon_months))]
        candidate_matrix[i, j] = float(row.candidate_wis)
        baseline_matrix[i, j] = float(row.baseline_wis)
    block = BOOTSTRAP_BLOCK
    starts = np.arange(0, len(origins) - block + 1)
    rng = np.random.default_rng(RANDOM_SEED)
    samples = np.empty(BOOTSTRAP_RESAMPLES, dtype=float)
    for iteration in range(BOOTSTRAP_RESAMPLES):
        indices: list[int] = []
        while len(indices) < len(origins):
            start = int(rng.choice(starts))
            indices.extend(range(start, start + block))
        selected = np.asarray(indices[: len(origins)], dtype=int)
        candidate_means = np.nanmean(candidate_matrix[selected], axis=0)
        baseline_means = np.nanmean(baseline_matrix[selected], axis=0)
        if (
            not np.isfinite(candidate_means).all()
            or not np.isfinite(baseline_means).all()
            or (baseline_means <= 0).any()
        ):
            raise ValueError("A bootstrap resample lacks a valid comparison cell")
        samples[iteration] = np.mean(1.0 - candidate_means / baseline_means)
    return {
        "method": "non-circular moving block over monthly forecast origins",
        "n_origins": int(len(origins)),
        "block_length_months": BOOTSTRAP_BLOCK,
        "effective_block_length": int(block),
        "resamples": BOOTSTRAP_RESAMPLES,
        "random_seed": RANDOM_SEED,
        "probability_pooled_skill_gt_zero": float(np.mean(samples > 0)),
        "pooled_skill_quantiles": {
            "0.025": float(np.quantile(samples, 0.025)),
            "0.05": float(np.quantile(samples, 0.05)),
            "0.50": float(np.quantile(samples, 0.50)),
            "0.95": float(np.quantile(samples, 0.95)),
            "0.975": float(np.quantile(samples, 0.975)),
        },
    }


def robustness(
    predictions: pd.DataFrame, summary: pd.DataFrame, include_subperiods: bool
) -> dict[str, Any]:
    losses = compute_losses(predictions)
    candidate = losses[losses["model"].eq(M3)]
    baseline = losses[losses["model"].eq(M0)]
    cell = cell_skill_table(candidate, baseline)
    years = sorted(candidate["origin_date"].dt.year.unique())
    leave_one_year = []
    for year in years:
        mask = candidate["origin_date"].dt.year.ne(year)
        item = filtered_skill(candidate, baseline, mask)
        leave_one_year.append({"removed_year": int(year), **item})
    valid_loo = [item["pooled_skill"] for item in leave_one_year if item["pooled_skill"] is not None]

    nonoverlap = []
    aligned = align_candidate_baseline(candidate, baseline)
    for horizon in HORIZONS:
        horizon_rows = aligned[aligned["horizon_months"].eq(horizon)]
        origins = sorted(horizon_rows["origin_date"].unique())
        for phase in range(horizon):
            chosen = {
                origin
                for origin in origins
                if (
                    pd.Timestamp(origin).year * 12
                    + pd.Timestamp(origin).month
                )
                % horizon
                == phase
            }
            if len(chosen) < 3:
                continue
            subset = horizon_rows[horizon_rows["origin_date"].isin(chosen)]
            skills = []
            for _, group in subset.groupby("direction"):
                base = float(group["baseline_wis"].mean())
                skills.append(1.0 - float(group["candidate_wis"].mean()) / base)
            nonoverlap.append(
                {
                    "horizon_months": horizon,
                    "phase": phase,
                    "n_origins": len(chosen),
                    "pooled_direction_skill": float(np.mean(skills)),
                }
            )

    subperiods = []
    if include_subperiods:
        for name, start, end in FIXED_SUBPERIODS:
            mask = candidate["origin_date"].between(start, end, inclusive="both")
            subperiods.append({"name": name, **filtered_skill(candidate, baseline, mask)})

    return {
        "pooled_skill": float(cell["skill"].mean()),
        "direction_skills": {
            direction: float(group["skill"].mean())
            for direction, group in cell.groupby("direction")
        },
        "worst_cell_skill": float(cell["skill"].min()),
        "mean_absolute_coverage_error": coverage_error(summary, M3),
        "moving_block_bootstrap": moving_block_bootstrap(candidate, baseline),
        "fixed_subperiods": subperiods,
        "leave_one_calendar_year_out": leave_one_year,
        "worst_leave_one_year_out_skill": min(valid_loo) if valid_loo else None,
        "non_overlapping_phases": nonoverlap,
    }


def development_gate(robust: dict[str, Any]) -> dict[str, Any]:
    subperiod_skills = [item["pooled_skill"] for item in robust["fixed_subperiods"]]
    conditions = {
        "pooled_wis_skill_at_least_0.05": robust["pooled_skill"] >= 0.05,
        "low_direction_skill_strictly_positive": robust["direction_skills"]["low"] > 0,
        "high_direction_skill_strictly_positive": robust["direction_skills"]["high"] > 0,
        "worst_horizon_target_skill_at_least_-0.05": robust["worst_cell_skill"] >= -0.05,
        "mean_absolute_coverage_error_at_most_0.10": robust["mean_absolute_coverage_error"] <= 0.10,
        "bootstrap_probability_positive_at_least_0.80": (
            robust["moving_block_bootstrap"]["probability_pooled_skill_gt_zero"] >= 0.80
        ),
        "both_fixed_subperiods_positive": (
            len(subperiod_skills) == 2
            and all(value is not None and value > 0 for value in subperiod_skills)
        ),
        "worst_leave_one_year_out_at_least_-0.05": (
            robust["worst_leave_one_year_out_skill"] is not None
            and robust["worst_leave_one_year_out_skill"] >= -0.05
        ),
    }
    return {"passed": all(conditions.values()), "conditions": conditions}


def later_gate(robust: dict[str, Any]) -> dict[str, Any]:
    conditions = {
        "pooled_skill_strictly_positive": robust["pooled_skill"] > 0,
        "low_direction_skill_nonnegative": robust["direction_skills"]["low"] >= 0,
        "high_direction_skill_nonnegative": robust["direction_skills"]["high"] >= 0,
        "worst_horizon_target_skill_at_least_-0.05": robust["worst_cell_skill"] >= -0.05,
        "mean_absolute_coverage_error_at_most_0.10": robust["mean_absolute_coverage_error"] <= 0.10,
        "worst_leave_one_score_year_out_at_least_-0.05": (
            robust["worst_leave_one_year_out_skill"] is not None
            and robust["worst_leave_one_year_out_skill"] >= -0.05
        ),
    }
    return {"passed": all(conditions.values()), "conditions": conditions}


def generate_core_phase(
    panel: pd.DataFrame,
    phase: str,
    start: pd.Timestamp | None,
    end: pd.Timestamp,
    selected_alpha: float | None = None,
    selected_depth: int | None = None,
) -> tuple[pd.DataFrame, float, int, pd.DataFrame | None]:
    is_development = selected_alpha is None or selected_depth is None
    alphas = LINEAR_ALPHAS if is_development else (selected_alpha,)
    depths = GBR_DEPTHS if is_development else (selected_depth,)
    foundation = generate_foundation_predictions(panel, phase, start, end, alphas, depths)
    variants: pd.DataFrame | None = None
    if is_development:
        selected_alpha, selected_depth, variants = select_variants(foundation)
    assert selected_alpha is not None and selected_depth is not None
    value = generate_value_predictions(panel, phase, start, end, selected_alpha)
    completed = add_selected_aliases_and_ensemble(foundation, selected_alpha, selected_depth)
    completed = pd.concat([completed, value], ignore_index=True)
    return (
        completed.sort_values(
            ["origin_date", "horizon_months", "direction", "model"]
        ).reset_index(drop=True),
        selected_alpha,
        selected_depth,
        variants,
    )


def generate_satellite(
    panel: pd.DataFrame, selected_alpha: float, end: pd.Timestamp
) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    features = (*CORE_FEATURES, SATELLITE_FEATURE)
    origins = score_origins(panel, LATER_START, end)
    origins = origins[origins[SATELLITE_FEATURE].notna()]
    for _, current in origins.iterrows():
        origin = pd.Timestamp(current["origin_date"])
        for horizon in HORIZONS:
            for direction in ("low", "high"):
                target = f"target_{direction}_{horizon}m"
                if pd.isna(current[target]):
                    continue
                train = eligible_training(panel, origin, horizon, direction, features)
                if len(train) < MIN_TRAIN:
                    continue
                for model, model_features in (
                    (S1_PAIRED_CORE, CORE_FEATURES),
                    (S1, features),
                ):
                    raw = predict_linear(
                        train, current, model_features, target, selected_alpha
                    )
                    records.append(
                        prediction_record(
                            "later_satellite",
                            model,
                            current,
                            horizon,
                            direction,
                            float(current[target]),
                            len(train),
                            raw,
                        )
                    )
    return pd.DataFrame(records)


def generate_prospective(
    panel: pd.DataFrame, selected_alpha: float, selected_depth: int
) -> pd.DataFrame:
    snapshots = panel[panel["origin_kind"].eq("cutoff_snapshot")]
    if snapshots.empty:
        return pd.DataFrame()
    current = snapshots.iloc[0]
    origin = pd.Timestamp(current["origin_date"])
    records: list[dict[str, Any]] = []
    component_raw: dict[tuple[int, str, str], np.ndarray] = {}
    for horizon in HORIZONS:
        for direction in ("low", "high"):
            target = f"target_{direction}_{horizon}m"
            train = eligible_training(panel, origin, horizon, direction, CORE_FEATURES)
            if len(train) < MIN_TRAIN:
                continue
            raw_by_model = predict_baselines(train, current, target, horizon)
            raw_by_model[M1_CORE] = predict_linear(
                train, current, CORE_FEATURES, target, selected_alpha
            )
            raw_by_model[M2_CORE] = predict_gbr(train, current, target, selected_depth)
            raw_by_model[M1_V] = predict_linear(
                train, current, VALUE_FEATURES, target, selected_alpha
            )
            for model in (M0, M1_CORE, M2_CORE):
                component_raw[(horizon, direction, model)] = raw_by_model[model]
            raw_by_model[M3] = np.mean(
                [component_raw[(horizon, direction, model)] for model in (M0, M1_CORE, M2_CORE)],
                axis=0,
            )
            for model, raw in raw_by_model.items():
                record = prediction_record(
                    "prospective",
                    model,
                    current,
                    horizon,
                    direction,
                    np.nan,
                    len(train),
                    raw,
                )
                for quantile in QUANTILES:
                    record[f"price_{q_column(quantile)}"] = float(
                        current["origin_price"] * math.exp(record[q_column(quantile)])
                    )
                records.append(record)
    return pd.DataFrame(records)


def save_phase(
    prefix: str, predictions: pd.DataFrame
) -> tuple[dict[str, Path], pd.DataFrame, dict[str, Any]]:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    summary, quantiles, joint, nesting = metrics_tables(predictions)
    losses = compute_losses(predictions)
    m0_losses = losses[losses["model"].eq(M0)]
    cell_tables = []
    for model in sorted(set(predictions["model"]) - {M0}):
        model_losses = losses[losses["model"].eq(model)]
        table = cell_skill_table(model_losses, m0_losses)
        table.insert(0, "model", model)
        cell_tables.append(table)
    cells = pd.concat(cell_tables, ignore_index=True)
    robust = robustness(predictions, summary, include_subperiods=prefix == "development")
    paths = {
        "predictions": EVIDENCE_DIR / f"{prefix}-predictions.csv",
        "summary": EVIDENCE_DIR / f"{prefix}-model-summary.csv",
        "quantiles": EVIDENCE_DIR / f"{prefix}-quantile-metrics.csv",
        "cell_skills": EVIDENCE_DIR / f"{prefix}-cell-skills.csv",
        "joint_coverage": EVIDENCE_DIR / f"{prefix}-joint-coverage.csv",
        "horizon_nesting": EVIDENCE_DIR / f"{prefix}-horizon-nesting.csv",
        "robustness": EVIDENCE_DIR / f"{prefix}-robustness.json",
    }
    predictions.to_csv(paths["predictions"], index=False, date_format="%Y-%m-%d")
    summary.to_csv(paths["summary"], index=False)
    quantiles.to_csv(paths["quantiles"], index=False)
    cells.to_csv(paths["cell_skills"], index=False)
    joint.to_csv(paths["joint_coverage"], index=False)
    nesting.to_csv(paths["horizon_nesting"], index=False)
    write_json(paths["robustness"], robust)
    return paths, summary, robust


def save_satellite(predictions: pd.DataFrame) -> dict[str, Path]:
    if predictions.empty:
        return {}
    paths = {
        "satellite_predictions": EVIDENCE_DIR / "later-satellite-predictions.csv",
        "satellite_summary": EVIDENCE_DIR / "later-satellite-summary.json",
    }
    predictions.to_csv(paths["satellite_predictions"], index=False, date_format="%Y-%m-%d")
    losses = compute_losses(predictions)
    satellite = losses[losses["model"].eq(S1)]
    paired = losses[losses["model"].eq(S1_PAIRED_CORE)]
    cell = cell_skill_table(satellite, paired)
    write_json(
        paths["satellite_summary"],
        {
            "role": "descriptive paired sensitivity only; not part of a gate",
            "selected_core_alpha": None,
            "pooled_skill_of_s1_vs_paired_core": float(cell["skill"].mean()),
            "cell_skills": cell.to_dict(orient="records"),
        },
    )
    return paths


def render_result(
    command: str,
    selected_alpha: float,
    selected_depth: int,
    development: dict[str, Any],
    dev_gate: dict[str, Any],
    later: dict[str, Any] | None,
    later_gate_result: dict[str, Any] | None,
    later_reason: str | None,
    prospective_written: bool,
) -> tuple[str, str]:
    if not dev_gate["passed"]:
        conclusion = "DOES_NOT_SUPPORT"
    elif later is None:
        conclusion = "INSUFFICIENT_EVIDENCE"
    elif later_gate_result is not None and later_gate_result["passed"]:
        conclusion = "SUPPORTS_WITHIN_SCOPE"
    else:
        conclusion = "DOES_NOT_SUPPORT"

    dev_cells = development["cell_skills"]
    strongest = max(dev_cells, key=lambda item: item["skill"])
    weakest = min(dev_cells, key=lambda item: item["skill"])
    lines = [
        "# BTC 多因素估值区间预测结果",
        "",
        f"**结论：`{conclusion}`。**",
        "",
        "本结果只评价月末信息对未来 6/12/18 个月最低与最高路径极值分位数的预测；不评价仓位、费用后收益或相对 buy-and-hold 表现。",
        "",
        "## 固定方法与运行",
        "",
        f"- 命令：`{command}`",
        f"- 开发期全局选择：QuantileRegressor alpha = `{selected_alpha:g}`；GBR max_depth = `{selected_depth}`。",
        "- M3 是 M0、冻结的 M1_CORE、冻结的 M2 同分位数原始预测等权平均，再按预注册顺序做分位数排序与支持集投影。",
        "- 共有 5 个超参数变体进入开发选择；没有按期限、方向或分位数分别选择。",
        "",
        "## 开发证据",
        "",
        f"- M3 equal-cell pooled WIS skill：`{development['pooled_skill']:.6f}`。",
        f"- low/high direction skill：`{development['direction_skills']['low']:.6f}` / `{development['direction_skills']['high']:.6f}`。",
        f"- 最差 cell skill：`{development['worst_cell_skill']:.6f}`；平均绝对覆盖误差：`{development['mean_absolute_coverage_error']:.6f}`。",
        f"- 18 月非循环 moving-block bootstrap 的 P(skill>0)：`{development['moving_block_bootstrap']['probability_pooled_skill_gt_zero']:.6f}`。",
        f"- 最强 cell：{strongest['direction']} {strongest['horizon_months']}m，skill `{strongest['skill']:.6f}`；最强反证 cell：{weakest['direction']} {weakest['horizon_months']}m，skill `{weakest['skill']:.6f}`。",
        f"- 开发门：`{'PASS' if dev_gate['passed'] else 'FAIL'}`。",
        "",
    ]
    if later is not None:
        lines.extend(
            [
                "## Later-era sequential replay",
                "",
                f"- 启封原因：`{later_reason}`；该时期是历史已暴露的 sequential replay，不是 untouched confirmation。",
                f"- M3 pooled skill：`{later['pooled_skill']:.6f}`；平均绝对覆盖误差：`{later['mean_absolute_coverage_error']:.6f}`。",
                f"- later 检查：`{'PASS' if later_gate_result and later_gate_result['passed'] else 'FAIL'}`。",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "## Later-era 状态",
                "",
                "未启封。`development` 命令只运行开发阶段；若开发门失败，仍须以 `later-rejection` 或 `all` 执行一次冻结的后期拒绝检查，但该检查不能救活开发门。",
                "",
            ]
        )
    lines.extend(
        [
            "## 边界",
            "",
            f"- cutoff snapshot prospective forecast：`{'已生成' if prospective_written else '未生成'}`；永不参与上述评分。",
            "- 当前版本历史只能支持 current-vintage sequential replay，不能恢复供应商全部历史修订。",
            "- 该研究不产生策略、订单、仓位、交易成本或 Demo/产品授权。",
            "- 真正独立确认需要模型冻结后的未来数据。",
            "",
        ]
    )
    return conclusion, "\n".join(lines)


def phase_loss_snapshot(predictions: pd.DataFrame, robust: dict[str, Any]) -> dict[str, Any]:
    cells = cell_skill_table(
        compute_losses(predictions[predictions["model"].eq(M3)]),
        compute_losses(predictions[predictions["model"].eq(M0)]),
    )
    return {**robust, "cell_skills": cells.to_dict(orient="records")}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--phase",
        choices=("development", "later-rejection", "all"),
        default="development",
        help=(
            "development stops after the frozen gate; all always opens later, labeled "
            "as evaluation after a pass or confirmation-of-rejection after a failure; "
            "later-rejection explicitly opens later only after a failed gate"
        ),
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="validate frozen configuration and input identity without fitting or scoring",
    )
    parser.add_argument("--panel", type=Path, default=None)
    parser.add_argument("--data-manifest", type=Path, default=DATA_MANIFEST_PATH)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    checkpoint = load_checkpoint(CHECKPOINT_PATH)
    manifest = json.loads(args.data_manifest.read_text(encoding="utf-8"))
    panel_path = manifest_panel_path(manifest, args.panel)
    validate_frozen_identities(checkpoint, args.data_manifest, panel_path)
    panel = read_panel(panel_path, checkpoint)
    if args.validate_only:
        print(
            canonical_json(
                {
                    "status": "VALID",
                    "models_run": False,
                    "checkpoint_version": checkpoint["checkpoint_version"],
                    "panel_sha256": sha256_file(panel_path),
                    "study_py_sha256": sha256_file(Path(__file__).resolve()),
                }
            ),
            end="",
        )
        return

    development_predictions, selected_alpha, selected_depth, variants = generate_core_phase(
        panel,
        phase="development",
        start=None,
        end=DEVELOPMENT_END,
    )
    assert variants is not None
    development_paths, development_summary, development_robust = save_phase(
        "development", development_predictions
    )
    variants_path = EVIDENCE_DIR / "development-variant-selection.csv"
    variants.to_csv(variants_path, index=False)
    development_snapshot = phase_loss_snapshot(
        development_predictions, development_robust
    )
    dev_gate = development_gate(development_snapshot)
    gate_path = EVIDENCE_DIR / "development-gate.json"
    write_json(gate_path, dev_gate)

    later_opened = False
    later_reason: str | None = None
    later_predictions: pd.DataFrame | None = None
    later_paths: dict[str, Path] = {}
    later_snapshot: dict[str, Any] | None = None
    later_gate_result: dict[str, Any] | None = None
    satellite_paths: dict[str, Path] = {}

    if args.phase == "all" and dev_gate["passed"]:
        later_opened = True
        later_reason = "development_gate_passed"
    elif args.phase == "all":
        later_opened = True
        later_reason = "automatic_confirmation_of_rejection"
    elif args.phase == "later-rejection":
        if dev_gate["passed"]:
            raise ValueError(
                "Development gate passed; --phase later-rejection is invalid. Use --phase all."
            )
        later_opened = True
        later_reason = "explicit_confirmation_of_rejection"

    if later_opened:
        later_predictions, _, _, _ = generate_core_phase(
            panel,
            phase="later",
            start=LATER_START,
            end=pd.Timestamp(checkpoint["cutoff"]),
            selected_alpha=selected_alpha,
            selected_depth=selected_depth,
        )
        later_paths, later_summary, later_robust = save_phase(
            "later", later_predictions
        )
        later_snapshot = phase_loss_snapshot(later_predictions, later_robust)
        later_gate_result = later_gate(later_snapshot)
        write_json(EVIDENCE_DIR / "later-gate.json", later_gate_result)

        if dev_gate["passed"]:
            satellite = generate_satellite(
                panel, selected_alpha, pd.Timestamp(checkpoint["cutoff"])
            )
            satellite_paths = save_satellite(satellite)
            if "satellite_summary" in satellite_paths:
                satellite_summary = json.loads(
                    satellite_paths["satellite_summary"].read_text(encoding="utf-8")
                )
                satellite_summary["selected_core_alpha"] = selected_alpha
                write_json(satellite_paths["satellite_summary"], satellite_summary)

    prospective_path: Path | None = None
    # A prospective range is emitted only after the later era has legitimately
    # opened and the core passed; a failed model is not turned into a current call.
    if (
        later_opened
        and dev_gate["passed"]
        and later_gate_result is not None
        and later_gate_result["passed"]
    ):
        prospective = generate_prospective(panel, selected_alpha, selected_depth)
        if not prospective.empty:
            prospective_path = EVIDENCE_DIR / "cutoff-prospective-forecast.csv"
            prospective.to_csv(prospective_path, index=False, date_format="%Y-%m-%d")

    command = "python study.py " + " ".join(sys.argv[1:])
    conclusion, result_text = render_result(
        command,
        selected_alpha,
        selected_depth,
        development_snapshot,
        dev_gate,
        later_snapshot,
        later_gate_result,
        later_reason,
        prospective_path is not None,
    )
    RESULT_PATH.write_text(result_text, encoding="utf-8")

    artifact_paths: dict[str, Path] = {
        **{f"development_{key}": value for key, value in development_paths.items()},
        "development_variants": variants_path,
        "development_gate": gate_path,
        **{f"later_{key}": value for key, value in later_paths.items()},
        **satellite_paths,
        "result": RESULT_PATH,
    }
    if later_gate_result is not None:
        artifact_paths["later_gate"] = EVIDENCE_DIR / "later-gate.json"
    if prospective_path is not None:
        artifact_paths["prospective"] = prospective_path
    run_manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": command,
        "phase_requested": args.phase,
        "later_opened": later_opened,
        "later_open_reason": later_reason,
        "research_type": "PREDICTIVE",
        "conclusion": conclusion,
        "selected_hyperparameters": {
            "linear_alpha": selected_alpha,
            "gbr_max_depth": selected_depth,
        },
        "all_five_variants": variants.to_dict(orient="records"),
        "development_gate": dev_gate,
        "later_gate": later_gate_result,
        "identity": {
            "panel_path": str(panel_path),
            "panel_sha256": sha256_file(panel_path),
            "data_manifest_sha256": sha256_file(args.data_manifest),
            "checkpoint_sha256": sha256_file(CHECKPOINT_PATH),
            "study_py_sha256": sha256_file(Path(__file__).resolve()),
        },
        "artifacts": {
            name: {
                "path": str(path.relative_to(STUDY_DIR)),
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for name, path in sorted(artifact_paths.items())
        },
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "limits": [
            "current-vintage sequential replay, not a full point-in-time archive",
            "predictive range evidence only; no strategy or trading return",
            "cutoff snapshot is prospective and never scored",
        ],
    }
    run_manifest_path = EVIDENCE_DIR / "run-manifest.json"
    write_json(run_manifest_path, run_manifest)
    print(
        canonical_json(
            {
                "conclusion": conclusion,
                "development_gate_passed": dev_gate["passed"],
                "later_opened": later_opened,
                "selected_alpha": selected_alpha,
                "selected_depth": selected_depth,
                "result": str(RESULT_PATH),
                "run_manifest": str(run_manifest_path),
            }
        ),
        end="",
    )


if __name__ == "__main__":
    main()
