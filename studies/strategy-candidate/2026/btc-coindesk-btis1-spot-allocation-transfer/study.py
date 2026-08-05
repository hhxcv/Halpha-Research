from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo


STUDY_DIR = Path(__file__).resolve().parent
STUDY_SLUG = STUDY_DIR.name
DATA_ROOT = Path(
    os.environ.get(
        "HALPHA_BTIS1_DATA_ROOT",
        str(Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / f'{STUDY_SLUG}'),
    )
)
RAW_DIR = DATA_ROOT / "raw"
FETCH_MANIFEST = DATA_ROOT / "fetch_manifest.json"
NY = ZoneInfo("America/New_York")

SEMANTIC_FILES = (
    "README.md",
    "sources.md",
    "preregistration.md",
    "checkpoint.json",
    "study.py",
)
OUTCOME_FILES = (
    "source_manifest.json",
    "preflight.json",
    "analysis.json",
    "replay.json",
    "qualification.json",
    "result.md",
)

BINANCE_ROOT = "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h"
BINANCE_DAILY_ROOT = "https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1h"
TERMINAL_UTC_ARCHIVE_DATE = "2026-07-01"
FIRST_ARCHIVE_MONTH = date(2017, 8, 1)
LAST_ARCHIVE_MONTH = date(2026, 6, 1)
FIRST_REFERENCE_DATE = date(2017, 8, 17)
EVALUATION_START = date(2023, 10, 16)
SPLIT_DATE = date(2025, 2, 21)
TERMINAL_DATE = date(2026, 6, 30)
HALF_LIVES = (1.0, 2.5, 5.0, 10.0, 20.0, 40.0)
PAIR_INDEXES = ((0, 2), (1, 3), (2, 4), (3, 5))
INDICATOR_LEVELS = (-1.0, -0.5, 0.0, 0.5, 1.0)


class StudyError(RuntimeError):
    pass


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        + "\n",
        encoding="utf-8",
    )


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def months_between(first: date, last: date) -> tuple[str, ...]:
    values: list[str] = []
    cursor = first
    while cursor <= last:
        values.append(cursor.strftime("%Y-%m"))
        cursor = (
            date(cursor.year + 1, 1, 1)
            if cursor.month == 12
            else date(cursor.year, cursor.month + 1, 1)
        )
    return tuple(values)


MONTHS = months_between(FIRST_ARCHIVE_MONTH, LAST_ARCHIVE_MONTH)


def _expected_source_objects() -> tuple[dict[str, str], ...]:
    objects: list[dict[str, str]] = []
    for month in MONTHS:
        archive_name = f"BTCUSDT-1h-{month}.zip"
        relative = f"raw/binance/{archive_name}"
        url = f"{BINANCE_ROOT}/{archive_name}"
        objects.extend(
            (
                {"path": f"{relative}.CHECKSUM", "url": f"{url}.CHECKSUM"},
                {"path": relative, "url": url},
            )
        )
    terminal_name = f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
    terminal_relative = f"raw/binance/daily/{terminal_name}"
    terminal_url = f"{BINANCE_DAILY_ROOT}/{terminal_name}"
    objects.extend(
        (
            {
                "path": f"{terminal_relative}.CHECKSUM",
                "url": f"{terminal_url}.CHECKSUM",
            },
            {"path": terminal_relative, "url": terminal_url},
        )
    )
    return tuple(sorted(objects, key=lambda item: item["path"]))


