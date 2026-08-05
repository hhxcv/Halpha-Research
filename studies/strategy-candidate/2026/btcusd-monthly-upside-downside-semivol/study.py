from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests


API_URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
PRODUCT = "BTC-USD"
GRANULARITY = 86_400
REQUIRED_START = date(2015, 8, 1)
REQUIRED_END = date(2026, 7, 2)
QUERY_DAYS = 250
BURN_MONTHS = 24
FIRST_ACTION = date(2017, 9, 2)
FINAL_ACTION = date(2026, 7, 2)
COSTS = {"favorable": 0.0020, "base": 0.0060, "stress": 0.0100}
PERIODS = {
    "full": (FIRST_ACTION, FINAL_ACTION),
    "early_cycle": (date(2017, 9, 2), date(2021, 1, 2)),
    "cross_cycle": (date(2021, 1, 2), date(2024, 1, 2)),
    "later_cycle": (date(2024, 1, 2), FINAL_ACTION),
}
MOMENTUM_WINDOWS = (60, 90, 180)
DAILY_BOOTSTRAP_BLOCK = 30
DAILY_BOOTSTRAP_DRAWS = 2_000
MONTHLY_BOOTSTRAP_BLOCK = 12
MONTHLY_BOOTSTRAP_DRAWS = 5_000
BOOTSTRAP_SEED = 20_260_723
REQUESTS_VERSION = "2.34.2"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def iso_day(value: date) -> str:
    return value.isoformat() + "T00:00:00Z"


def parse_day(value: str) -> date:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).date()


