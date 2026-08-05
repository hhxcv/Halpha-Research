from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import statistics
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator


INTERVAL_MS = 8 * 60 * 60 * 1000
DAY_MS = 24 * 60 * 60 * 1000
OBSERVATION_START_DAYS = 60
LAST_ENTRY_DAYS = 7
EXIT_BEFORE_DELIVERY_HOURS = 24
ANNUAL_CAPITAL_HURDLE = 0.04
ROUND_TRIP_COSTS = {"favorable": 0.0016, "base": 0.0024, "stress": 0.0040}
STRESS_COST = ROUND_TRIP_COSTS["stress"]
EXPECTED_CONTRACTS = {
    "development": [
        "BTCUSDT_210326",
        "BTCUSDT_210625",
        "BTCUSDT_210924",
        "BTCUSDT_211231",
        "BTCUSDT_220325",
        "BTCUSDT_220624",
        "BTCUSDT_220930",
        "BTCUSDT_221230",
        "BTCUSDT_230331",
        "BTCUSDT_230630",
        "BTCUSDT_230929",
        "BTCUSDT_231229",
    ],
    "evaluation": [
        "BTCUSDT_240329",
        "BTCUSDT_240628",
        "BTCUSDT_240927",
        "BTCUSDT_241227",
        "BTCUSDT_250328",
        "BTCUSDT_250627",
        "BTCUSDT_250926",
        "BTCUSDT_251226",
    ],
    "confirmation": ["BTCUSDT_260327", "BTCUSDT_260626"],
}
KNOWN_SOURCE_START_INELIGIBLE = {"development": {"BTCUSDT_210326"}, "evaluation": set(), "confirmation": set()}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def to_iso(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def delivery_ms(symbol: str) -> int:
    suffix = symbol.rsplit("_", 1)[1]
    value = datetime.strptime(suffix, "%y%m%d").replace(tzinfo=timezone.utc, hour=8)
    return int(value.timestamp() * 1000)


def normalize_timestamp(value: int) -> int:
    return value // 1000 if value > 100_000_000_000_000 else value


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_digest(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def iter_klines(path: Path) -> Iterator[tuple[int, dict[str, float]]]:
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise RuntimeError(f"expected one CSV in {path}, found {names}")
        with archive.open(names[0]) as raw:
            for row in csv.reader(line.decode("utf-8") for line in raw):
                if not row:
                    continue
                try:
                    timestamp = normalize_timestamp(int(row[0]))
                    values = {
                        "open": float(row[1]),
                        "high": float(row[2]),
                        "low": float(row[3]),
                        "close": float(row[4]),
                        "base_volume": float(row[5]),
                        "quote_volume": float(row[7]),
                        "trades": float(row[8]),
                    }
                except (ValueError, IndexError):
                    continue
                yield timestamp, values


def validate_lock(lock_path: Path, checkpoint: Path, manifest: Path, phase: str) -> dict[str, object]:
    lock = read_json(lock_path)
    expected = {
        "phase": phase,
        "checkpoint_sha256": sha256_path(checkpoint),
        "manifest_sha256": sha256_path(manifest),
        "study_sha256": sha256_path(Path(__file__)),
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock mismatch for {key}: expected {value}, found {lock.get(key)}")
    manifest_value = read_json(manifest)
    if lock.get("manifest_content_identity") != manifest_value.get("content_identity"):
        raise RuntimeError("manifest content identity changed after lock")
    return lock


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


def add_unique(target: dict[int, dict[str, float]], timestamp: int, row: dict[str, float], label: str) -> None:
    if timestamp in target:
        if target[timestamp] != row:
            raise RuntimeError(f"conflicting duplicate kline at {label} {timestamp}")
        return
    target[timestamp] = row


def load_inputs(cache: Path, manifest_path: Path):
    manifest = read_json(manifest_path)
    spot: dict[int, dict[str, float]] = {}
    futures: dict[str, dict[int, dict[str, float]]] = {symbol: {} for symbol in EXPECTED_CONTRACTS[manifest["phase"]]}
    invalid_ohlc = 0
    for item in manifest["archives"]:
        path = cache / item["cache_relative_path"]
        if not path.exists() or sha256_path(path) != item["sha256"]:
            raise RuntimeError(f"archive identity mismatch: {path}")
        destination = spot if item["market"] == "spot" else futures.setdefault(item["symbol"], {})
        for timestamp, row in iter_klines(path):
            if (
                min(row["open"], row["high"], row["low"], row["close"]) <= 0
                or row["high"] < max(row["open"], row["close"])
                or row["low"] > min(row["open"], row["close"])
                or min(row["base_volume"], row["quote_volume"], row["trades"]) < 0
            ):
                invalid_ohlc += 1
            add_unique(destination, timestamp, row, item["symbol"])
    return spot, futures, manifest, invalid_ohlc


def expected_grid(symbol: str) -> list[int]:
    delivery = delivery_ms(symbol)
    first_signal_bar = delivery - OBSERVATION_START_DAYS * DAY_MS - INTERVAL_MS
    exit_time = delivery - EXIT_BEFORE_DELIVERY_HOURS * 60 * 60 * 1000
    return list(range(first_signal_bar, exit_time + INTERVAL_MS, INTERVAL_MS))


def contract_quality(symbol: str, spot: dict[int, dict[str, float]], future: dict[int, dict[str, float]]) -> dict[str, object]:
    grid = expected_grid(symbol)
    missing_spot = [timestamp for timestamp in grid if timestamp not in spot]
    missing_future = [timestamp for timestamp in grid if timestamp not in future]
    nonpositive_trade_bars = [timestamp for timestamp in grid if timestamp in future and future[timestamp]["trades"] <= 0]
    complete = not missing_spot and not missing_future
    return {
        "symbol": symbol,
        "status": "PASS" if complete else "INELIGIBLE_SOURCE_START" if symbol == "BTCUSDT_210326" else "INELIGIBLE_MISSING_BARS",
        "expected_bars": len(grid),
        "missing_spot_bars": len(missing_spot),
        "missing_future_bars": len(missing_future),
        "future_zero_trade_bars": len(nonpositive_trade_bars),
        "first_missing_spot": to_iso(missing_spot[0]) if missing_spot else None,
        "first_missing_future": to_iso(missing_future[0]) if missing_future else None,
    }


def choose_entry(symbol: str, spot: dict[int, dict[str, float]], future: dict[int, dict[str, float]]) -> dict[str, object] | None:
    delivery = delivery_ms(symbol)
    first_action = delivery - OBSERVATION_START_DAYS * DAY_MS
    last_action = delivery - LAST_ENTRY_DAYS * DAY_MS
    exit_time = delivery - EXIT_BEFORE_DELIVERY_HOURS * 60 * 60 * 1000
    best_signal = None
    for action_time in range(first_action, last_action + INTERVAL_MS, INTERVAL_MS):
        signal_time = action_time - INTERVAL_MS
        spot_close = spot[signal_time]["close"]
        future_close = future[signal_time]["close"]
        gross = (future_close - spot_close) / (future_close + spot_close)
        holding_days = (exit_time - action_time) / DAY_MS
        threshold = STRESS_COST + ANNUAL_CAPITAL_HURDLE * holding_days / 365.0
        candidate = {
            "signal_bar_open": to_iso(signal_time),
            "action_time": to_iso(action_time),
            "signal_gross_convergence_return": gross,
            "signal_threshold": threshold,
            "signal_margin_over_threshold": gross - threshold,
            "planned_holding_days": holding_days,
        }
        if best_signal is None or gross - threshold > best_signal["signal_margin_over_threshold"]:
            best_signal = candidate
        if gross + 1e-15 >= threshold:
            return candidate
    return None if best_signal is None else {"not_entered_best_signal": best_signal}


def make_episode(symbol: str, spot: dict[int, dict[str, float]], future: dict[int, dict[str, float]]) -> dict[str, object]:
    selected = choose_entry(symbol, spot, future)
    delivery = delivery_ms(symbol)
    if selected is None or "not_entered_best_signal" in selected:
        return {
            "symbol": symbol,
            "delivery_time": to_iso(delivery),
            "delivery_year": datetime.fromtimestamp(delivery / 1000, tz=timezone.utc).year,
            "entered": False,
            "best_signal": None if selected is None else selected["not_entered_best_signal"],
        }

    entry_time = int(datetime.fromisoformat(selected["action_time"].replace("Z", "+00:00")).timestamp() * 1000)
    exit_time = delivery - EXIT_BEFORE_DELIVERY_HOURS * 60 * 60 * 1000
    spot_entry = spot[entry_time]["open"]
    future_entry = future[entry_time]["open"]
    spot_exit = spot[exit_time]["open"]
    future_exit = future[exit_time]["open"]
    capital = spot_entry + future_entry
    raw_return = (spot_exit - spot_entry - future_exit + future_entry) / capital
    holding_days = (exit_time - entry_time) / DAY_MS
    hurdle = ANNUAL_CAPITAL_HURDLE * holding_days / 365.0
    entry_basis = (future_entry - spot_entry) / capital
    exit_basis = (future_exit - spot_exit) / (future_exit + spot_exit)
    held_timestamps = list(range(entry_time, exit_time, INTERVAL_MS))
    max_future_high = max(future[timestamp]["high"] for timestamp in held_timestamps)
    adverse_future_move = max_future_high / future_entry - 1.0
    path = []
    for timestamp in held_timestamps:
        marked = (spot[timestamp]["open"] - spot_entry - future[timestamp]["open"] + future_entry) / capital
        path.append({"timestamp": timestamp, "raw_mark_to_market": marked})
    scenarios = {
        name: {
            "realized_return": raw_return - cost,
            "active_time_hurdle": hurdle,
            "excess_return": raw_return - cost - hurdle,
        }
        for name, cost in ROUND_TRIP_COSTS.items()
    }
    return {
        "symbol": symbol,
        "delivery_time": to_iso(delivery),
        "delivery_year": datetime.fromtimestamp(delivery / 1000, tz=timezone.utc).year,
        "entered": True,
        **selected,
        "entry_time": to_iso(entry_time),
        "exit_time": to_iso(exit_time),
        "holding_days": holding_days,
        "spot_entry": spot_entry,
        "future_entry": future_entry,
        "spot_exit": spot_exit,
        "future_exit": future_exit,
        "initial_fully_funded_capital": capital,
        "entry_basis_on_capital": entry_basis,
        "exit_basis_on_exit_capital": exit_basis,
        "basis_shrank": exit_basis < entry_basis,
        "raw_convergence_return": raw_return,
        "maximum_future_high": max_future_high,
        "maximum_adverse_future_move": adverse_future_move,
        "entry_8h_quote_volume": {
            "spot": spot[entry_time]["quote_volume"],
            "future": future[entry_time]["quote_volume"],
        },
        "exit_8h_quote_volume": {
            "spot": spot[exit_time]["quote_volume"],
            "future": future[exit_time]["quote_volume"],
        },
        "scenarios": scenarios,
        "_path": path,
    }


def max_drawdown(episodes: list[dict[str, object]], cost: float) -> float:
    equity = 1.0
    peak = 1.0
    drawdown = 0.0
    for episode in episodes:
        start_equity = equity
        for item in episode["_path"]:
            marked_equity = start_equity * (1.0 + item["raw_mark_to_market"] - cost / 2.0)
            peak = max(peak, marked_equity)
            drawdown = min(drawdown, marked_equity / peak - 1.0)
        realized = episode["raw_convergence_return"] - cost
        equity = start_equity * (1.0 + realized)
        peak = max(peak, equity)
        drawdown = min(drawdown, equity / peak - 1.0)
    return drawdown


def summarize(episodes: list[dict[str, object]], scenario: str) -> dict[str, object]:
    entered = [item for item in episodes if item["entered"]]
    returns = [item["scenarios"][scenario]["realized_return"] for item in entered]
    excess = [item["scenarios"][scenario]["excess_return"] for item in entered]
    compounded = math.prod(1.0 + value for value in returns) - 1.0 if returns else 0.0
    by_year: dict[str, dict[str, object]] = {}
    for item in entered:
        year = str(item["delivery_year"])
        by_year.setdefault(year, {"contracts": 0, "returns": [], "excess": []})
        by_year[year]["contracts"] += 1
        by_year[year]["returns"].append(item["scenarios"][scenario]["realized_return"])
        by_year[year]["excess"].append(item["scenarios"][scenario]["excess_return"])
    formatted_years = {
        year: {
            "contracts": value["contracts"],
            "return_compounded": math.prod(1.0 + item for item in value["returns"]) - 1.0,
            "return_sum": sum(value["returns"]),
            "excess_sum": sum(value["excess"]),
        }
        for year, value in sorted(by_year.items())
    }
    positive_excess = [max(0.0, value) for value in excess]
    total_positive_excess = sum(positive_excess)
    single_concentration = max(positive_excess, default=0.0) / total_positive_excess if total_positive_excess > 0 else None
    positive_year_excess = [max(0.0, value["excess_sum"]) for value in formatted_years.values()]
    year_concentration = max(positive_year_excess, default=0.0) / total_positive_excess if total_positive_excess > 0 else None
    return {
        "entered_contracts": len(entered),
        "delivery_years_with_entries": len(formatted_years),
        "total_return_compounded": compounded,
        "total_return_sum": sum(returns),
        "total_active_time_hurdle": sum(item["scenarios"][scenario]["active_time_hurdle"] for item in entered),
        "total_excess_return_sum": sum(excess),
        "excess_nonnegative_hit_rate": sum(value >= 0 for value in excess) / len(excess) if excess else None,
        "worst_contract_excess_return": min(excess) if excess else None,
        "best_contract_excess_return": max(excess) if excess else None,
        "maximum_drawdown": max_drawdown(entered, ROUND_TRIP_COSTS[scenario]) if entered else 0.0,
        "basis_shrink_rate": sum(item["basis_shrank"] for item in entered) / len(entered) if entered else None,
        "maximum_adverse_future_move": max((item["maximum_adverse_future_move"] for item in entered), default=None),
        "single_contract_positive_excess_concentration": single_concentration,
        "delivery_year_positive_excess_concentration": year_concentration,
        "minimum_entry_future_quote_volume_8h": min((item["entry_8h_quote_volume"]["future"] for item in entered), default=None),
        "minimum_exit_future_quote_volume_8h": min((item["exit_8h_quote_volume"]["future"] for item in entered), default=None),
        "by_delivery_year": formatted_years,
    }


def public_episode(item: dict[str, object]) -> dict[str, object]:
    return {key: value for key, value in item.items() if key != "_path"}


def command_analyze(args: argparse.Namespace) -> None:
    phase = args.phase
    manifest_path = Path(args.manifest)
    checkpoint_path = Path(args.checkpoint)
    lock = validate_lock(Path(args.lock), checkpoint_path, manifest_path, phase)
    manifest_value = read_json(manifest_path)
    if manifest_value.get("phase") != phase:
        raise RuntimeError("manifest phase mismatch")
    if [item["symbol"] for item in manifest_value["contracts"]] != EXPECTED_CONTRACTS[phase]:
        raise RuntimeError("manifest contract sequence differs from the frozen phase")
    if phase != "development":
        if not args.authorization:
            raise RuntimeError(f"{phase} analysis requires prior-phase authorization")
        authorization = read_json(Path(args.authorization))
        expected_prior = "development" if phase == "evaluation" else "evaluation"
        if not authorization.get("holdout_authorized") or authorization.get("phase") != expected_prior:
            raise RuntimeError(f"authorization does not release {phase}")
    cache = Path(args.cache_dir).resolve()
    spot, futures, manifest, invalid_ohlc = load_inputs(cache, manifest_path)
    qualities = [contract_quality(symbol, spot, futures.get(symbol, {})) for symbol in EXPECTED_CONTRACTS[phase]]
    known_ineligible = KNOWN_SOURCE_START_INELIGIBLE[phase]
    quality_by_symbol = {item["symbol"]: item for item in qualities}
    all_scored_complete = all(
        quality_by_symbol[symbol]["status"] == "PASS"
        for symbol in EXPECTED_CONTRACTS[phase]
        if symbol not in known_ineligible
    )
    known_ineligible_exact = all(quality_by_symbol[symbol]["status"] == "INELIGIBLE_SOURCE_START" for symbol in known_ineligible)
    no_unexpected_ineligible = all(
        item["status"] == "PASS" or item["symbol"] in known_ineligible for item in qualities
    )
    data_pass = all_scored_complete and known_ineligible_exact and no_unexpected_ineligible and invalid_ohlc == 0
    episodes = []
    if data_pass:
        episodes = [
            make_episode(symbol, spot, futures[symbol])
            for symbol in EXPECTED_CONTRACTS[phase]
            if symbol not in known_ineligible
        ]
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "phase": phase,
        "data_quality": {
            "status": "PASS" if data_pass else "FAIL",
            "invalid_ohlc_rows": invalid_ohlc,
            "manifest_missing_archives": len(manifest.get("missing_archives", [])),
            "pre_excluded_source_start_contracts": sorted(known_ineligible),
            "contracts": qualities,
        },
        "episodes": [public_episode(item) for item in episodes],
        "scenarios": {name: summarize(episodes, name) for name in ROUND_TRIP_COSTS},
        "rules": {
            "observation_start_days": OBSERVATION_START_DAYS,
            "last_entry_days": LAST_ENTRY_DAYS,
            "exit_before_delivery_hours": EXIT_BEFORE_DELIVERY_HOURS,
            "entry_threshold_cost": STRESS_COST,
            "round_trip_costs_on_fully_funded_capital": ROUND_TRIP_COSTS,
            "annual_capital_hurdle": ANNUAL_CAPITAL_HURDLE,
            "actions": "completed 8h close signal; next 8h open entry; fixed pre-delivery 8h open exit",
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
    print(
        json.dumps(
            {
                "phase": phase,
                "data": output["data_quality"]["status"],
                "entered": output["scenarios"]["stress"]["entered_contracts"],
                "stress_excess": output["scenarios"]["stress"]["total_excess_return_sum"],
                "content_digest": output["content_digest"],
            }
        )
    )


def common_gate(result: dict[str, object], minimum_entries: int) -> dict[str, bool]:
    stress = result["scenarios"]["stress"]
    base = result["scenarios"]["base"]
    single = stress["single_contract_positive_excess_concentration"]
    annual = stress["delivery_year_positive_excess_concentration"]
    return {
        "data_quality": result["data_quality"]["status"] == "PASS",
        "minimum_entries": stress["entered_contracts"] >= minimum_entries,
        "minimum_entry_years": stress["delivery_years_with_entries"] >= 2,
        "base_return_positive": base["total_return_compounded"] > 0,
        "stress_return_positive": stress["total_return_compounded"] > 0,
        "stress_excess_positive": stress["total_excess_return_sum"] > 0,
        "stress_hit_rate": stress["excess_nonnegative_hit_rate"] is not None and stress["excess_nonnegative_hit_rate"] >= 0.75,
        "worst_contract": stress["worst_contract_excess_return"] is not None and stress["worst_contract_excess_return"] >= -0.005,
        "maximum_drawdown": stress["maximum_drawdown"] >= -0.02,
        "basis_convergence": stress["basis_shrink_rate"] is not None and stress["basis_shrink_rate"] >= 0.80,
        "single_contract_concentration": single is not None and single <= 0.70,
        "delivery_year_concentration": annual is not None and annual <= 0.70,
        "margin_adverse_move": stress["maximum_adverse_future_move"] is not None and stress["maximum_adverse_future_move"] < 0.50,
    }


def qualify_result(result: dict[str, object], phase: str) -> tuple[dict[str, bool], str, bool]:
    minimum = 4 if phase == "development" else 2
    checks = common_gate(result, minimum)
    stress = result["scenarios"]["stress"]
    if phase == "evaluation":
        for year in ("2024", "2025"):
            checks[f"year_{year}_nonnegative"] = stress["by_delivery_year"].get(year, {"excess_sum": 0.0})["excess_sum"] >= 0
    if phase == "confirmation":
        checks["both_contracts_entered"] = stress["entered_contracts"] == 2
        checks["both_contracts_nonnegative"] = all(
            item["scenarios"]["stress"]["excess_return"] >= 0 for item in result["episodes"] if item["entered"]
        ) and stress["entered_contracts"] == 2
        checks.pop("minimum_entry_years", None)
        checks.pop("single_contract_concentration", None)
        checks.pop("delivery_year_concentration", None)
    activity_keys = ["data_quality", "minimum_entries"]
    if phase == "confirmation":
        activity_keys.append("both_contracts_entered")
    activity_ok = all(checks.get(key, False) for key in activity_keys)
    passed = all(checks.values())
    if passed:
        classification = f"PASSED_{phase.upper()}_GATE"
    elif not activity_ok:
        classification = "INSUFFICIENT_EVIDENCE_STOP"
    else:
        classification = "DOES_NOT_SUPPORT_STOP"
    return checks, classification, passed


def command_qualify(args: argparse.Namespace) -> None:
    result = read_json(Path(args.input))
    if result.get("phase") != args.phase:
        raise RuntimeError("result phase mismatch")
    checks, classification, passed = qualify_result(result, args.phase)
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "phase": args.phase,
        "input_content_digest": result["content_digest"],
        "gate_checks": checks,
        "qualification_status": classification,
        "holdout_authorized": passed,
        "next_phase": {"development": "evaluation", "evaluation": "confirmation", "confirmation": "forward_demo_proposal"}[args.phase] if passed else None,
        "fixed_rule": "BTCUSDT_SPOT_LONG_USDM_CURRENT_QUARTER_SHORT_STRESS_HURDLE_FIRST_CROSS_FULLY_FUNDED",
        "product_effects": "NONE",
    }
    output["content_digest"] = canonical_digest({key: value for key, value in output.items() if key != "generated_at"})
    write_json(Path(args.output), output)
    print(json.dumps({"phase": args.phase, "status": classification, "holdout_authorized": passed}))


def command_combine(args: argparse.Namespace) -> None:
    development = read_json(Path(args.development))
    evaluation = read_json(Path(args.evaluation))
    confirmation = read_json(Path(args.confirmation))
    confirmation_gate = read_json(Path(args.confirmation_gate))
    combined_stress_excess = (
        evaluation["scenarios"]["stress"]["total_excess_return_sum"]
        + confirmation["scenarios"]["stress"]["total_excess_return_sum"]
    )
    support = bool(confirmation_gate.get("holdout_authorized")) and combined_stress_excess > 0
    if support:
        conclusion = "SUPPORTS_WITHIN_SCOPE"
    elif confirmation_gate.get("qualification_status") == "DOES_NOT_SUPPORT_STOP":
        conclusion = "DOES_NOT_SUPPORT"
    else:
        conclusion = "INSUFFICIENT_EVIDENCE"
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "conclusion": conclusion,
        "scope": "fixed fully-funded same-venue BTCUSDT spot/current-quarter USD-M delivery-futures convergence rule",
        "development_digest": development["content_digest"],
        "evaluation_digest": evaluation["content_digest"],
        "confirmation_digest": confirmation["content_digest"],
        "combined_evaluation_confirmation_stress_excess": combined_stress_excess,
        "historical_gate_support": support,
        "independent_demo_required": True,
        "real_account_authorized": False,
        "product_effects": "NONE",
    }
    output["content_digest"] = canonical_digest({key: value for key, value in output.items() if key != "generated_at"})
    write_json(Path(args.output), output)
    print(json.dumps({"conclusion": conclusion, "combined_stress_excess": combined_stress_excess}))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BTC quarterly basis convergence candidate")
    sub = parser.add_subparsers(dest="command", required=True)
    lock = sub.add_parser("lock")
    lock.add_argument("--phase", choices=tuple(EXPECTED_CONTRACTS), required=True)
    lock.add_argument("--checkpoint", required=True)
    lock.add_argument("--manifest", required=True)
    lock.add_argument("--output", required=True)
    lock.set_defaults(func=command_lock)
    analyze = sub.add_parser("analyze")
    analyze.add_argument("--phase", choices=tuple(EXPECTED_CONTRACTS), required=True)
    analyze.add_argument("--cache-dir", required=True)
    analyze.add_argument("--checkpoint", required=True)
    analyze.add_argument("--manifest", required=True)
    analyze.add_argument("--lock", required=True)
    analyze.add_argument("--authorization")
    analyze.add_argument("--output", required=True)
    analyze.set_defaults(func=command_analyze)
    qualify = sub.add_parser("qualify")
    qualify.add_argument("--phase", choices=tuple(EXPECTED_CONTRACTS), required=True)
    qualify.add_argument("--input", required=True)
    qualify.add_argument("--output", required=True)
    qualify.set_defaults(func=command_qualify)
    combine = sub.add_parser("combine")
    combine.add_argument("--development", required=True)
    combine.add_argument("--evaluation", required=True)
    combine.add_argument("--confirmation", required=True)
    combine.add_argument("--confirmation-gate", required=True)
    combine.add_argument("--output", required=True)
    combine.set_defaults(func=command_combine)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