def _verified_source_identity() -> str:
    if not FETCH_MANIFEST.exists():
        raise StudyError("fetch manifest missing")
    seal = verify_seal()
    manifest = read_json(FETCH_MANIFEST)
    if manifest.get("seal_semantic_digest") != seal["semantic_digest"]:
        raise StudyError("fetch manifest was not created under the current semantic seal")
    objects = manifest.get("objects")
    if not isinstance(objects, list):
        raise StudyError("fetch manifest objects must be a list")

    expected = _expected_source_objects()
    manifest_rows: list[dict[str, Any]] = []
    for item in objects:
        if not isinstance(item, dict):
            raise StudyError("fetch manifest contains a non-object entry")
        try:
            manifest_rows.append(
                {
                    "path": str(item["path"]),
                    "sha256": str(item["sha256"]),
                    "size": int(item["size"]),
                    "url": str(item["url"]),
                }
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise StudyError("malformed fetch manifest object identity") from exc
    manifest_rows.sort(key=lambda item: item["path"])

    current_rows: list[dict[str, Any]] = []
    for item in expected:
        path = DATA_ROOT.joinpath(*item["path"].split("/"))
        if not path.is_file():
            raise StudyError(f"expected source object missing: {item['path']}")
        current_rows.append(
            {
                "path": item["path"],
                "sha256": sha256_file(path),
                "size": path.stat().st_size,
                "url": item["url"],
            }
        )
    if manifest_rows != current_rows:
        raise StudyError(
            "fetch manifest object set or current raw bytes differ from the frozen identity"
        )
    identity = sha256_bytes(canonical_bytes(current_rows))
    if manifest.get("object_identity_digest") != identity:
        raise StudyError("fetch manifest identity digest is not derivable from current raw bytes")
    return identity


def _download(url: str, destination: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        return {
            "url": url,
            "path": str(destination.relative_to(DATA_ROOT)).replace("\\", "/"),
            "size": destination.stat().st_size,
            "sha256": sha256_file(destination),
            "cached": True,
            "headers": {},
        }
    request = urllib.request.Request(
        url, headers={"User-Agent": "Halpha-research-source-audit/1.0"}
    )
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                payload = response.read()
                headers = dict(response.headers.items())
            partial = destination.with_name(destination.name + ".part")
            partial.write_bytes(payload)
            os.replace(partial, destination)
            return {
                "url": url,
                "path": str(destination.relative_to(DATA_ROOT)).replace("\\", "/"),
                "size": len(payload),
                "sha256": sha256_bytes(payload),
                "cached": False,
                "headers": headers,
            }
        except Exception as exc:  # pragma: no cover - network path
            last_error = exc
            if attempt < 2:
                time.sleep(1 + attempt)
    raise StudyError(f"download failed: {url}: {last_error}")


def _checksum(payload: bytes, archive_name: str) -> str:
    text = payload.decode("utf-8", errors="strict").strip()
    match = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    if match is None or archive_name not in text:
        raise StudyError(f"malformed official checksum: {archive_name}")
    return match.group(1).lower()


def _fetch_month(month: str) -> list[dict[str, Any]]:
    archive_name = f"BTCUSDT-1h-{month}.zip"
    url = f"{BINANCE_ROOT}/{archive_name}"
    directory = RAW_DIR / "binance"
    checksum_path = directory / f"{archive_name}.CHECKSUM"
    archive_path = directory / archive_name
    checksum_meta = _download(f"{url}.CHECKSUM", checksum_path)
    expected = _checksum(checksum_path.read_bytes(), archive_name)
    archive_meta = _download(url, archive_path)
    if archive_meta["sha256"] != expected:
        raise StudyError(f"official checksum mismatch: {archive_name}")
    archive_meta["official_sha256"] = expected
    archive_meta["official_checksum_path"] = checksum_meta["path"]
    return [checksum_meta, archive_meta]


def _fetch_terminal_day() -> list[dict[str, Any]]:
    archive_name = f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
    url = f"{BINANCE_DAILY_ROOT}/{archive_name}"
    directory = RAW_DIR / "binance" / "daily"
    checksum_path = directory / f"{archive_name}.CHECKSUM"
    archive_path = directory / archive_name
    checksum_meta = _download(f"{url}.CHECKSUM", checksum_path)
    expected = _checksum(checksum_path.read_bytes(), archive_name)
    archive_meta = _download(url, archive_path)
    if archive_meta["sha256"] != expected:
        raise StudyError(f"official checksum mismatch: {archive_name}")
    archive_meta["official_sha256"] = expected
    archive_meta["official_checksum_path"] = checksum_meta["path"]
    return [checksum_meta, archive_meta]


def command_fetch() -> None:
    seal = verify_seal()
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    objects: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {pool.submit(_fetch_month, month): month for month in MONTHS}
        for future in as_completed(futures):
            month = futures[future]
            try:
                objects.extend(future.result())
            except Exception as exc:
                raise StudyError(f"failed archive month {month}: {exc}") from exc
    objects.extend(_fetch_terminal_day())
    objects.sort(key=lambda item: item["path"])
    identity_rows = [
        {
            "path": item["path"],
            "sha256": item["sha256"],
            "size": item["size"],
            "url": item["url"],
        }
        for item in objects
    ]
    payload = {
        "schema_version": 1,
        "study": STUDY_SLUG,
        "acquired_at_utc": utc_now(),
        "seal_semantic_digest": seal["semantic_digest"],
        "data_root": str(DATA_ROOT),
        "objects": objects,
        "object_identity_digest": sha256_bytes(canonical_bytes(identity_rows)),
    }
    write_json(FETCH_MANIFEST, payload)
    verified_identity = _verified_source_identity()
    print(
        json.dumps(
            {
                "status": "FETCHED",
                "objects": len(objects),
                "identity_digest": verified_identity,
                "data_root": str(DATA_ROOT),
            },
            ensure_ascii=False,
        )
    )


def _archive_path(month: str) -> Path:
    archive_name = f"BTCUSDT-1h-{month}.zip"
    archive = RAW_DIR / "binance" / archive_name
    checksum = RAW_DIR / "binance" / f"{archive_name}.CHECKSUM"
    if not archive.exists() or not checksum.exists():
        raise StudyError(f"missing archive/checksum: {archive_name}")
    expected = _checksum(checksum.read_bytes(), archive_name)
    if sha256_file(archive) != expected:
        raise StudyError(f"checksum changed: {archive_name}")
    return archive


def _terminal_archive_path() -> Path:
    archive_name = f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
    directory = RAW_DIR / "binance" / "daily"
    archive = directory / archive_name
    checksum = directory / f"{archive_name}.CHECKSUM"
    if not archive.exists() or not checksum.exists():
        raise StudyError(f"missing archive/checksum: {archive_name}")
    expected = _checksum(checksum.read_bytes(), archive_name)
    if sha256_file(archive) != expected:
        raise StudyError(f"checksum changed: {archive_name}")
    return archive


def _rows(archive: Path) -> Iterable[list[str]]:
    with zipfile.ZipFile(archive, "r") as bundle:
        members = [
            name
            for name in bundle.namelist()
            if not name.endswith("/") and name.lower().endswith(".csv")
        ]
        if len(members) != 1:
            raise StudyError(f"{archive.name} must contain exactly one CSV")
        with bundle.open(members[0], "r") as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", newline="")
            for row_number, row in enumerate(csv.reader(text), start=1):
                if not row:
                    continue
                if row_number == 1 and not row[0].strip().isdigit():
                    continue
                yield row


def _timestamp(raw: str) -> datetime:
    value = int(raw)
    if value >= 100_000_000_000_000:
        seconds = value / 1_000_000
    elif value >= 100_000_000_000:
        seconds = value / 1_000
    else:
        raise StudyError(f"ambiguous timestamp: {raw}")
    result = datetime.fromtimestamp(seconds, tz=UTC)
    if result.minute != 0 or result.second != 0 or result.microsecond != 0:
        raise StudyError(f"hourly timestamp is not exact: {raw}")
    return result


@dataclass(frozen=True)
class PriceData:
    references: dict[date, float]
    base_execution: dict[date, float]
    stress_execution: dict[date, float]
    source_identity_digest: str


def _parse_prices() -> PriceData:
    source_identity = _verified_source_identity()
    references: dict[date, float] = {}
    base: dict[date, float] = {}
    stress: dict[date, float] = {}
    seen_times: set[datetime] = set()
    archives = [_archive_path(month) for month in MONTHS]
    terminal_archive = _terminal_archive_path()
    archives.append(terminal_archive)
    terminal_cutoff = datetime(2026, 7, 1, 2, 0, tzinfo=UTC)
    for archive in archives:
        for row in _rows(archive):
            if len(row) < 12:
                raise StudyError(f"short row in {archive.name}")
            opened = _timestamp(row[0].strip())
            if archive == terminal_archive and opened > terminal_cutoff:
                continue
            if opened in seen_times:
                raise StudyError(f"duplicate hourly open: {opened.isoformat()}")
            seen_times.add(opened)
            try:
                open_value, high, low, close = (
                    float(row[1]),
                    float(row[2]),
                    float(row[3]),
                    float(row[4]),
                )
            except ValueError as exc:
                raise StudyError(f"non-numeric OHLC in {archive.name}") from exc
            values = (open_value, high, low, close)
            if not all(math.isfinite(value) and value > 0 for value in values):
                raise StudyError(f"non-positive/non-finite OHLC in {archive.name}")
            if high < max(open_value, close) or low > min(open_value, close):
                raise StudyError(f"invalid OHLC ordering in {archive.name}")
            local = opened.astimezone(NY)
            if local.minute != 0:
                raise StudyError(f"local timestamp not on hour: {local.isoformat()}")
            local_day = local.date()
            if local.hour == 15:
                if local_day in references:
                    raise StudyError(f"duplicate 16:00 ET reference: {local_day}")
                references[local_day] = round(close, 2)
            if local.hour == 21:
                if local_day in base:
                    raise StudyError(f"duplicate base execution: {local_day}")
                base[local_day] = open_value
            if local.hour == 22:
                if local_day in stress:
                    raise StudyError(f"duplicate stress execution: {local_day}")
                stress[local_day] = open_value
    return PriceData(
        references=references,
        base_execution=base,
        stress_execution=stress,
        source_identity_digest=source_identity,
    )


def _date_range(first: date, last: date) -> Iterable[date]:
    cursor = first
    while cursor <= last:
        yield cursor
        cursor += timedelta(days=1)


def _nth_weekday(year: int, month: int, weekday: int, occurrence: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (occurrence - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    next_month = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    cursor = next_month - timedelta(days=1)
    return cursor - timedelta(days=(cursor.weekday() - weekday) % 7)


def _fixed_reserve_holiday(day: date) -> date:
    return day + timedelta(days=1) if day.weekday() == 6 else day


def reserve_bank_holidays(year: int) -> set[date]:
    fixed = [
        date(year, 1, 1),
        date(year, 7, 4),
        date(year, 11, 11),
        date(year, 12, 25),
    ]
    if year >= 2021:
        fixed.append(date(year, 6, 19))
    holidays = {_fixed_reserve_holiday(day) for day in fixed}
    holidays.update(
        {
            _nth_weekday(year, 1, 0, 3),
            _nth_weekday(year, 2, 0, 3),
            _last_weekday(year, 5, 0),
            _nth_weekday(year, 9, 0, 1),
            _nth_weekday(year, 10, 0, 2),
            _nth_weekday(year, 11, 3, 4),
        }
    )
    return holidays


HOLIDAYS = set().union(*(reserve_bank_holidays(year) for year in range(2017, 2027)))


def is_rebalance_day(day: date) -> bool:
    return day.weekday() < 5 and day not in HOLIDAYS


def _validate_prices(prices: PriceData) -> None:
    for day in _date_range(FIRST_REFERENCE_DATE, TERMINAL_DATE):
        if day not in prices.references:
            raise StudyError(f"missing continuous 16:00 ET reference: {day}")
    for day in _date_range(EVALUATION_START, TERMINAL_DATE):
        if day not in prices.base_execution:
            raise StudyError(f"missing base daily mark/execution: {day}")
        if day not in prices.stress_execution:
            raise StudyError(f"missing stress daily mark/execution: {day}")
    if not is_rebalance_day(EVALUATION_START):
        raise StudyError("frozen evaluation start is not a rebalance day")
    if not is_rebalance_day(SPLIT_DATE):
        raise StudyError("frozen split is not a rebalance day")


def _moving_average(recent_first: list[float], half_life: float) -> float:
    if len(recent_first) != 180:
        raise StudyError("BTI moving average requires exactly 180 prices")
    decay = 0.5 ** (1.0 / half_life)
    normalization = 1.0 / (1.0 - decay**180)
    return sum(
        (1.0 - decay) * decay**index * normalization * value
        for index, value in enumerate(recent_first)
    )


def raw_indicator(
    day: date,
    references: dict[date, float],
) -> tuple[int, float, tuple[int, ...], tuple[float, ...]]:
    recent = [
        references[day - timedelta(days=offset)]
        for offset in range(180)
    ]
    averages = tuple(_moving_average(recent, half_life) for half_life in HALF_LIVES)
    components = tuple(
        1 if averages[short] >= averages[long] else -1
        for short, long in PAIR_INDEXES
    )
    indicator = sum(components) / 4.0
    if indicator not in INDICATOR_LEVELS:
        raise StudyError(f"impossible BTI value: {indicator}")
    level_index = INDICATOR_LEVELS.index(indicator)
    return level_index, indicator, components, averages


@dataclass(frozen=True)
class AppliedRecord:
    day: date
    raw_index: int
    raw_indicator: float
    applied_index: int
    applied_indicator: float
    target_weight: float
    changed: bool
    components: tuple[int, ...]


def _applied_records(prices: PriceData) -> dict[date, AppliedRecord]:
    first_complete = FIRST_REFERENCE_DATE + timedelta(days=179)
    records: dict[date, AppliedRecord] = {}
    previous: int | None = None
    for day in _date_range(first_complete, TERMINAL_DATE):
        if not is_rebalance_day(day):
            continue
        raw_index, indicator, components, _ = raw_indicator(day, prices.references)
        if previous is None:
            applied = raw_index
        else:
            applied = min(max(raw_index, previous - 2), previous + 2)
        changed = previous is None or applied != previous
        record = AppliedRecord(
            day=day,
            raw_index=raw_index,
            raw_indicator=indicator,
            applied_index=applied,
            applied_indicator=INDICATOR_LEVELS[applied],
            target_weight=(INDICATOR_LEVELS[applied] + 1.0) / 2.0,
            changed=changed,
            components=components,
        )
        records[day] = record
        previous = applied
    if EVALUATION_START not in records or SPLIT_DATE not in records:
        raise StudyError("required evaluation record is absent")
    return records


def _rebalance(
    cash: float,
    btc: float,
    price: float,
    target_weight: float,
    cost_rate: float,
) -> tuple[float, float, float, float]:
    equity = cash + btc * price
    current_notional = btc * price
    if target_weight * equity >= current_notional:
        target_notional = (
            target_weight * (equity + cost_rate * current_notional)
            / (1.0 + target_weight * cost_rate)
        )
    else:
        target_notional = (
            target_weight * (equity - cost_rate * current_notional)
            / (1.0 - target_weight * cost_rate)
        )
    cost = cost_rate * abs(target_notional - current_notional)
    new_equity = equity - cost
    new_cash = new_equity - target_notional
    new_btc = target_notional / price
    if new_cash < -1e-10 or not all(
        math.isfinite(value)
        for value in (target_notional, cost, new_equity, new_cash, new_btc)
    ):
        raise StudyError("invalid post-cost rebalance ledger")
    new_cash = max(new_cash, 0.0)
    achieved = target_notional / new_equity if new_equity > 0 else 0.0
    if not math.isclose(achieved, target_weight, rel_tol=0.0, abs_tol=1e-12):
        raise StudyError("post-cost target weight was not solved exactly")
    turnover = abs(target_notional - current_notional) / equity
    return new_cash, new_btc, cost, turnover


def _maximum_drawdown(values: list[float]) -> float:
    peak = values[0]
    worst = 0.0
    for value in values:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1.0)
    return worst


def _simulate(
    records: dict[date, AppliedRecord],
    prices: dict[date, float],
    start: date,
    end: date,
    cost_rate: float,
) -> dict[str, Any]:
    if start >= end:
        raise StudyError("simulation interval is empty")
    cash = 1.0
    btc = 0.0
    wealth = [1.0]
    weights: list[float] = []
    rebalances = 0
    turnover = 0.0
    total_cost = 0.0
    for day in _date_range(start, end):
        price = prices[day]
        should_trade = False
        if day == start:
            if day not in records:
                raise StudyError(f"simulation start lacks applied target: {day}")
            should_trade = True
        elif day < end and day in records and records[day].changed:
            should_trade = True
        if should_trade:
            cash, btc, cost, current_turnover = _rebalance(
                cash,
                btc,
                price,
                records[day].target_weight,
                cost_rate,
            )
            total_cost += cost
            turnover += current_turnover
            rebalances += 1
        equity = cash + btc * price
        wealth.append(equity)
        weights.append((btc * price / equity) if equity > 0 else 0.0)

    first_price = prices[start]
    bh_btc = 1.0 / (first_price * (1.0 + cost_rate))
    bh_wealth = [1.0] + [bh_btc * prices[day] for day in _date_range(start, end)]
    terminal = wealth[-1]
    bh_terminal = bh_wealth[-1]
    strategy_mdd = _maximum_drawdown(wealth)
    bh_mdd = _maximum_drawdown(bh_wealth)
    elapsed_days = (end - start).days
    return {
        "start": start.isoformat(),
        "end_mark": end.isoformat(),
        "calendar_marks": elapsed_days + 1,
        "strategy_terminal": terminal,
        "bh_terminal": bh_terminal,
        "relative_to_bh": terminal / bh_terminal - 1.0,
        "strategy_maximum_drawdown": strategy_mdd,
        "bh_maximum_drawdown": bh_mdd,
        "mdd_improvement": strategy_mdd - bh_mdd,
        "rebalances": rebalances,
        "turnover": turnover,
        "annualized_turnover": turnover / elapsed_days * 365.25,
        "total_cost_paid": total_cost,
        "average_actual_btc_weight": sum(weights) / len(weights),
        "terminal_btc_weight": weights[-1],
    }


def _analysis(prices: PriceData) -> dict[str, Any]:
    records = _applied_records(prices)
    diagnostics = [
        {
            "date": day.isoformat(),
            "raw_indicator": record.raw_indicator,
            "applied_indicator": record.applied_indicator,
            "target_weight": record.target_weight,
            "changed": record.changed,
            "components": list(record.components),
        }
        for day, record in sorted(records.items())
        if EVALUATION_START <= day < TERMINAL_DATE
    ]
    scenarios: dict[str, Any] = {}
    for name, cost_rate, execution_prices in (
        ("base", 0.002, prices.base_execution),
        ("stress", 0.005, prices.stress_execution),
    ):
        scenarios[name] = {
            "full": _simulate(
                records,
                execution_prices,
                EVALUATION_START,
                TERMINAL_DATE,
                cost_rate,
            ),
            "early": _simulate(
                records,
                execution_prices,
                EVALUATION_START,
                SPLIT_DATE,
                cost_rate,
            ),
            "late": _simulate(
                records,
                execution_prices,
                SPLIT_DATE,
                TERMINAL_DATE,
                cost_rate,
            ),
        }
    core = {
        "schema_version": 1,
        "candidate_family_id": "BTC_COINDESK_BTIS1_BINANCE_SPOT_TRANSFER_2026",
        "source_identity_digest": prices.source_identity_digest,
        "evaluation": {
            "first_rebalance": EVALUATION_START.isoformat(),
            "split_date": SPLIT_DATE.isoformat(),
            "terminal_mark": TERMINAL_DATE.isoformat(),
            "eligible_rebalance_days": len(diagnostics),
            "applied_change_days": sum(item["changed"] for item in diagnostics),
        },
        "scenarios": scenarios,
        "indicator_diagnostics": diagnostics,
    }
    return {"canonical_digest": sha256_bytes(canonical_bytes(core)), "core": core}


def command_self_check() -> None:
    increasing = [100.0 + index for index in range(180)]
    recent = list(reversed(increasing))
    if not _moving_average(recent, 1.0) > _moving_average(recent, 5.0):
        raise StudyError("EWMA direction self-check failed")
    if min(max(4, 0 - 2), 0 + 2) != 2:
        raise StudyError("maximum level change self-check failed")
    cash, btc, _, _ = _rebalance(1.0, 0.0, 100.0, 0.75, 0.01)
    equity = cash + btc * 100.0
    if not math.isclose(btc * 100.0 / equity, 0.75, rel_tol=0, abs_tol=1e-12):
        raise StudyError("partial allocation buy ledger self-check failed")
    cash, btc, _, _ = _rebalance(cash, btc, 100.0, 0.25, 0.01)
    equity = cash + btc * 100.0
    if not math.isclose(btc * 100.0 / equity, 0.25, rel_tol=0, abs_tol=1e-12):
        raise StudyError("partial allocation sell ledger self-check failed")
    if date(2024, 1, 1) not in HOLIDAYS:
        raise StudyError("fixed holiday self-check failed")
    if date(2023, 11, 10) in HOLIDAYS:
        raise StudyError("Saturday Federal Reserve rule self-check failed")
    if date(2024, 11, 28) not in HOLIDAYS:
        raise StudyError("Thanksgiving self-check failed")
    print(
        json.dumps(
            {
                "status": "PASS",
                "ewma": True,
                "maximum_level_change": True,
                "partial_cost_ledger": True,
                "reserve_holiday_rules": True,
                "zoneinfo": str(NY),
            },
            ensure_ascii=False,
        )
    )


def _seal() -> dict[str, Any]:
    hashes = {name: sha256_file(STUDY_DIR / name) for name in SEMANTIC_FILES}
    return {
        "schema_version": 1,
        "sealed_at_utc": utc_now(),
        "semantic_files": hashes,
        "semantic_digest": sha256_bytes(canonical_bytes(hashes)),
        "status": "SEALED_BEFORE_TRANSFER_OUTCOME",
    }


def command_seal() -> None:
    for name in SEMANTIC_FILES:
        if not (STUDY_DIR / name).exists():
            raise StudyError(f"missing semantic file: {name}")
    for name in OUTCOME_FILES:
        if (STUDY_DIR / name).exists():
            raise StudyError(f"refuse seal after outcome-side file exists: {name}")
    payload = _seal()
    write_json(STUDY_DIR / "seal.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def verify_seal() -> dict[str, Any]:
    path = STUDY_DIR / "seal.json"
    if not path.exists():
        raise StudyError("seal missing")
    payload = read_json(path)
    hashes = {name: sha256_file(STUDY_DIR / name) for name in SEMANTIC_FILES}
    if payload.get("semantic_files") != hashes:
        raise StudyError("semantic file differs from seal")
    if payload.get("semantic_digest") != sha256_bytes(canonical_bytes(hashes)):
        raise StudyError("semantic digest differs from seal")
    return payload


def command_preflight() -> None:
    seal = verify_seal()
    try:
        prices = _parse_prices()
        _validate_prices(prices)
        first_complete = FIRST_REFERENCE_DATE + timedelta(days=179)
        payload = {
            "schema_version": 1,
            "status": "PASS",
            "seal_semantic_digest": seal["semantic_digest"],
            "source_identity_digest": prices.source_identity_digest,
            "coverage": {
                "reference_first": min(prices.references).isoformat(),
                "reference_last": max(prices.references).isoformat(),
                "reference_count": len(prices.references),
                "first_complete_indicator_date": first_complete.isoformat(),
                "state_reconstruction_rebalance_days": sum(
                    1
                    for day in _date_range(first_complete, TERMINAL_DATE)
                    if is_rebalance_day(day)
                ),
                "evaluation_first": EVALUATION_START.isoformat(),
                "split": SPLIT_DATE.isoformat(),
                "terminal": TERMINAL_DATE.isoformat(),
            },
            "quality": {
                "official_checksums_reverified": True,
                "continuous_calendar_reference_prices": True,
                "required_daily_execution_and_mark_prices": True,
                "valid_unique_ohlc": True,
                "timezone_and_holiday_boundaries_closed": True,
                "no_fill_or_provider_substitution": True,
            },
        }
    except Exception as exc:
        payload = {
            "schema_version": 1,
            "status": "FAIL",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        write_json(STUDY_DIR / "preflight.json", payload)
        raise
    manifest = read_json(FETCH_MANIFEST)
    source_manifest = {
        "schema_version": 1,
        "source_identity_digest": prices.source_identity_digest,
        "fetch_manifest_sha256": sha256_file(FETCH_MANIFEST),
        "objects": [
            {
                "path": item["path"],
                "sha256": item["sha256"],
                "size": item["size"],
                "url": item["url"],
            }
            for item in manifest["objects"]
        ],
        "raw_values_committed": False,
    }
    write_json(STUDY_DIR / "source_manifest.json", source_manifest)
    write_json(STUDY_DIR / "preflight.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def _require_preflight() -> dict[str, Any]:
    path = STUDY_DIR / "preflight.json"
    if not path.exists():
        raise StudyError("preflight missing")
    payload = read_json(path)
    if payload.get("status") != "PASS":
        raise StudyError("preflight did not pass")
    return payload


def command_analyze() -> None:
    seal = verify_seal()
    preflight = _require_preflight()
    prices = _parse_prices()
    _validate_prices(prices)
    if prices.source_identity_digest != preflight["source_identity_digest"]:
        raise StudyError("raw identity differs from preflight")
    result = _analysis(prices)
    payload = {
        "schema_version": 1,
        "status": "ANALYZED_NOT_YET_QUALIFIED",
        "seal_semantic_digest": seal["semantic_digest"],
        **result,
    }
    write_json(STUDY_DIR / "analysis.json", payload)
    print(
        json.dumps(
            {
                "status": payload["status"],
                "canonical_digest": payload["canonical_digest"],
                "evaluation": payload["core"]["evaluation"],
            },
            ensure_ascii=False,
        )
    )


def command_replay() -> None:
    seal = verify_seal()
    _require_preflight()
    analysis = read_json(STUDY_DIR / "analysis.json")
    prices = _parse_prices()
    _validate_prices(prices)
    replayed = _analysis(prices)
    exact = (
        replayed["canonical_digest"] == analysis.get("canonical_digest")
        and replayed["core"] == analysis.get("core")
    )
    payload = {
        "schema_version": 1,
        "status": "PASS" if exact else "FAIL",
        "seal_semantic_digest": seal["semantic_digest"],
        "analysis_digest": analysis.get("canonical_digest"),
        "replay_digest": replayed["canonical_digest"],
        "exact_core_equality": exact,
    }
    write_json(STUDY_DIR / "replay.json", payload)
    if not exact:
        raise StudyError("deterministic raw-object recomputation mismatch")
    print(json.dumps(payload, ensure_ascii=False))


def command_qualify() -> None:
    seal = verify_seal()
    preflight = _require_preflight()
    analysis = read_json(STUDY_DIR / "analysis.json")
    replay = read_json(STUDY_DIR / "replay.json")
    raw_identity = _verified_source_identity()
    analysis_digest = analysis.get("canonical_digest")
    if analysis.get("status") != "ANALYZED_NOT_YET_QUALIFIED":
        raise StudyError("analysis status is not eligible for qualification")
    if sha256_bytes(canonical_bytes(analysis.get("core"))) != analysis_digest:
        raise StudyError("analysis core is not derivable from its canonical digest")
    if preflight.get("seal_semantic_digest") != seal["semantic_digest"]:
        raise StudyError("preflight belongs to a different semantic seal")
    if analysis.get("seal_semantic_digest") != seal["semantic_digest"]:
        raise StudyError("analysis belongs to a different semantic seal")
    if analysis.get("core", {}).get("source_identity_digest") != raw_identity:
        raise StudyError("analysis source identity differs from current verified raw bytes")
    if preflight.get("source_identity_digest") != raw_identity:
        raise StudyError("preflight source identity differs from current verified raw bytes")
    if replay.get("seal_semantic_digest") != seal["semantic_digest"]:
        raise StudyError("recomputation belongs to a different semantic seal")
    if (
        replay.get("status") != "PASS"
        or not replay.get("exact_core_equality")
        or replay.get("analysis_digest") != analysis_digest
        or replay.get("replay_digest") != analysis_digest
    ):
        raise StudyError("replay gate failed")
    scenarios = analysis["core"]["scenarios"]
    base = scenarios["base"]["full"]
    stress = scenarios["stress"]["full"]
    gates = {
        "identity_formula_calendar_deterministic_recompute": preflight["status"]
        == "PASS",
        "base_terminal_strictly_above_bh": base["strategy_terminal"]
        > base["bh_terminal"],
        "stress_terminal_strictly_above_bh": stress["strategy_terminal"]
        > stress["bh_terminal"],
        "stress_terminal_strictly_above_one": stress["strategy_terminal"] > 1.0,
        "stress_relative_to_bh_min_inclusive": stress["relative_to_bh"] >= 0.10,
        "base_mdd_improvement_min_inclusive": base["mdd_improvement"] >= 0.10,
        "stress_mdd_improvement_min_inclusive": stress["mdd_improvement"] >= 0.10,
        "early_stress_relative_to_bh_strictly_positive": scenarios["stress"]["early"][
            "relative_to_bh"
        ]
        > 0.0,
        "late_stress_relative_to_bh_strictly_positive": scenarios["stress"]["late"][
            "relative_to_bh"
        ]
        > 0.0,
    }
    passed = all(gates.values())
    payload = {
        "schema_version": 1,
        "status": "PASS" if passed else "FAIL",
        "conclusion": "SUPPORTS_WITHIN_SCOPE" if passed else "DOES_NOT_SUPPORT",
        "canonical_digest": analysis["canonical_digest"],
        "gates": gates,
        "failed_gates": [name for name, passed_gate in gates.items() if not passed_gate],
        "scope": (
            "post-launch historical Binance Spot transfer only; any PASS permits proposing "
            "separately authorized Demo/paper validation, never product or account action"
        ),
    }
    write_json(STUDY_DIR / "qualification.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=("self-check", "seal", "fetch", "preflight", "analyze", "replay", "qualify"),
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    commands = {
        "self-check": command_self_check,
        "seal": command_seal,
        "fetch": command_fetch,
        "preflight": command_preflight,
        "analyze": command_analyze,
        "replay": command_replay,
        "qualify": command_qualify,
    }
    try:
        commands[args.command]()
    except Exception as exc:
        print(
            json.dumps(
                {
                    "status": "ERROR",
                    "command": args.command,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
