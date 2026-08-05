from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import statistics
import zipfile
from datetime import datetime, timezone
from pathlib import Path


DAY_MS = 24 * 60 * 60 * 1000
WARMUP_START_MS = int(datetime(2017, 8, 17, tzinfo=timezone.utc).timestamp() * 1000)
PHASES = {
    "development": (
        int(datetime(2018, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2022, 2, 4, tzinfo=timezone.utc).timestamp() * 1000),
    ),
    "evaluation": (
        int(datetime(2022, 2, 4, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
    ),
    "confirmation": (
        int(datetime(2025, 1, 1, tzinfo=timezone.utc).timestamp() * 1000),
        int(datetime(2026, 7, 1, tzinfo=timezone.utc).timestamp() * 1000),
    ),
}
EXPECTED_MANIFEST_END = {
    phase: datetime.fromtimestamp(end / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")
    for phase, (_, end) in PHASES.items()
}
EWMA_DECAYS = (0.94, 0.97)
EWMA_INITIAL_RETURNS = 60
RISK_TARGET = 0.40
MAXIMUM_WEIGHT = 1.0
ABSOLUTE_ALLOCATION_BAND = 0.10
COSTS = {
    "favorable": {"fee": 0.0010, "adverse_execution": 0.0002, "total": 0.0012},
    "base": {"fee": 0.0010, "adverse_execution": 0.0005, "total": 0.0015},
    "stress": {"fee": 0.0010, "adverse_execution": 0.0010, "total": 0.0020},
}
BOOTSTRAP_DRAWS = 2000
BOOTSTRAP_BLOCK_DAYS = 30
BOOTSTRAP_SEED = 20260723


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def to_iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_timestamp(value: int) -> int:
    return value // 1000 if value > 100_000_000_000_000 else value


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_digest(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_self_digest(value: dict[str, object], label: str) -> None:
    expected = canonical_digest(
        {key: item for key, item in value.items() if key not in {"generated_at", "content_digest"}}
    )
    if value.get("content_digest") != expected:
        raise RuntimeError(f"{label} content digest is invalid")


def command_lock(args: argparse.Namespace) -> None:
    manifest_path = Path(args.manifest)
    manifest = read_json(manifest_path)
    if manifest.get("phase") != args.phase:
        raise RuntimeError("manifest phase does not match lock phase")
    value = {
        "schema_version": 1,
        "created_at": utc_now(),
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(Path(args.checkpoint)),
        "manifest_sha256": sha256_path(manifest_path),
        "manifest_content_identity": manifest["content_identity"],
        "study_sha256": sha256_path(Path(__file__)),
        "rule_state": "FROZEN_BEFORE_PRICE_RESULT",
    }
    value["content_digest"] = canonical_digest({key: item for key, item in value.items() if key != "created_at"})
    write_json(Path(args.output), value)
    print(json.dumps(value))


def validate_lock(lock_path: Path, checkpoint_path: Path, manifest_path: Path, phase: str) -> dict[str, object]:
    lock = read_json(lock_path)
    expected = {
        "phase": phase,
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "manifest_sha256": sha256_path(manifest_path),
        "study_sha256": sha256_path(Path(__file__)),
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock mismatch for {key}: expected {value}, found {lock.get(key)}")
    manifest = read_json(manifest_path)
    if lock.get("manifest_content_identity") != manifest.get("content_identity"):
        raise RuntimeError("manifest content identity changed after lock")
    return lock


def read_archive(path: Path, boundary_exit_timestamp: int) -> tuple[list[tuple[int, dict[str, float]]], int]:
    rows: list[tuple[int, dict[str, float]]] = []
    malformed = 0
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise RuntimeError(f"expected one CSV in {path}, found {names}")
        with archive.open(names[0]) as raw:
            for line_number, line in enumerate(raw, start=1):
                row = next(csv.reader([line.decode("utf-8")]))
                if not row:
                    malformed += 1
                    continue
                try:
                    timestamp = normalize_timestamp(int(row[0]))
                except (ValueError, IndexError):
                    if line_number == 1 and row[0].strip().lower() in {"open_time", "open time"}:
                        continue
                    malformed += 1
                    continue
                try:
                    if timestamp == boundary_exit_timestamp:
                        # The official daily object contains a full bar, but this
                        # phase is permitted to parse only its end-exclusive open.
                        values = {
                            "open": float(row[1]),
                            "high": math.nan,
                            "low": math.nan,
                            "close": math.nan,
                            "base_volume": math.nan,
                            "close_time": math.nan,
                            "quote_volume": math.nan,
                            "trades": math.nan,
                        }
                    else:
                        close_time = normalize_timestamp(int(row[6]))
                        values = {
                            "open": float(row[1]),
                            "high": float(row[2]),
                            "low": float(row[3]),
                            "close": float(row[4]),
                            "base_volume": float(row[5]),
                            "close_time": float(close_time),
                            "quote_volume": float(row[7]),
                            "trades": float(row[8]),
                        }
                except (ValueError, IndexError):
                    malformed += 1
                    continue
                rows.append((timestamp, values))
    return rows, malformed


def add_unique(target: dict[int, dict[str, float]], timestamp: int, row: dict[str, float]) -> None:
    if timestamp in target:
        if target[timestamp] != row:
            raise RuntimeError(f"conflicting duplicate kline at {to_iso(timestamp)}")
        return
    target[timestamp] = row


def validate_manifest(manifest: dict[str, object], phase: str) -> None:
    expected = {
        "phase": phase,
        "symbol": "BTCUSDT",
        "interval": "1d",
        "required_start": "2017-08-17T00:00:00Z",
        "required_end_inclusive": EXPECTED_MANIFEST_END[phase],
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise RuntimeError(f"manifest {key} differs from checkpoint: expected {value}, found {manifest.get(key)}")


def load_inputs(cache: Path, manifest_path: Path, phase: str) -> tuple[dict[int, dict[str, float]], dict[str, object]]:
    manifest = read_json(manifest_path)
    validate_manifest(manifest, phase)
    _, phase_end = PHASES[phase]
    bars: dict[int, dict[str, float]] = {}
    malformed_rows = 0
    invalid_rows = 0
    invalid_close_time_rows = 0
    for item in manifest["archives"]:
        path = cache / item["cache_relative_path"]
        if not path.exists() or sha256_path(path) != item["sha256"]:
            raise RuntimeError(f"archive identity mismatch: {path}")
        rows, malformed = read_archive(path, phase_end)
        malformed_rows += malformed
        for timestamp, row in rows:
            boundary_exit_bar = timestamp == phase_end
            if boundary_exit_bar:
                # The end-exclusive archive is present only to provide its open
                # liquidation price. Its still-unneeded close/path fields cannot
                # affect a phase result or diagnostic.
                valid = math.isfinite(row["open"]) and row["open"] > 0 and timestamp % DAY_MS == 0
            else:
                finite = all(math.isfinite(value) for value in row.values())
                valid = (
                    finite
                    and min(row["open"], row["high"], row["low"], row["close"]) > 0
                    and row["high"] >= max(row["open"], row["close"])
                    and row["low"] <= min(row["open"], row["close"])
                    and min(row["base_volume"], row["quote_volume"], row["trades"]) >= 0
                    and timestamp % DAY_MS == 0
                )
            if not valid:
                invalid_rows += 1
            if not boundary_exit_bar and int(row["close_time"]) not in {timestamp + DAY_MS - 1, timestamp + DAY_MS}:
                invalid_close_time_rows += 1
            add_unique(bars, timestamp, row)

    required = list(range(WARMUP_START_MS, phase_end + DAY_MS, DAY_MS))
    missing = [timestamp for timestamp in required if timestamp not in bars]
    quality = {
        "status": "PASS"
        if not manifest.get("missing_archives")
        and malformed_rows == 0
        and invalid_rows == 0
        and invalid_close_time_rows == 0
        and not missing
        else "FAIL",
        "archives": len(manifest["archives"]),
        "manifest_missing_archives": len(manifest.get("missing_archives", [])),
        "loaded_unique_bars": len(bars),
        "required_bars": len(required),
        "missing_required_bars": len(missing),
        "first_missing_required_bar": to_iso(missing[0]) if missing else None,
        "malformed_rows": malformed_rows,
        "invalid_rows": invalid_rows,
        "invalid_close_time_rows": invalid_close_time_rows,
        "first_loaded_bar": to_iso(min(bars)) if bars else None,
        "last_loaded_bar": to_iso(max(bars)) if bars else None,
    }
    return bars, quality


def initial_ewma(returns: list[float], decay: float) -> float:
    if len(returns) != EWMA_INITIAL_RETURNS:
        raise ValueError("EWMA initialization requires exactly 60 returns")
    raw_weights = [(1.0 - decay) * decay ** (len(returns) - 1 - index) for index in range(len(returns))]
    denominator = sum(raw_weights)
    return sum(weight * value * value for weight, value in zip(raw_weights, returns)) / denominator


def build_targets(bars: dict[int, dict[str, float]], phase_end: int) -> tuple[dict[int, float], dict[str, object]]:
    close_dates = list(range(WARMUP_START_MS, phase_end, DAY_MS))
    log_returns: list[float] = []
    variances: dict[float, float] = {}
    targets: dict[int, float] = {}
    realized_volatilities: list[float] = []
    for index in range(1, len(close_dates)):
        timestamp = close_dates[index]
        previous = close_dates[index - 1]
        value = math.log(bars[timestamp]["close"] / bars[previous]["close"])
        log_returns.append(value)
        if len(log_returns) == EWMA_INITIAL_RETURNS:
            variances = {decay: initial_ewma(log_returns, decay) for decay in EWMA_DECAYS}
        elif len(log_returns) > EWMA_INITIAL_RETURNS:
            for decay in EWMA_DECAYS:
                variances[decay] = decay * variances[decay] + (1.0 - decay) * value * value
        else:
            continue
        realized = math.sqrt(365.0 * max(variances.values()))
        if not math.isfinite(realized) or realized < 0:
            raise RuntimeError(f"non-finite realized volatility at {to_iso(timestamp)}")
        weight = MAXIMUM_WEIGHT if realized == 0 else min(MAXIMUM_WEIGHT, RISK_TARGET / realized)
        targets[timestamp + DAY_MS] = weight
        realized_volatilities.append(realized)
    return targets, {
        "first_target_open": to_iso(min(targets)) if targets else None,
        "last_target_open": to_iso(max(targets)) if targets else None,
        "target_observations": len(targets),
        "minimum_realized_volatility": min(realized_volatilities) if realized_volatilities else None,
        "maximum_realized_volatility": max(realized_volatilities) if realized_volatilities else None,
        "mean_realized_volatility": statistics.fmean(realized_volatilities) if realized_volatilities else None,
    }


def rebalance_after_cost(
    cash: float,
    quantity: float,
    price: float,
    target_weight: float,
    cost_rate: float,
) -> tuple[float, float, dict[str, float]]:
    if not 0.0 <= target_weight <= 1.0 or not math.isfinite(target_weight):
        raise ValueError(f"invalid target weight {target_weight}")
    pre_notional = quantity * price
    pre_equity = cash + pre_notional
    if pre_equity <= 0:
        raise RuntimeError("non-positive equity before rebalance")
    current_weight = pre_notional / pre_equity
    if target_weight >= current_weight:
        post_notional = target_weight * (pre_equity + cost_rate * pre_notional) / (1.0 + target_weight * cost_rate)
    else:
        post_notional = target_weight * (pre_equity - cost_rate * pre_notional) / (1.0 - target_weight * cost_rate)
    traded_notional = abs(post_notional - pre_notional)
    cost = cost_rate * traded_notional
    post_equity = pre_equity - cost
    post_cash = post_equity - post_notional
    if post_cash < -1e-12 or post_notional < -1e-12:
        raise RuntimeError("rebalance produced an infeasible cash or BTC balance")
    post_cash = max(0.0, post_cash)
    post_notional = max(0.0, post_notional)
    post_quantity = post_notional / price
    post_weight = post_notional / post_equity if post_equity > 0 else 0.0
    if abs(post_weight - target_weight) > 1e-10:
        raise RuntimeError("cost-aware rebalance did not reach the target weight")
    return post_cash, post_quantity, {
        "pre_equity": pre_equity,
        "pre_weight": current_weight,
        "post_equity": post_equity,
        "post_weight": post_weight,
        "traded_notional": traded_notional,
        "turnover_fraction": traded_notional / pre_equity,
        "cost": cost,
    }


def segment_name(phase: str, timestamp: int) -> str:
    value = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
    if phase == "development":
        return str(value.year) if value.year <= 2021 else "development_tail_2022"
    if phase == "evaluation":
        return "2022_remainder" if value.year == 2022 else str(value.year)
    return "2025" if value.year == 2025 else "2026H1"


def maximum_drawdown(equity_path: list[float]) -> float:
    peak = equity_path[0]
    drawdown = 0.0
    for equity in equity_path:
        peak = max(peak, equity)
        drawdown = min(drawdown, equity / peak - 1.0)
    return drawdown


def summarize_returns(
    phase: str,
    daily_returns: list[dict[str, float | int]],
    equity_path: list[float],
    turnover: float,
    average_exposure: float,
) -> dict[str, object]:
    values = [float(item["return"]) for item in daily_returns]
    if not values or any(not math.isfinite(value) or value <= -1.0 for value in values):
        raise RuntimeError("invalid daily return series")
    elapsed_days = len(values)
    final_multiple = math.prod(1.0 + value for value in values)
    total_return = final_multiple - 1.0
    cagr = final_multiple ** (365.0 / elapsed_days) - 1.0
    volatility = statistics.stdev(values) * math.sqrt(365.0) if len(values) > 1 else None
    sharpe = statistics.fmean(values) / statistics.stdev(values) * math.sqrt(365.0) if len(values) > 1 and statistics.stdev(values) > 0 else None
    drawdown = maximum_drawdown(equity_path)
    calmar = cagr / abs(drawdown) if drawdown < 0 else None
    tail_count = max(1, math.ceil(0.05 * len(values)))
    expected_shortfall = statistics.fmean(sorted(values)[:tail_count])
    grouped: dict[str, list[float]] = {}
    for item in daily_returns:
        grouped.setdefault(segment_name(phase, int(item["timestamp"])), []).append(float(item["return"]))
    segment_returns = {
        key: math.prod(1.0 + value for value in segment) - 1.0 for key, segment in sorted(grouped.items())
    }
    return {
        "days": elapsed_days,
        "total_return": total_return,
        "cagr": cagr,
        "annualized_volatility": volatility,
        "sharpe": sharpe,
        "maximum_drawdown": drawdown,
        "calmar": calmar,
        "expected_shortfall_5pct_daily": expected_shortfall,
        "positive_day_fraction": sum(value > 0 for value in values) / len(values),
        "turnover": turnover,
        "annualized_turnover": turnover * 365.0 / elapsed_days,
        "average_pre_return_btc_exposure": average_exposure,
        "segment_returns": segment_returns,
    }


def public_daily_returns(values: list[tuple[int, float]]) -> list[dict[str, object]]:
    return [{"period_start": to_iso(timestamp), "return": value} for timestamp, value in values]


def simulate_candidate(
    phase: str,
    bars: dict[int, dict[str, float]],
    targets: dict[int, float],
    cost_name: str,
) -> dict[str, object]:
    start, end = PHASES[phase]
    cost_rate = COSTS[cost_name]["total"]
    days = list(range(start, end, DAY_MS))
    if start not in targets:
        raise RuntimeError("phase start has no lagged target")
    cash = 1.0
    quantity = 0.0
    turnover = 0.0
    total_cost = 0.0
    actions: list[dict[str, object]] = []
    equity_path = [1.0]

    def trade(timestamp: int, target: float, reason: str) -> None:
        nonlocal cash, quantity, turnover, total_cost
        price = bars[timestamp]["open"]
        cash, quantity, detail = rebalance_after_cost(cash, quantity, price, target, cost_rate)
        turnover += detail["turnover_fraction"]
        total_cost += detail["cost"]
        actions.append(
            {
                "timestamp": to_iso(timestamp),
                "reason": reason,
                "price": price,
                "target_weight": target,
                **detail,
                "daily_quote_volume": None
                if reason == "phase_end_liquidation"
                else bars[timestamp]["quote_volume"],
            }
        )

    last_target = targets[start]
    trade(start, last_target, "phase_initial")
    equity_path.append(cash + quantity * bars[start]["open"])
    metric_previous_equity = 1.0
    daily: list[tuple[int, float]] = []
    exposures: list[float] = []
    theoretical_weights: list[float] = []
    band_rebalances = 0
    exact_band_non_actions = 0
    for day in days:
        price = bars[day]["open"]
        current_equity = cash + quantity * price
        exposure = quantity * price / current_equity
        exposures.append(exposure)
        theoretical_weights.append(targets[day])
        next_day = day + DAY_MS
        next_price = bars[next_day]["open"]
        pre_action_equity = cash + quantity * next_price
        equity_path.append(pre_action_equity)
        if next_day == end:
            trade(next_day, 0.0, "phase_end_liquidation")
        else:
            next_target = targets[next_day]
            target_change = abs(next_target - last_target)
            if target_change > ABSOLUTE_ALLOCATION_BAND:
                trade(next_day, next_target, "allocation_band")
                last_target = next_target
                band_rebalances += 1
            elif target_change == ABSOLUTE_ALLOCATION_BAND:
                exact_band_non_actions += 1
        post_action_equity = cash + quantity * next_price
        equity_path.append(post_action_equity)
        daily_return = post_action_equity / metric_previous_equity - 1.0
        daily.append((day, daily_return))
        metric_previous_equity = post_action_equity

    daily_payload = [{"timestamp": timestamp, "return": value} for timestamp, value in daily]
    average_exposure = statistics.fmean(exposures)
    metrics = summarize_returns(phase, daily_payload, equity_path, turnover, average_exposure)
    if abs(metrics["total_return"] - (metric_previous_equity - 1.0)) > 1e-10:
        raise RuntimeError("ledger return and compounded daily returns differ")
    return {
        "cost_scenario": cost_name,
        "cost_rate_per_unit_turnover": cost_rate,
        "metrics": metrics,
        "rebalance_events_including_initial": 1 + band_rebalances,
        "allocation_band_rebalances": band_rebalances,
        "terminal_liquidation": True,
        "exact_10pp_changes_not_traded": exact_band_non_actions,
        "total_cost_on_initial_capital": total_cost,
        "fee_cost_on_initial_capital": total_cost * COSTS[cost_name]["fee"] / cost_rate,
        "adverse_execution_cost_on_initial_capital": total_cost * COSTS[cost_name]["adverse_execution"] / cost_rate,
        "minimum_nonterminal_action_daily_quote_volume": min(
            action["daily_quote_volume"] for action in actions if action["daily_quote_volume"] is not None
        ),
        "actions": actions,
        "daily_returns": public_daily_returns(daily),
        "exposure_summary": {
            "minimum": min(exposures),
            "maximum": max(exposures),
            "mean": average_exposure,
            "mean_theoretical": statistics.fmean(theoretical_weights),
        },
    }


def simulate_buy_and_hold(phase: str, bars: dict[int, dict[str, float]], cost_name: str) -> dict[str, object]:
    start, end = PHASES[phase]
    cost_rate = COSTS[cost_name]["total"]
    cash, quantity, initial = rebalance_after_cost(1.0, 0.0, bars[start]["open"], 1.0, cost_rate)
    turnover = initial["turnover_fraction"]
    total_cost = initial["cost"]
    equity_path = [1.0, initial["post_equity"]]
    previous_metric_equity = 1.0
    daily: list[tuple[int, float]] = []
    for day in range(start, end, DAY_MS):
        next_day = day + DAY_MS
        price = bars[next_day]["open"]
        pre_equity = cash + quantity * price
        equity_path.append(pre_equity)
        if next_day == end:
            cash, quantity, terminal = rebalance_after_cost(cash, quantity, price, 0.0, cost_rate)
            turnover += terminal["turnover_fraction"]
            total_cost += terminal["cost"]
        post_equity = cash + quantity * price
        equity_path.append(post_equity)
        daily.append((day, post_equity / previous_metric_equity - 1.0))
        previous_metric_equity = post_equity
    payload = [{"timestamp": timestamp, "return": value} for timestamp, value in daily]
    metrics = summarize_returns(phase, payload, equity_path, turnover, 1.0)
    return {
        "cost_scenario": cost_name,
        "metrics": metrics,
        "total_cost_on_initial_capital": total_cost,
        "daily_returns": public_daily_returns(daily),
    }


def simulate_equal_average_exposure(
    phase: str,
    bars: dict[int, dict[str, float]],
    weight: float,
) -> dict[str, object]:
    start, end = PHASES[phase]
    equity = 1.0
    equity_path = [equity]
    daily: list[tuple[int, float]] = []
    for day in range(start, end, DAY_MS):
        btc_return = bars[day + DAY_MS]["open"] / bars[day]["open"] - 1.0
        value = weight * btc_return
        equity *= 1.0 + value
        equity_path.append(equity)
        daily.append((day, value))
    payload = [{"timestamp": timestamp, "return": value} for timestamp, value in daily]
    return {
        "definition": "daily constant exposure equal to the base candidate mean pre-return BTC exposure; zero costs",
        "fixed_weight": weight,
        "metrics": summarize_returns(phase, payload, equity_path, 0.0, weight),
        "daily_returns": public_daily_returns(daily),
    }


def paired_block_bootstrap(candidate: list[dict[str, object]], baseline: list[dict[str, object]]) -> dict[str, object]:
    if len(candidate) != len(baseline):
        raise RuntimeError("paired bootstrap series have different lengths")
    differences = [
        math.log1p(float(left["return"])) - math.log1p(float(right["return"]))
        for left, right in zip(candidate, baseline)
    ]
    count = len(differences)
    rng = random.Random(BOOTSTRAP_SEED)
    sampled_means: list[float] = []
    for _ in range(BOOTSTRAP_DRAWS):
        sample: list[float] = []
        while len(sample) < count:
            start = rng.randrange(count)
            sample.extend(differences[(start + offset) % count] for offset in range(BOOTSTRAP_BLOCK_DAYS))
        sampled_means.append(statistics.fmean(sample[:count]))
    ordered = sorted(sampled_means)
    return {
        "method": "paired circular moving-block bootstrap of daily log-return differences",
        "block_days": BOOTSTRAP_BLOCK_DAYS,
        "draws": BOOTSTRAP_DRAWS,
        "seed": BOOTSTRAP_SEED,
        "observed_mean_daily_log_return_difference": statistics.fmean(differences),
        "probability_candidate_mean_difference_positive": sum(value > 0 for value in sampled_means) / len(sampled_means),
        "p10_mean_daily_log_return_difference": ordered[int(0.10 * (len(ordered) - 1))],
        "p90_mean_daily_log_return_difference": ordered[int(0.90 * (len(ordered) - 1))],
    }


def metric_difference(candidate: dict[str, object], baseline: dict[str, object], key: str) -> float | None:
    left = candidate.get(key)
    right = baseline.get(key)
    if left is None or right is None:
        return None
    return float(left) - float(right)


def validate_prior_authorization(
    phase: str,
    manifest_path: Path,
    gate_path: Path,
    result_path: Path,
) -> None:
    expected_prior = "development" if phase == "evaluation" else "evaluation"
    gate = read_json(gate_path)
    result = read_json(result_path)
    verify_self_digest(gate, f"{expected_prior} gate")
    verify_self_digest(result, f"{expected_prior} result")
    if (
        not gate.get("holdout_authorized")
        or gate.get("phase") != expected_prior
        or result.get("phase") != expected_prior
    ):
        raise RuntimeError(f"authorization does not release {phase}")
    if gate.get("input_content_digest") != result.get("content_digest"):
        raise RuntimeError("prior gate is not bound to the supplied result")
    if gate.get("study_sha256") != sha256_path(Path(__file__)):
        raise RuntimeError("study implementation changed after the prior gate")
    manifest_authorization = read_json(manifest_path).get("authorization") or {}
    expected_manifest_binding = {
        "gate_sha256": sha256_path(gate_path),
        "gate_content_digest": gate.get("content_digest"),
        "result_sha256": sha256_path(result_path),
        "result_content_digest": result.get("content_digest"),
    }
    for key, value in expected_manifest_binding.items():
        if manifest_authorization.get(key) != value:
            raise RuntimeError(f"manifest authorization mismatch for {key}")


def command_analyze(args: argparse.Namespace) -> None:
    phase = args.phase
    manifest_path = Path(args.manifest)
    checkpoint_path = Path(args.checkpoint)
    lock = validate_lock(Path(args.lock), checkpoint_path, manifest_path, phase)
    if phase != "development":
        if not args.authorization or not args.authorization_result:
            raise RuntimeError(f"{phase} analysis requires the prior gate and bound result")
        validate_prior_authorization(
            phase, manifest_path, Path(args.authorization), Path(args.authorization_result)
        )

    bars, quality = load_inputs(Path(args.cache_dir).resolve(), manifest_path, phase)
    _, phase_end = PHASES[phase]
    targets: dict[int, float] = {}
    target_summary: dict[str, object] = {}
    scenarios: dict[str, object] = {}
    buy_and_hold: dict[str, object] = {}
    primary_baseline: dict[str, object] | None = None
    comparison: dict[str, object] | None = None
    if quality["status"] == "PASS":
        targets, target_summary = build_targets(bars, phase_end)
        for cost_name in COSTS:
            scenarios[cost_name] = simulate_candidate(phase, bars, targets, cost_name)
            buy_and_hold[cost_name] = simulate_buy_and_hold(phase, bars, cost_name)
        base_candidate = scenarios["base"]
        primary_baseline = simulate_equal_average_exposure(
            phase, bars, base_candidate["metrics"]["average_pre_return_btc_exposure"]
        )
        candidate_metrics = base_candidate["metrics"]
        baseline_metrics = primary_baseline["metrics"]
        bootstrap = paired_block_bootstrap(base_candidate["daily_returns"], primary_baseline["daily_returns"])
        comparison = {
            "candidate_minus_equal_average_exposure": {
                "total_return": metric_difference(candidate_metrics, baseline_metrics, "total_return"),
                "cagr": metric_difference(candidate_metrics, baseline_metrics, "cagr"),
                "sharpe": metric_difference(candidate_metrics, baseline_metrics, "sharpe"),
                "calmar": metric_difference(candidate_metrics, baseline_metrics, "calmar"),
            },
            "base_candidate_minus_base_buy_and_hold_maximum_drawdown": metric_difference(
                candidate_metrics, buy_and_hold["base"]["metrics"], "maximum_drawdown"
            ),
            "paired_block_bootstrap": bootstrap,
        }

    manifest = read_json(manifest_path)
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "phase": phase,
        "period": {"start": to_iso(PHASES[phase][0]), "end_exclusive": to_iso(PHASES[phase][1])},
        "data_quality": quality,
        "target_summary": target_summary,
        "scenarios": scenarios,
        "primary_baseline": primary_baseline,
        "secondary_buy_and_hold": buy_and_hold,
        "comparison": comparison,
        "rules": {
            "risk_target": RISK_TARGET,
            "maximum_weight": MAXIMUM_WEIGHT,
            "ewma_decays": list(EWMA_DECAYS),
            "ewma_initial_returns": EWMA_INITIAL_RETURNS,
            "annualization_days": 365,
            "absolute_allocation_band_strictly_greater_than": ABSOLUTE_ALLOCATION_BAND,
            "costs": COSTS,
            "cash_return": 0.0,
            "action_timing": "completed UTC day close forms target; next UTC day open executes without an extra lag",
            "band_reference": "most recent triggered theoretical target, not current drifted weight",
        },
        "pre_result_lock_content_digest": lock["content_digest"],
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "manifest_sha256": sha256_path(manifest_path),
        "manifest_content_identity": manifest["content_identity"],
        "study_sha256": sha256_path(Path(__file__)),
        "product_effects": "NONE",
    }
    output["content_digest"] = canonical_digest({key: value for key, value in output.items() if key != "generated_at"})
    write_json(Path(args.output), output)
    summary = {"phase": phase, "data": quality["status"], "content_digest": output["content_digest"]}
    if quality["status"] == "PASS":
        summary.update(
            {
                "base_total_return": scenarios["base"]["metrics"]["total_return"],
                "stress_cagr": scenarios["stress"]["metrics"]["cagr"],
                "eqavg_total_return": primary_baseline["metrics"]["total_return"],
            }
        )
    print(json.dumps(summary))


def finite_at_least(value: float | None, threshold: float) -> bool:
    return value is not None and math.isfinite(value) and value >= threshold


def finite_greater(value: float | None, threshold: float) -> bool:
    return value is not None and math.isfinite(value) and value > threshold


def qualify_result(result: dict[str, object], phase: str, evaluation: dict[str, object] | None) -> tuple[dict[str, bool], str, bool]:
    if result["data_quality"]["status"] != "PASS":
        return {"data_quality": False}, "INSUFFICIENT_EVIDENCE_STOP", False
    base = result["scenarios"]["base"]["metrics"]
    stress = result["scenarios"]["stress"]["metrics"]
    bnh = result["secondary_buy_and_hold"]["base"]["metrics"]
    diff = result["comparison"]["candidate_minus_equal_average_exposure"]
    bootstrap_probability = result["comparison"]["paired_block_bootstrap"][
        "probability_candidate_mean_difference_positive"
    ]
    checks = {
        "data_quality": True,
        "base_total_return": base["total_return"] >= 0 if phase == "confirmation" else base["total_return"] > 0,
        "stress_total_return": stress["total_return"] >= 0 if phase == "confirmation" else stress["total_return"] > 0,
        "base_total_return_strictly_exceeds_eqavg": finite_greater(diff["total_return"], 0.0),
        "cagr_advantage_at_least_1pp": finite_at_least(diff["cagr"], 0.01),
        "sharpe_advantage_at_least_0_10": finite_at_least(diff["sharpe"], 0.10),
        "calmar_advantage_at_least_0_10": finite_at_least(diff["calmar"], 0.10),
        "paired_block_probability": bootstrap_probability >= (0.70 if phase == "confirmation" else 0.80),
        "annualized_turnover": base["annualized_turnover"] <= 6.0,
    }
    drawdown_improvement = base["maximum_drawdown"] - bnh["maximum_drawdown"]
    segments = base["segment_returns"]
    if phase == "development":
        checks.update(
            {
                "stress_cagr_above_4pct": stress["cagr"] > 0.04,
                "annualized_volatility_at_most_50pct": base["annualized_volatility"] <= 0.50,
                "maximum_drawdown_above_minus_40pct": base["maximum_drawdown"] > -0.40,
                "drawdown_at_least_15pp_shallower_than_bnh": drawdown_improvement >= 0.15,
                "at_least_three_positive_full_years": sum(segments.get(str(year), -1.0) > 0 for year in range(2018, 2022)) >= 3,
            }
        )
    elif phase == "evaluation":
        checks.update(
            {
                "stress_cagr_above_4pct": stress["cagr"] > 0.04,
                "annualized_volatility_at_most_50pct": base["annualized_volatility"] <= 0.50,
                "maximum_drawdown_above_minus_35pct": base["maximum_drawdown"] > -0.35,
                "drawdown_at_least_15pp_shallower_than_bnh": drawdown_improvement >= 0.15,
                "at_least_two_positive_segments": sum(segments.get(key, -1.0) > 0 for key in ("2022_remainder", "2023", "2024")) >= 2,
                "worst_segment_at_least_minus_15pct": min(segments.get(key, -1.0) for key in ("2022_remainder", "2023", "2024")) >= -0.15,
            }
        )
    else:
        if evaluation is None or evaluation.get("phase") != "evaluation":
            raise RuntimeError("confirmation qualification requires the evaluation result")
        evaluation_stress = evaluation["scenarios"]["stress"]["metrics"]
        combined_multiple = (1.0 + evaluation_stress["total_return"]) * (1.0 + stress["total_return"])
        combined_days = evaluation_stress["days"] + stress["days"]
        combined_cagr = combined_multiple ** (365.0 / combined_days) - 1.0
        checks.update(
            {
                "maximum_drawdown_above_minus_25pct": base["maximum_drawdown"] > -0.25,
                "drawdown_at_least_10pp_shallower_than_bnh": drawdown_improvement >= 0.10,
                "2025_at_least_minus_10pct": segments.get("2025", -1.0) >= -0.10,
                "2026H1_at_least_minus_10pct": segments.get("2026H1", -1.0) >= -0.10,
                "at_least_one_positive_segment": max(segments.get("2025", -1.0), segments.get("2026H1", -1.0)) > 0,
                "combined_evaluation_confirmation_stress_cagr_above_4pct": combined_cagr > 0.04,
            }
        )
    passed = all(checks.values())
    return checks, f"PASSED_{phase.upper()}_GATE" if passed else "DOES_NOT_SUPPORT_STOP", passed


def command_qualify(args: argparse.Namespace) -> None:
    result_path = Path(args.input)
    replay_path = Path(args.replay)
    checkpoint_path = Path(args.checkpoint)
    manifest_path = Path(args.manifest)
    lock = validate_lock(Path(args.lock), checkpoint_path, manifest_path, args.phase)
    result = read_json(result_path)
    replay = read_json(replay_path)
    verify_self_digest(result, f"{args.phase} result")
    verify_self_digest(replay, f"{args.phase} replay")
    if result.get("phase") != args.phase or replay.get("phase") != args.phase:
        raise RuntimeError("result or replay phase mismatch")
    if result.get("content_digest") != replay.get("content_digest"):
        raise RuntimeError("independent replay does not match the phase result")
    expected_identity = {
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "manifest_sha256": sha256_path(manifest_path),
        "study_sha256": sha256_path(Path(__file__)),
        "pre_result_lock_content_digest": lock["content_digest"],
    }
    for label, value in (("result", result), ("replay", replay)):
        for key, expected in expected_identity.items():
            if value.get(key) != expected:
                raise RuntimeError(f"{label} identity mismatch for {key}")

    evaluation = read_json(Path(args.evaluation)) if args.evaluation else None
    if args.phase == "confirmation":
        if not args.evaluation:
            raise RuntimeError("confirmation qualification requires the evaluation result")
        verify_self_digest(evaluation, "evaluation result")
        manifest_authorization = read_json(manifest_path).get("authorization") or {}
        if sha256_path(Path(args.evaluation)) != manifest_authorization.get("result_sha256"):
            raise RuntimeError("confirmation manifest is not bound to the supplied evaluation result")
    checks, classification, passed = qualify_result(result, args.phase, evaluation)
    next_phase = {"development": "evaluation", "evaluation": "confirmation", "confirmation": "independent_demo_proposal"}[args.phase]
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "phase": args.phase,
        "input_content_digest": result["content_digest"],
        "input_sha256": sha256_path(result_path),
        "replay_content_digest": replay["content_digest"],
        "replay_sha256": sha256_path(replay_path),
        "gate_checks": checks,
        "qualification_status": classification,
        "holdout_authorized": passed,
        "next_phase": next_phase if passed else None,
        "fixed_rule": "BTCUSDT_SPOT_SP_DRC40_EWMA_94_97_CAP1_BAND10",
        "checkpoint_sha256": expected_identity["checkpoint_sha256"],
        "manifest_sha256": expected_identity["manifest_sha256"],
        "study_sha256": expected_identity["study_sha256"],
        "pre_result_lock_content_digest": expected_identity["pre_result_lock_content_digest"],
        "researcher_set_economic_hurdle": "stress CAGR above 4%; not an S&P parameter",
        "product_effects": "NONE",
        "real_account_authorized": False,
    }
    output["content_digest"] = canonical_digest({key: value for key, value in output.items() if key != "generated_at"})
    write_json(Path(args.output), output)
    print(json.dumps({"phase": args.phase, "status": classification, "holdout_authorized": passed}))


def validate_gate_bundle(
    phase: str,
    result_path: Path,
    replay_path: Path,
    gate_path: Path,
) -> tuple[dict[str, object], dict[str, object]]:
    result = read_json(result_path)
    replay = read_json(replay_path)
    gate = read_json(gate_path)
    verify_self_digest(result, f"{phase} result")
    verify_self_digest(replay, f"{phase} replay")
    verify_self_digest(gate, f"{phase} gate")
    if result.get("phase") != phase or replay.get("phase") != phase or gate.get("phase") != phase:
        raise RuntimeError(f"{phase} artifact phase mismatch")
    if result.get("content_digest") != replay.get("content_digest"):
        raise RuntimeError(f"{phase} replay mismatch")
    if gate.get("input_content_digest") != result.get("content_digest"):
        raise RuntimeError(f"{phase} gate/result mismatch")
    if gate.get("input_sha256") != sha256_path(result_path):
        raise RuntimeError(f"{phase} gate result-file mismatch")
    if gate.get("replay_sha256") != sha256_path(replay_path) or gate.get("replay_content_digest") != replay.get("content_digest"):
        raise RuntimeError(f"{phase} gate replay-file mismatch")
    if not gate.get("holdout_authorized") or gate.get("qualification_status") != f"PASSED_{phase.upper()}_GATE":
        raise RuntimeError(f"{phase} gate did not pass")
    for key in ("checkpoint_sha256", "manifest_sha256", "study_sha256", "pre_result_lock_content_digest"):
        if gate.get(key) != result.get(key) or replay.get(key) != result.get(key):
            raise RuntimeError(f"{phase} identity mismatch for {key}")
    return result, gate


def command_combine(args: argparse.Namespace) -> None:
    development, development_gate = validate_gate_bundle(
        "development", Path(args.development), Path(args.development_replay), Path(args.development_gate)
    )
    evaluation, evaluation_gate = validate_gate_bundle(
        "evaluation", Path(args.evaluation), Path(args.evaluation_replay), Path(args.evaluation_gate)
    )
    confirmation, confirmation_gate = validate_gate_bundle(
        "confirmation", Path(args.confirmation), Path(args.confirmation_replay), Path(args.confirmation_gate)
    )
    checkpoint_hashes = {
        development["checkpoint_sha256"], evaluation["checkpoint_sha256"], confirmation["checkpoint_sha256"]
    }
    study_hashes = {development["study_sha256"], evaluation["study_sha256"], confirmation["study_sha256"]}
    if len(checkpoint_hashes) != 1 or len(study_hashes) != 1:
        raise RuntimeError("phase artifacts do not share one frozen checkpoint and implementation")
    support = True
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "conclusion": "SUPPORTS_WITHIN_SCOPE" if support else "DOES_NOT_SUPPORT",
        "scope": "fixed Binance Spot transfer of S&P Bitcoin DRC40 as a risk-managed BTC beta",
        "development_digest": development["content_digest"],
        "development_gate_digest": development_gate["content_digest"],
        "evaluation_digest": evaluation["content_digest"],
        "evaluation_gate_digest": evaluation_gate["content_digest"],
        "confirmation_digest": confirmation["content_digest"],
        "confirmation_gate_digest": confirmation_gate["content_digest"],
        "historical_gate_support": support,
        "independent_demo_required": True,
        "real_account_authorized": False,
        "product_effects": "NONE",
    }
    output["content_digest"] = canonical_digest({key: value for key, value in output.items() if key != "generated_at"})
    write_json(Path(args.output), output)
    print(json.dumps({"conclusion": output["conclusion"], "content_digest": output["content_digest"]}))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BTCUSDT Spot S&P DRC40 rule-transfer study")
    sub = parser.add_subparsers(dest="command", required=True)
    lock = sub.add_parser("lock")
    lock.add_argument("--phase", choices=tuple(PHASES), required=True)
    lock.add_argument("--checkpoint", required=True)
    lock.add_argument("--manifest", required=True)
    lock.add_argument("--output", required=True)
    lock.set_defaults(func=command_lock)
    analyze = sub.add_parser("analyze")
    analyze.add_argument("--phase", choices=tuple(PHASES), required=True)
    analyze.add_argument("--cache-dir", required=True)
    analyze.add_argument("--checkpoint", required=True)
    analyze.add_argument("--manifest", required=True)
    analyze.add_argument("--lock", required=True)
    analyze.add_argument("--authorization")
    analyze.add_argument("--authorization-result")
    analyze.add_argument("--output", required=True)
    analyze.set_defaults(func=command_analyze)
    qualify = sub.add_parser("qualify")
    qualify.add_argument("--phase", choices=tuple(PHASES), required=True)
    qualify.add_argument("--input", required=True)
    qualify.add_argument("--replay", required=True)
    qualify.add_argument("--checkpoint", required=True)
    qualify.add_argument("--manifest", required=True)
    qualify.add_argument("--lock", required=True)
    qualify.add_argument("--evaluation")
    qualify.add_argument("--output", required=True)
    qualify.set_defaults(func=command_qualify)
    combine = sub.add_parser("combine")
    combine.add_argument("--development", required=True)
    combine.add_argument("--development-replay", required=True)
    combine.add_argument("--development-gate", required=True)
    combine.add_argument("--evaluation", required=True)
    combine.add_argument("--evaluation-replay", required=True)
    combine.add_argument("--evaluation-gate", required=True)
    combine.add_argument("--confirmation", required=True)
    combine.add_argument("--confirmation-replay", required=True)
    combine.add_argument("--confirmation-gate", required=True)
    combine.add_argument("--output", required=True)
    combine.set_defaults(func=command_combine)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