def month_key(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def add_month(value: date, count: int = 1) -> date:
    absolute = value.year * 12 + value.month - 1 + count
    return date(absolute // 12, absolute % 12 + 1, 1)


def canonical_digest(value: Any) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def digest_without_metadata(value: dict[str, Any]) -> str:
    return canonical_digest(
        {key: item for key, item in value.items() if key not in {"created_at", "generated_at", "content_digest"}}
    )


def verify_self_digest(value: dict[str, Any], label: str) -> None:
    expected = digest_without_metadata(value)
    if value.get("content_digest") != expected:
        raise RuntimeError(f"{label} content digest mismatch: {value.get('content_digest')} != {expected}")


def verify_checkpoint(path: Path) -> dict[str, Any]:
    value = read_json(path)
    verify_self_digest(value, "checkpoint")
    if value.get("product_effects") != "NONE" or value.get("real_account_authorized") is not False:
        raise RuntimeError("checkpoint product boundary changed")
    return value


def expected_days(start: date = REQUIRED_START, end: date = REQUIRED_END) -> list[date]:
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def request_chunks() -> list[tuple[date, date]]:
    chunks: list[tuple[date, date]] = []
    cursor = REQUIRED_START
    end_exclusive = REQUIRED_END + timedelta(days=1)
    while cursor < end_exclusive:
        chunk_end = min(cursor + timedelta(days=QUERY_DAYS), end_exclusive)
        chunks.append((cursor, chunk_end))
        cursor = chunk_end
    return chunks


def request_params(start: date, end_exclusive: date) -> dict[str, Any]:
    return {
        "granularity": GRANULARITY,
        "start": iso_day(start),
        "end": iso_day(end_exclusive),
    }


def validate_candle(row: Any) -> tuple[date, tuple[float, float, float, float, float]]:
    if not isinstance(row, list) or len(row) < 6:
        raise RuntimeError("Coinbase candle row does not have six fields")
    timestamp = int(row[0])
    if timestamp % GRANULARITY:
        raise RuntimeError(f"non-UTC daily candle timestamp: {timestamp}")
    day = datetime.fromtimestamp(timestamp, tz=timezone.utc).date()
    low, high, open_price, close, volume = (float(row[index]) for index in range(1, 6))
    values = (low, high, open_price, close, volume)
    if not all(math.isfinite(item) for item in values):
        raise RuntimeError(f"non-finite candle at {day}")
    if min(low, high, open_price, close) <= 0 or volume < 0:
        raise RuntimeError(f"illegal price or volume at {day}")
    if high < max(open_price, close) or low > min(open_price, close) or high < low:
        raise RuntimeError(f"illegal OHLC ordering at {day}")
    return day, values


def fetch_raw(url: str, params: dict[str, Any]) -> bytes:
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = requests.get(url, params=params, timeout=(10, 30))
            response.raise_for_status()
            content_type = response.headers.get("content-type", "").lower()
            if "json" not in content_type:
                raise RuntimeError(f"unexpected Coinbase content type: {content_type}")
            return response.content
        except (requests.RequestException, RuntimeError) as error:
            last_error = error
            if attempt < 2:
                time.sleep(0.5 * (attempt + 1))
    raise RuntimeError(f"Coinbase request failed after three attempts: {last_error}")


def parse_response(raw: bytes) -> list[Any]:
    value = json.loads(raw.decode("utf-8"))
    if not isinstance(value, list):
        raise RuntimeError(f"Coinbase response is not a candle list: {value!r}")
    return value


def normalized_rows_digest(rows: dict[date, tuple[float, float, float, float, float]]) -> str:
    serial = [
        {
            "date": day.isoformat(),
            "low": values[0],
            "high": values[1],
            "open": values[2],
            "close": values[3],
            "volume": values[4],
        }
        for day, values in sorted(rows.items())
    ]
    return canonical_digest(serial)


def command_fetch(args: argparse.Namespace) -> None:
    if requests.__version__ != REQUESTS_VERSION:
        raise RuntimeError(f"requests version changed: {requests.__version__} != {REQUESTS_VERSION}")
    checkpoint_path = Path(args.checkpoint)
    checkpoint = verify_checkpoint(checkpoint_path)
    data_spec = checkpoint["data"]
    expected = {
        "endpoint": API_URL,
        "product": PRODUCT,
        "granularity_seconds": GRANULARITY,
        "required_start_inclusive": iso_day(REQUIRED_START),
        "required_end_inclusive": iso_day(REQUIRED_END),
        "query_max_days": QUERY_DAYS,
    }
    for key, value in expected.items():
        if data_spec.get(key) != value:
            raise RuntimeError(f"checkpoint data {key} changed")

    cache_root = Path(args.cache_dir).resolve()
    rows: dict[date, tuple[float, float, float, float, float]] = {}
    artifacts: list[dict[str, Any]] = []
    for start, end_exclusive in request_chunks():
        relative = Path("coinbase") / PRODUCT / "86400" / f"{start}_{end_exclusive}_exclusive.json"
        path = cache_root / relative
        params = request_params(start, end_exclusive)
        if path.exists():
            raw = path.read_bytes()
        else:
            raw = fetch_raw(API_URL, params)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
        payload = parse_response(raw)
        accepted = 0
        for source_row in payload:
            day, values = validate_candle(source_row)
            if not (start <= day < end_exclusive):
                continue
            previous = rows.get(day)
            if previous is not None and previous != values:
                raise RuntimeError(f"conflicting duplicate candle at {day}")
            rows[day] = values
            accepted += 1
        artifacts.append(
            {
                "request": {"method": "GET", "url": API_URL, "params": params},
                "cache_relative_path": relative.as_posix(),
                "sha256": sha256_bytes(raw),
                "bytes": len(raw),
                "returned_rows": len(payload),
                "accepted_rows": accepted,
            }
        )

    required = expected_days()
    missing = [day.isoformat() for day in required if day not in rows]
    extras = [day.isoformat() for day in rows if day < REQUIRED_START or day > REQUIRED_END]
    if missing or extras or len(rows) != len(required):
        raise RuntimeError(f"daily grid mismatch: missing={missing[:10]}, extras={extras[:10]}")
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "source": "Coinbase Exchange official public product candles",
        "product": PRODUCT,
        "granularity_seconds": GRANULARITY,
        "required_start_inclusive": iso_day(REQUIRED_START),
        "required_end_inclusive": iso_day(REQUIRED_END),
        "raw_artifacts": artifacts,
        "normalized_row_count": len(rows),
        "normalized_rows_digest": normalized_rows_digest(rows),
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "requests_version": requests.__version__,
        "product_effects": "NONE",
    }
    output["content_digest"] = digest_without_metadata(output)
    write_json(Path(args.output), output)
    print(json.dumps({"rows": len(rows), "content_digest": output["content_digest"]}))


def load_rows(cache_dir: Path, manifest_path: Path) -> tuple[dict[date, tuple[float, float, float, float, float]], dict[str, Any]]:
    manifest = read_json(manifest_path)
    verify_self_digest(manifest, "source manifest")
    rows: dict[date, tuple[float, float, float, float, float]] = {}
    for artifact in manifest["raw_artifacts"]:
        path = cache_dir / artifact["cache_relative_path"]
        raw = path.read_bytes()
        if sha256_bytes(raw) != artifact["sha256"] or len(raw) != artifact["bytes"]:
            raise RuntimeError(f"cached source identity mismatch: {path}")
        accepted = 0
        params = artifact["request"]["params"]
        start = parse_day(params["start"])
        end_exclusive = parse_day(params["end"])
        for source_row in parse_response(raw):
            day, values = validate_candle(source_row)
            if not (start <= day < end_exclusive):
                continue
            previous = rows.get(day)
            if previous is not None and previous != values:
                raise RuntimeError(f"conflicting duplicate candle at {day}")
            rows[day] = values
            accepted += 1
        if accepted != artifact["accepted_rows"]:
            raise RuntimeError(f"accepted row count changed: {path}")
    required = expected_days()
    if list(sorted(rows)) != required:
        raise RuntimeError("cached normalized daily grid is not exact")
    if normalized_rows_digest(rows) != manifest["normalized_rows_digest"]:
        raise RuntimeError("normalized source identity changed")
    return rows, manifest


def open_prices(rows: dict[date, tuple[float, float, float, float, float]]) -> dict[date, float]:
    return {day: values[2] for day, values in rows.items()}


def build_rule(prices: dict[date, float]) -> dict[str, Any]:
    days = sorted(prices)
    daily_returns: dict[date, float] = {}
    by_month: dict[str, list[float]] = defaultdict(list)
    for left, right in zip(days, days[1:]):
        if right != left + timedelta(days=1):
            raise RuntimeError("daily price grid contains a gap")
        value = prices[right] / prices[left] - 1.0
        if not math.isfinite(value) or value <= -1.0:
            raise RuntimeError(f"invalid daily return at {left}")
        daily_returns[left] = value
        by_month[month_key(left)].append(value)

    semivars: dict[str, dict[str, float]] = {}
    cursor = date(2015, 8, 1)
    while cursor < date(2026, 7, 1):
        key = month_key(cursor)
        values = by_month.get(key, [])
        expected_count = (add_month(cursor) - cursor).days
        if len(values) != expected_count:
            raise RuntimeError(f"incomplete semivariance month {key}: {len(values)} != {expected_count}")
        upvar = statistics.fmean(max(0.0, item) ** 2 for item in values)
        downvar = statistics.fmean(min(0.0, item) ** 2 for item in values)
        if not math.isfinite(upvar) or not math.isfinite(downvar) or downvar <= 0.0:
            raise RuntimeError(f"undefined partial moment in {key}")
        semivars[key] = {"upvar": upvar, "downvar": downvar, "q": math.sqrt(upvar) / downvar}
        cursor = add_month(cursor)

    reference_returns: dict[str, float] = {}
    cursor = date(2015, 8, 1)
    while cursor < date(2026, 7, 1):
        next_month = add_month(cursor)
        value = prices[next_month] / prices[cursor] - 1.0
        if not math.isfinite(value) or value <= -1.0:
            raise RuntimeError(f"invalid reference month return at {month_key(cursor)}")
        reference_returns[month_key(cursor)] = value
        cursor = next_month

    raw_returns: dict[str, float] = {}
    cursor = date(2015, 9, 1)
    while cursor < date(2026, 7, 1):
        previous = add_month(cursor, -1)
        raw_returns[month_key(cursor)] = semivars[month_key(previous)]["q"] * reference_returns[month_key(cursor)]
        cursor = add_month(cursor)

    targets: dict[date, float] = {}
    target_details: dict[str, dict[str, float]] = {}
    cursor = date(2017, 9, 1)
    history_start = date(2015, 9, 1)
    while cursor < date(2026, 7, 1):
        historical_months: list[str] = []
        historical_cursor = history_start
        while historical_cursor < cursor:
            historical_months.append(month_key(historical_cursor))
            historical_cursor = add_month(historical_cursor)
        if len(historical_months) < BURN_MONTHS:
            raise RuntimeError(f"insufficient real-time scalar history at {cursor}")
        numerator = sum(min(0.0, reference_returns[key]) ** 2 for key in historical_months)
        denominator = sum(min(0.0, raw_returns[key]) ** 2 for key in historical_months)
        if numerator <= 0.0 or denominator <= 0.0:
            raise RuntimeError(f"undefined real-time scalar at {cursor}")
        scalar = math.sqrt(numerator / denominator)
        previous_key = month_key(add_month(cursor, -1))
        raw_multiplier = semivars[previous_key]["q"]
        target = min(1.0, max(0.0, scalar * raw_multiplier))
        action_day = cursor + timedelta(days=1)
        targets[action_day] = target
        target_details[month_key(cursor)] = {
            "scalar": scalar,
            "raw_multiplier": raw_multiplier,
            "target": target,
            "history_months": len(historical_months),
        }
        cursor = add_month(cursor)

    momentum_raw: dict[date, float] = {}
    for action_day in sorted(targets):
        decision_day = action_day - timedelta(days=1)
        votes = []
        for window in MOMENTUM_WINDOWS:
            lookback_day = decision_day - timedelta(days=window)
            if lookback_day not in prices:
                raise RuntimeError(f"missing momentum lookback at {decision_day}, {window}")
            votes.append(prices[decision_day] / prices[lookback_day] - 1.0 > 0.0)
        momentum_raw[action_day] = sum(votes) / len(votes)
    return {
        "daily_returns": daily_returns,
        "semivars": semivars,
        "reference_returns": reference_returns,
        "raw_returns": raw_returns,
        "targets": targets,
        "target_details": target_details,
        "momentum_raw": momentum_raw,
    }


def command_preflight(args: argparse.Namespace) -> None:
    checkpoint_path = Path(args.checkpoint)
    manifest_path = Path(args.manifest)
    checkpoint = verify_checkpoint(checkpoint_path)
    rows, manifest = load_rows(Path(args.cache_dir).resolve(), manifest_path)
    if manifest["checkpoint_sha256"] != sha256_path(checkpoint_path):
        raise RuntimeError("manifest is not bound to checkpoint")
    rule = build_rule(open_prices(rows))
    expected_actions = []
    cursor = date(2017, 9, 1)
    while cursor < date(2026, 7, 1):
        expected_actions.append(cursor + timedelta(days=1))
        cursor = add_month(cursor)
    checks = {
        "source_identity_bound": manifest["checkpoint_content_digest"] == checkpoint["content_digest"],
        "exact_daily_grid": len(rows) == len(expected_days()),
        "complete_partial_moment_months": len(rule["semivars"]) == 131,
        "burn_in_raw_months_available": all(
            month_key(add_month(date(2015, 9, 1), offset)) in rule["raw_returns"] for offset in range(BURN_MONTHS)
        ),
        "exact_action_grid": sorted(rule["targets"]) == expected_actions,
        "all_targets_finite_and_bounded": all(
            math.isfinite(value) and 0.0 <= value <= 1.0 for value in rule["targets"].values()
        ),
        "momentum_comparator_complete": sorted(rule["momentum_raw"]) == expected_actions,
        "period_boundaries_available": all(
            start in rows and end in rows for start, end in PERIODS.values()
        ),
    }
    failed = [key for key, passed in checks.items() if not passed]
    quality = {
        "status": "PASS" if not failed else "FAIL",
        "checks": checks,
        "failed_checks": failed,
        "daily_rows": len(rows),
        "partial_moment_months": len(rule["semivars"]),
        "raw_managed_months": len(rule["raw_returns"]),
        "action_months": len(rule["targets"]),
        "first_action": iso_day(min(rule["targets"])),
        "last_target_action": iso_day(max(rule["targets"])),
        "contains_price_or_return_summary": False,
    }
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "quality": quality,
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(manifest_path),
        "manifest_content_digest": manifest["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "python_version": sys.version,
        "requests_version": requests.__version__,
        "product_effects": "NONE",
    }
    output["content_digest"] = digest_without_metadata(output)
    write_json(Path(args.output), output)
    print(json.dumps({"status": quality["status"], "actions": len(rule["targets"]), "content_digest": output["content_digest"]}))


def command_lock(args: argparse.Namespace) -> None:
    checkpoint_path = Path(args.checkpoint)
    manifest_path = Path(args.manifest)
    preflight_path = Path(args.preflight)
    checkpoint = verify_checkpoint(checkpoint_path)
    manifest = read_json(manifest_path)
    preflight = read_json(preflight_path)
    verify_self_digest(manifest, "source manifest")
    verify_self_digest(preflight, "preflight")
    if preflight["quality"]["status"] != "PASS":
        raise RuntimeError("cannot lock a failed preflight")
    expected = {
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(manifest_path),
        "manifest_content_digest": manifest["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
    }
    for key, value in expected.items():
        if preflight.get(key) != value:
            raise RuntimeError(f"preflight binding changed for {key}")
    output = {
        "schema_version": 1,
        "created_at": utc_now(),
        **expected,
        "preflight_sha256": sha256_path(preflight_path),
        "preflight_content_digest": preflight["content_digest"],
        "rule_state": "FROZEN_BEFORE_STRATEGY_OUTCOME",
        "product_effects": "NONE",
    }
    output["content_digest"] = digest_without_metadata(output)
    write_json(Path(args.output), output)
    print(json.dumps({"content_digest": output["content_digest"], "rule_state": output["rule_state"]}))


def validate_lock(
    lock_path: Path,
    checkpoint_path: Path,
    manifest_path: Path,
    preflight_path: Path,
) -> tuple[dict[str, Any], dict[str, Any]]:
    checkpoint = verify_checkpoint(checkpoint_path)
    manifest = read_json(manifest_path)
    preflight = read_json(preflight_path)
    lock = read_json(lock_path)
    for value, label in ((manifest, "manifest"), (preflight, "preflight"), (lock, "lock")):
        verify_self_digest(value, label)
    expected = {
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(manifest_path),
        "manifest_content_digest": manifest["content_digest"],
        "preflight_sha256": sha256_path(preflight_path),
        "preflight_content_digest": preflight["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock mismatch for {key}")
    if lock.get("rule_state") != "FROZEN_BEFORE_STRATEGY_OUTCOME":
        raise RuntimeError("pre-result lock is not frozen")
    return lock, manifest


def solve_target_value(pre_nav: float, old_value: float, weight: float, cost_rate: float) -> tuple[float, float]:
    if not (pre_nav > 0.0 and old_value >= 0.0 and 0.0 <= weight <= 1.0):
        raise RuntimeError("illegal target rebalance state")
    buy_value = weight * (pre_nav + cost_rate * old_value) / (1.0 + weight * cost_rate)
    sell_denominator = 1.0 - weight * cost_rate
    sell_value = weight * (pre_nav - cost_rate * old_value) / sell_denominator if sell_denominator > 0 else math.nan
    if buy_value >= old_value - 1e-14:
        new_value = buy_value
    elif math.isfinite(sell_value) and sell_value <= old_value + 1e-14:
        new_value = max(0.0, sell_value)
    else:
        raise RuntimeError("could not solve target rebalance")
    cost = cost_rate * abs(new_value - old_value)
    if new_value > pre_nav - cost + 1e-12:
        raise RuntimeError("target rebalance would overdraw cash")
    return new_value, cost


def metric_set(daily_returns: list[float], nav_path: list[float], elapsed_days: int, turnover: float) -> dict[str, Any]:
    if not daily_returns or len(nav_path) != len(daily_returns) + 1:
        raise RuntimeError("invalid metric input")
    final_nav = nav_path[-1]
    total_return = final_nav - 1.0
    cagr = final_nav ** (365.0 / elapsed_days) - 1.0
    mean = statistics.fmean(daily_returns)
    volatility = statistics.stdev(daily_returns) * math.sqrt(365.0) if len(daily_returns) > 1 else 0.0
    sharpe = mean / statistics.stdev(daily_returns) * math.sqrt(365.0) if len(daily_returns) > 1 and statistics.stdev(daily_returns) > 0 else None
    downside = math.sqrt(statistics.fmean(min(0.0, item) ** 2 for item in daily_returns))
    sortino = mean / downside * math.sqrt(365.0) if downside > 0 else None
    peak = nav_path[0]
    maximum_drawdown = 0.0
    for nav in nav_path:
        peak = max(peak, nav)
        maximum_drawdown = min(maximum_drawdown, nav / peak - 1.0)
    calmar = cagr / abs(maximum_drawdown) if maximum_drawdown < 0 else None
    return {
        "final_nav": final_nav,
        "total_return": total_return,
        "cagr": cagr,
        "annualized_volatility": volatility,
        "sharpe": sharpe,
        "sortino": sortino,
        "maximum_drawdown": maximum_drawdown,
        "calmar": calmar,
        "annualized_turnover": turnover * 365.0 / elapsed_days,
        "days": elapsed_days,
    }


def simulate_targets(
    prices: dict[date, float],
    targets: dict[date, float],
    start: date,
    end: date,
    cost_rate: float,
) -> dict[str, Any]:
    if start >= end or start not in prices or end not in prices or start not in targets:
        raise RuntimeError(f"invalid simulation boundary {start} to {end}")
    cash = 1.0
    btc = 0.0
    previous_recorded_nav = 1.0
    nav_path = [1.0]
    daily_returns: list[float] = []
    return_dates: list[date] = []
    exposures: list[float] = []
    turnover = 0.0
    actions = 0
    cursor = start
    first = True
    while cursor <= end:
        price = prices[cursor]
        pre_nav = cash + btc * price
        if pre_nav <= 0.0:
            raise RuntimeError("nonpositive NAV")
        if cursor == end:
            target = 0.0
        else:
            target = targets.get(cursor)
        if target is not None:
            old_value = btc * price
            new_value, cost = solve_target_value(pre_nav, old_value, target, cost_rate)
            traded = abs(new_value - old_value)
            post_nav = pre_nav - cost
            btc = new_value / price
            cash = post_nav - new_value
            turnover += traded / pre_nav
            if traded > 1e-12:
                actions += 1
        post_nav = cash + btc * price
        if first:
            first = False
        else:
            period_return = post_nav / previous_recorded_nav - 1.0
            if period_return <= -1.0 or not math.isfinite(period_return):
                raise RuntimeError("invalid simulated daily return")
            daily_returns.append(period_return)
            return_dates.append(cursor - timedelta(days=1))
            nav_path.append(post_nav)
        if cursor < end:
            exposures.append((btc * price) / post_nav if post_nav > 0 else math.nan)
        if cursor == start:
            previous_recorded_nav = 1.0
        else:
            previous_recorded_nav = post_nav
        cursor += timedelta(days=1)
    # The first interval denominator remains initial capital 1, so initial cost is included.
    if len(daily_returns) != (end - start).days:
        raise RuntimeError("simulation did not produce one return per open interval")
    metrics = metric_set(daily_returns, nav_path, (end - start).days, turnover)
    metrics.update(
        {
            "average_pre_return_btc_exposure": statistics.fmean(exposures),
            "turnover": turnover,
            "actions": actions,
            "cost_rate": cost_rate,
        }
    )
    return {
        "metrics": metrics,
        "daily_returns": daily_returns,
        "return_dates": [item.isoformat() for item in return_dates],
        "nav_path": nav_path,
    }


def simulate_constant_mix(
    prices: dict[date, float], start: date, end: date, weight: float
) -> dict[str, Any]:
    returns: list[float] = []
    return_dates: list[str] = []
    nav_path = [1.0]
    cursor = start
    while cursor < end:
        next_day = cursor + timedelta(days=1)
        value = weight * (prices[next_day] / prices[cursor] - 1.0)
        returns.append(value)
        return_dates.append(cursor.isoformat())
        nav_path.append(nav_path[-1] * (1.0 + value))
        cursor = next_day
    output = {
        "metrics": metric_set(returns, nav_path, (end - start).days, 0.0),
        "daily_returns": returns,
        "return_dates": return_dates,
        "nav_path": nav_path,
    }
    output["metrics"].update(
        {
            "average_pre_return_btc_exposure": weight,
            "turnover": 0.0,
            "actions": 0,
            "cost_rate": 0.0,
        }
    )
    return output


def paired_block_bootstrap(left: list[float], right: list[float]) -> dict[str, float]:
    if len(left) != len(right) or not left:
        raise RuntimeError("paired bootstrap input mismatch")
    differences = [math.log1p(a) - math.log1p(b) for a, b in zip(left, right)]
    rng = random.Random(BOOTSTRAP_SEED)
    positive = 0
    n = len(differences)
    blocks = math.ceil(n / DAILY_BOOTSTRAP_BLOCK)
    for _ in range(DAILY_BOOTSTRAP_DRAWS):
        total = 0.0
        count = 0
        for _ in range(blocks):
            start = rng.randrange(n)
            for offset in range(DAILY_BOOTSTRAP_BLOCK):
                if count == n:
                    break
                total += differences[(start + offset) % n]
                count += 1
        if total / n > 0.0:
            positive += 1
    return {
        "probability_candidate_mean_log_difference_positive": positive / DAILY_BOOTSTRAP_DRAWS,
        "observed_mean_log_difference": statistics.fmean(differences),
    }


def monthly_robustness(candidate: dict[str, Any], bnh: dict[str, Any]) -> dict[str, Any]:
    if candidate["return_dates"] != bnh["return_dates"]:
        raise RuntimeError("candidate/B&H return dates differ")
    by_month: dict[str, float] = defaultdict(float)
    by_year: dict[int, float] = defaultdict(float)
    for day_text, left, right in zip(candidate["return_dates"], candidate["daily_returns"], bnh["daily_returns"]):
        day = date.fromisoformat(day_text)
        difference = math.log1p(left) - math.log1p(right)
        by_month[month_key(day)] += difference
        by_year[day.year] += difference
    ordered = [by_month[key] for key in sorted(by_month)]
    rng = random.Random(BOOTSTRAP_SEED)
    means: list[float] = []
    n = len(ordered)
    blocks = math.ceil(n / MONTHLY_BOOTSTRAP_BLOCK)
    for _ in range(MONTHLY_BOOTSTRAP_DRAWS):
        sample: list[float] = []
        for _ in range(blocks):
            start = rng.randrange(n)
            sample.extend(ordered[(start + offset) % n] for offset in range(MONTHLY_BOOTSTRAP_BLOCK))
        means.append(statistics.fmean(sample[:n]))
    means.sort()
    lower_index = int(math.floor(0.10 * (len(means) - 1)))
    total = sum(ordered)
    best_three_share = sum(sorted(ordered, reverse=True)[:3]) / total if total > 0.0 else None
    delete_year = {
        str(year): math.exp(total - by_year.get(year, 0.0)) for year in range(2018, 2026)
    }
    return {
        "monthly_observations": n,
        "observed_mean_monthly_log_difference": statistics.fmean(ordered),
        "block_bootstrap_one_sided_90pct_lower_bound": means[lower_index],
        "total_relative_log_wealth": total,
        "relative_terminal_wealth": math.exp(total),
        "best_three_month_relative_log_wealth_share": best_three_share,
        "delete_one_complete_year_relative_terminal_wealth": delete_year,
    }


def match_momentum_actual_exposure(
    prices: dict[date, float],
    raw: dict[date, float],
    desired_exposure: float,
    eligible: list[date],
    start: date,
    end: date,
    cost_rate: float,
) -> tuple[dict[date, float], str, float, float]:
    if not eligible:
        raise RuntimeError("no eligible momentum actions")
    if not 0.0 <= desired_exposure <= 1.0:
        raise RuntimeError("illegal desired exposure for momentum matching")

    def transform(parameter: float, mode: str) -> dict[date, float]:
        if mode == "PROPORTIONAL_SHRINK_TOWARD_CASH":
            return {day: parameter * value for day, value in raw.items()}
        return {day: parameter + (1.0 - parameter) * value for day, value in raw.items()}

    def realized(parameter: float, mode: str) -> tuple[dict[date, float], float]:
        targets = transform(parameter, mode)
        value = simulate_targets(prices, targets, start, end, cost_rate)["metrics"][
            "average_pre_return_btc_exposure"
        ]
        return targets, value

    _, raw_exposure = realized(1.0, "PROPORTIONAL_SHRINK_TOWARD_CASH")
    if desired_exposure <= raw_exposure:
        mode = "PROPORTIONAL_SHRINK_TOWARD_CASH"
    else:
        mode = "AFFINE_SHRINK_TOWARD_ONE"
    low, high = 0.0, 1.0
    transformed: dict[date, float] = {}
    achieved = math.nan
    for _ in range(80):
        parameter = (low + high) / 2.0
        transformed, achieved = realized(parameter, mode)
        if achieved < desired_exposure:
            low = parameter
        else:
            high = parameter
    parameter = (low + high) / 2.0
    transformed, achieved = realized(parameter, mode)
    if any(not 0.0 <= value <= 1.0 for value in transformed.values()):
        raise RuntimeError("exposure-matched momentum escaped [0,1]")
    if abs(achieved - desired_exposure) > 1e-10:
        raise RuntimeError("momentum realized-exposure match is not exact")
    return transformed, mode, parameter, achieved


def metric_difference(left: dict[str, Any], right: dict[str, Any], key: str) -> float | None:
    if left.get(key) is None or right.get(key) is None:
        return None
    return float(left[key]) - float(right[key])


def comparison(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    return {
        key: metric_difference(left["metrics"], right["metrics"], key)
        for key in ("total_return", "cagr", "sharpe", "sortino", "maximum_drawdown", "calmar")
    }


def command_analyze(args: argparse.Namespace) -> None:
    checkpoint_path = Path(args.checkpoint)
    manifest_path = Path(args.manifest)
    preflight_path = Path(args.preflight)
    lock, manifest = validate_lock(Path(args.lock), checkpoint_path, manifest_path, preflight_path)
    rows, loaded_manifest = load_rows(Path(args.cache_dir).resolve(), manifest_path)
    if loaded_manifest["content_digest"] != manifest["content_digest"]:
        raise RuntimeError("manifest identity changed while loading")
    prices = open_prices(rows)
    rule = build_rule(prices)
    targets = rule["targets"]
    full_action_days = [day for day in sorted(targets) if PERIODS["full"][0] <= day < PERIODS["full"][1]]
    mean_target = statistics.fmean(targets[day] for day in full_action_days)

    period_results: dict[str, Any] = {}
    for period, (start, end) in PERIODS.items():
        candidate = {
            cost_name: simulate_targets(prices, targets, start, end, rate)
            for cost_name, rate in COSTS.items()
        }
        bnh_targets = {start: 1.0}
        bnh = {
            cost_name: simulate_targets(prices, bnh_targets, start, end, rate)
            for cost_name, rate in COSTS.items()
        }
        period_results[period] = {"candidate": candidate, "buy_and_hold": bnh}

    full_candidate = period_results["full"]["candidate"]["base"]
    full_bnh = period_results["full"]["buy_and_hold"]["base"]
    actual_average_exposure = full_candidate["metrics"]["average_pre_return_btc_exposure"]
    equal_average = simulate_constant_mix(prices, *PERIODS["full"], actual_average_exposure)
    btc_zero_cost = simulate_constant_mix(prices, *PERIODS["full"], 1.0)
    candidate_vol = full_candidate["metrics"]["annualized_volatility"]
    btc_vol = btc_zero_cost["metrics"]["annualized_volatility"]
    volmatch_weight = min(1.0, candidate_vol / btc_vol) if btc_vol > 0 else 0.0
    volmatch = simulate_constant_mix(prices, *PERIODS["full"], volmatch_weight)
    momentum_targets, momentum_match_mode, momentum_match_parameter, momentum_matched_exposure = (
        match_momentum_actual_exposure(
            prices,
            rule["momentum_raw"],
            actual_average_exposure,
            full_action_days,
            *PERIODS["full"],
            COSTS["base"],
        )
    )
    momentum = {
        cost_name: simulate_targets(prices, momentum_targets, *PERIODS["full"], rate)
        for cost_name, rate in COSTS.items()
    }

    comparisons = {
        "candidate_minus_bnh": comparison(full_candidate, full_bnh),
        "candidate_minus_equal_average": comparison(full_candidate, equal_average),
        "candidate_minus_volmatch": comparison(full_candidate, volmatch),
        "candidate_minus_momentum": comparison(full_candidate, momentum["base"]),
        "candidate_minus_equal_average_bootstrap": paired_block_bootstrap(
            full_candidate["daily_returns"], equal_average["daily_returns"]
        ),
        "candidate_minus_momentum_bootstrap": paired_block_bootstrap(
            full_candidate["daily_returns"], momentum["base"]["daily_returns"]
        ),
        "candidate_minus_bnh_monthly_robustness": monthly_robustness(full_candidate, full_bnh),
    }
    target_values = [targets[day] for day in full_action_days]
    momentum_values = [rule["momentum_raw"][day] for day in full_action_days]
    target_mean = statistics.fmean(target_values)
    momentum_mean = statistics.fmean(momentum_values)
    covariance = statistics.fmean(
        (left - target_mean) * (right - momentum_mean)
        for left, right in zip(target_values, momentum_values)
    )
    target_sd = math.sqrt(statistics.fmean((value - target_mean) ** 2 for value in target_values))
    momentum_sd = math.sqrt(statistics.fmean((value - momentum_mean) ** 2 for value in momentum_values))
    correlation = covariance / (target_sd * momentum_sd) if target_sd > 0 and momentum_sd > 0 else None

    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "fixed_rule": "BTCUSD_MONTHLY_SQRT_UPVAR_OVER_DOWNVAR_REALTIME24_CAP1_NEXTDAY",
        "period_results": period_results,
        "full_period_baselines": {
            "equal_average_zero_cost": equal_average,
            "volatility_matched_zero_cost": volmatch,
            "momentum_equal_average": momentum,
        },
        "comparisons": comparisons,
        "diagnostics": {
            "mean_target": mean_target,
            "candidate_actual_mean_exposure": actual_average_exposure,
            "minimum_target": min(target_values),
            "maximum_target": max(target_values),
            "cap_one_fraction": sum(value >= 1.0 - 1e-15 for value in target_values) / len(target_values),
            "target_months": len(target_values),
            "momentum_match_mode": momentum_match_mode,
            "momentum_match_parameter": momentum_match_parameter,
            "momentum_matched_actual_mean_exposure": momentum_matched_exposure,
            "matched_momentum_mean_target": statistics.fmean(momentum_targets[day] for day in full_action_days),
            "raw_momentum_mean_target": momentum_mean,
            "semivol_target_raw_momentum_correlation": correlation,
        },
        "rules": {
            "burn_in_raw_months": BURN_MONTHS,
            "maximum_weight": 1.0,
            "cash_return": 0.0,
            "costs": COSTS,
            "action_timing": "first UTC open completes prior-month inputs; second UTC daily open executes",
            "daily_bootstrap": {
                "block_days": DAILY_BOOTSTRAP_BLOCK,
                "draws": DAILY_BOOTSTRAP_DRAWS,
                "seed": BOOTSTRAP_SEED,
            },
            "monthly_bnh_bootstrap": {
                "block_months": MONTHLY_BOOTSTRAP_BLOCK,
                "draws": MONTHLY_BOOTSTRAP_DRAWS,
                "seed": BOOTSTRAP_SEED,
            },
        },
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "manifest_sha256": sha256_path(manifest_path),
        "preflight_sha256": sha256_path(preflight_path),
        "pre_result_lock_content_digest": lock["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "source_identity_digest": manifest["normalized_rows_digest"],
        "product_effects": "NONE",
        "real_account_authorized": False,
    }
    output["content_digest"] = digest_without_metadata(output)
    write_json(Path(args.output), output)
    print(
        json.dumps(
            {
                "content_digest": output["content_digest"],
                "base_total_return": full_candidate["metrics"]["total_return"],
                "bnh_total_return": full_bnh["metrics"]["total_return"],
            }
        )
    )


def finite_at_least(value: float | None, threshold: float) -> bool:
    return value is not None and math.isfinite(value) and value >= threshold


def finite_greater(value: float | None, threshold: float) -> bool:
    return value is not None and math.isfinite(value) and value > threshold


def command_qualify(args: argparse.Namespace) -> None:
    checkpoint_path = Path(args.checkpoint)
    manifest_path = Path(args.manifest)
    preflight_path = Path(args.preflight)
    lock, _ = validate_lock(Path(args.lock), checkpoint_path, manifest_path, preflight_path)
    result_path = Path(args.input)
    replay_path = Path(args.replay)
    if result_path.resolve() == replay_path.resolve():
        raise RuntimeError("result and replay must be distinct output paths")
    result = read_json(result_path)
    replay = read_json(replay_path)
    verify_self_digest(result, "result")
    verify_self_digest(replay, "replay")
    if result["content_digest"] != replay["content_digest"]:
        raise RuntimeError("independent replay canonical digest differs")
    expected = {
        "checkpoint_sha256": sha256_path(checkpoint_path),
        "manifest_sha256": sha256_path(manifest_path),
        "preflight_sha256": sha256_path(preflight_path),
        "pre_result_lock_content_digest": lock["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
    }
    for label, value in (("result", result), ("replay", replay)):
        for key, expected_value in expected.items():
            if value.get(key) != expected_value:
                raise RuntimeError(f"{label} identity mismatch for {key}")

    periods = result["period_results"]
    full_base = periods["full"]["candidate"]["base"]["metrics"]
    full_stress = periods["full"]["candidate"]["stress"]["metrics"]
    bnh_base = periods["full"]["buy_and_hold"]["base"]["metrics"]
    bnh_stress = periods["full"]["buy_and_hold"]["stress"]["metrics"]
    comparisons = result["comparisons"]
    bnh_diff = comparisons["candidate_minus_bnh"]
    eq_diff = comparisons["candidate_minus_equal_average"]
    vol_diff = comparisons["candidate_minus_volmatch"]
    momentum_diff = comparisons["candidate_minus_momentum"]
    robustness = comparisons["candidate_minus_bnh_monthly_robustness"]
    era_names = ("early_cycle", "cross_cycle", "later_cycle")
    era_candidate = [periods[name]["candidate"]["base"]["metrics"] for name in era_names]
    era_bnh = [periods[name]["buy_and_hold"]["base"]["metrics"] for name in era_names]
    best_three_share = robustness["best_three_month_relative_log_wealth_share"]
    checks = {
        "result_replay_identity": True,
        "base_total_return_strictly_above_bnh": full_base["total_return"] > bnh_base["total_return"],
        "stress_total_return_strictly_above_bnh": full_stress["total_return"] > bnh_stress["total_return"],
        "stress_relative_terminal_wealth_at_least_1_10": full_stress["final_nav"] / bnh_stress["final_nav"] >= 1.10,
        "monthly_bnh_bootstrap_lower_bound_positive": robustness["block_bootstrap_one_sided_90pct_lower_bound"] > 0.0,
        "bnh_cagr_advantage_at_least_2pp": finite_at_least(bnh_diff["cagr"], 0.02),
        "bnh_sharpe_advantage_at_least_0_10": finite_at_least(bnh_diff["sharpe"], 0.10),
        "bnh_sortino_advantage_at_least_0_15": finite_at_least(bnh_diff["sortino"], 0.15),
        "bnh_drawdown_improvement_at_least_10pp": finite_at_least(bnh_diff["maximum_drawdown"], 0.10),
        "candidate_maximum_drawdown_above_minus_50pct": finite_greater(full_base["maximum_drawdown"], -0.50),
        "eqavg_cagr_advantage_at_least_1pp": finite_at_least(eq_diff["cagr"], 0.01),
        "eqavg_sharpe_advantage_at_least_0_10": finite_at_least(eq_diff["sharpe"], 0.10),
        "eqavg_calmar_advantage_at_least_0_10": finite_at_least(eq_diff["calmar"], 0.10),
        "eqavg_bootstrap_probability_at_least_80pct": comparisons["candidate_minus_equal_average_bootstrap"]["probability_candidate_mean_log_difference_positive"] >= 0.80,
        "volmatch_sharpe_advantage_at_least_0_10": finite_at_least(vol_diff["sharpe"], 0.10),
        "volmatch_calmar_advantage_at_least_0_10": finite_at_least(vol_diff["calmar"], 0.10),
        "momentum_cagr_advantage_at_least_1pp": finite_at_least(momentum_diff["cagr"], 0.01),
        "momentum_sharpe_advantage_at_least_0_05": finite_at_least(momentum_diff["sharpe"], 0.05),
        "momentum_bootstrap_probability_at_least_70pct": comparisons["candidate_minus_momentum_bootstrap"]["probability_candidate_mean_log_difference_positive"] >= 0.70,
        "at_least_two_positive_eras": sum(item["total_return"] > 0.0 for item in era_candidate) >= 2,
        "at_least_two_eras_beat_bnh": sum(left["total_return"] > right["total_return"] for left, right in zip(era_candidate, era_bnh)) >= 2,
        "each_era_total_return_at_least_minus_15pct": all(item["total_return"] >= -0.15 for item in era_candidate),
        "each_era_relative_total_return_at_least_minus_20pp": all(left["total_return"] - right["total_return"] >= -0.20 for left, right in zip(era_candidate, era_bnh)),
        "each_era_maximum_drawdown_above_minus_45pct": all(item["maximum_drawdown"] > -0.45 for item in era_candidate),
        "delete_each_complete_year_relative_wealth_above_one": all(value > 1.0 for value in robustness["delete_one_complete_year_relative_terminal_wealth"].values()),
        "best_three_month_share_at_most_50pct": best_three_share is not None and best_three_share <= 0.50,
        "annualized_turnover_at_most_4x": full_base["annualized_turnover"] <= 4.0,
    }
    passed = all(checks.values())
    output = {
        "schema_version": 1,
        "generated_at": utc_now(),
        "qualification_status": "HISTORICAL_SUPPORT_FOR_DEMO_PROPOSAL" if passed else "DOES_NOT_SUPPORT_STOP",
        "gate_checks": checks,
        "failed_checks": [key for key, value in checks.items() if not value],
        "input_content_digest": result["content_digest"],
        "input_sha256": sha256_path(result_path),
        "replay_content_digest": replay["content_digest"],
        "replay_sha256": sha256_path(replay_path),
        "checkpoint_sha256": expected["checkpoint_sha256"],
        "manifest_sha256": expected["manifest_sha256"],
        "preflight_sha256": expected["preflight_sha256"],
        "study_sha256": expected["study_sha256"],
        "pre_result_lock_content_digest": expected["pre_result_lock_content_digest"],
        "next_step": "separately_approved_forward_demo_proposal" if passed else None,
        "product_effects": "NONE",
        "real_account_authorized": False,
    }
    output["content_digest"] = digest_without_metadata(output)
    write_json(Path(args.output), output)
    print(json.dumps({"status": output["qualification_status"], "failed": output["failed_checks"]}))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="BTC monthly upside/downside semivolatility rule replication")
    subparsers = parser.add_subparsers(dest="command", required=True)
    fetch = subparsers.add_parser("fetch")
    fetch.add_argument("--checkpoint", required=True)
    fetch.add_argument("--cache-dir", required=True)
    fetch.add_argument("--output", required=True)
    fetch.set_defaults(func=command_fetch)
    preflight = subparsers.add_parser("preflight")
    preflight.add_argument("--checkpoint", required=True)
    preflight.add_argument("--manifest", required=True)
    preflight.add_argument("--cache-dir", required=True)
    preflight.add_argument("--output", required=True)
    preflight.set_defaults(func=command_preflight)
    lock = subparsers.add_parser("lock")
    lock.add_argument("--checkpoint", required=True)
    lock.add_argument("--manifest", required=True)
    lock.add_argument("--preflight", required=True)
    lock.add_argument("--output", required=True)
    lock.set_defaults(func=command_lock)
    analyze = subparsers.add_parser("analyze")
    analyze.add_argument("--checkpoint", required=True)
    analyze.add_argument("--manifest", required=True)
    analyze.add_argument("--preflight", required=True)
    analyze.add_argument("--lock", required=True)
    analyze.add_argument("--cache-dir", required=True)
    analyze.add_argument("--output", required=True)
    analyze.set_defaults(func=command_analyze)
    qualify = subparsers.add_parser("qualify")
    qualify.add_argument("--checkpoint", required=True)
    qualify.add_argument("--manifest", required=True)
    qualify.add_argument("--preflight", required=True)
    qualify.add_argument("--lock", required=True)
    qualify.add_argument("--input", required=True)
    qualify.add_argument("--replay", required=True)
    qualify.add_argument("--output", required=True)
    qualify.set_defaults(func=command_qualify)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
