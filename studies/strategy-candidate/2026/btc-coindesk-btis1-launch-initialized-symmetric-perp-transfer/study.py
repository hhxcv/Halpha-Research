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
from datetime import UTC, date, datetime, time as day_time, timedelta
from pathlib import Path
from typing import Any, Iterable, Iterator
from zoneinfo import ZoneInfo


STUDY_DIR = Path(__file__).resolve().parent
STUDY_SLUG = STUDY_DIR.name
DATA_ROOT = Path(
    os.environ.get(
        "HALPHA_BTIS1_SYMMETRIC_PERP_DATA_ROOT",
        str(Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / f'{STUDY_SLUG}'),
    )
)
RAW_DIR = DATA_ROOT / "raw"
FETCH_MANIFEST = DATA_ROOT / "fetch_manifest.json"
NY = ZoneInfo("America/New_York")

MECHANISM_FAMILY_ID = "BTC_COINDESK_BTIS1_TREND_2026"
CANDIDATE_FAMILY_ID = "BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_TRANSFER_2026"
CANDIDATE_ID = "BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_SYMMETRIC_PERP_2026"
SIBLING_PATH = (
    "research/studies/strategy-candidate/2026/"
    "btc-coindesk-btis1-launch-initialized-spot-transfer"
)

SEMANTIC_FILES = (
    "README.md",
    "sources.md",
    "preregistration.md",
    "checkpoint.json",
    "study.py",
)
POST_SEAL_FILES = (
    "source_manifest.json",
    "preflight.json",
    "analysis.json",
    "replay.json",
    "qualification.json",
    "result.md",
)

BINANCE_ROOT = "https://data.binance.vision/data"
SPOT_MONTHLY_ROOT = f"{BINANCE_ROOT}/spot/monthly/klines/BTCUSDT/1h"
SPOT_DAILY_ROOT = f"{BINANCE_ROOT}/spot/daily/klines/BTCUSDT/1h"
CONTRACT_MONTHLY_ROOT = f"{BINANCE_ROOT}/futures/um/monthly/klines/BTCUSDT/1h"
CONTRACT_DAILY_ROOT = f"{BINANCE_ROOT}/futures/um/daily/klines/BTCUSDT/1h"
MARK_MONTHLY_ROOT = f"{BINANCE_ROOT}/futures/um/monthly/markPriceKlines/BTCUSDT/1h"
MARK_DAILY_ROOT = f"{BINANCE_ROOT}/futures/um/daily/markPriceKlines/BTCUSDT/1h"
FUNDING_MONTHLY_ROOT = f"{BINANCE_ROOT}/futures/um/monthly/fundingRate/BTCUSDT"
FUNDING_DAILY_ROOT = f"{BINANCE_ROOT}/futures/um/daily/fundingRate/BTCUSDT"

SPOT_FIRST_MONTH = date(2023, 4, 1)
PERP_FIRST_MONTH = date(2023, 10, 1)
LAST_MONTH = date(2026, 6, 1)
TERMINAL_UTC_ARCHIVE_DATE = "2026-07-01"

SOURCE_START = date(2023, 4, 20)
EVALUATION_START = date(2023, 10, 16)
SPLIT_DATE = date(2025, 2, 21)
TERMINAL_DATE = date(2026, 6, 30)
LAST_ACTION_DATE = TERMINAL_DATE - timedelta(days=1)

HALF_LIVES = (1.0, 2.5, 5.0, 10.0, 20.0, 40.0)
PAIR_INDEXES = ((0, 2), (1, 3), (2, 4), (3, 5))
INDICATOR_LEVELS = (-1.0, -0.5, 0.0, 0.5, 1.0)

BASE_EXECUTION_HOUR = 21
STRESS_EXECUTION_HOUR = 22
BASE_COST = 0.002
STRESS_COST = 0.005
MINIMUM_SOLVENCY_BUFFER = 0.50
ROOT_TOLERANCE = 1e-12


class StudyError(RuntimeError):
    pass


class SourceContractError(StudyError):
    def __init__(self, message: str, report: dict[str, Any]):
        super().__init__(message)
        self.report = report


class LedgerPrerequisiteError(StudyError):
    def __init__(self, message: str, detail: dict[str, Any]):
        super().__init__(message)
        self.detail = detail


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


def _date_range(first: date, last: date) -> Iterator[date]:
    cursor = first
    while cursor <= last:
        yield cursor
        cursor += timedelta(days=1)


def _hour_range(first: datetime, last: datetime) -> Iterator[datetime]:
    if first.tzinfo != UTC or last.tzinfo != UTC or first > last:
        raise StudyError("invalid exact-UTC hourly range")
    cursor = first
    while cursor <= last:
        yield cursor
        cursor += timedelta(hours=1)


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


SPOT_MONTHS = months_between(SPOT_FIRST_MONTH, LAST_MONTH)
PERP_MONTHS = months_between(PERP_FIRST_MONTH, LAST_MONTH)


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


HOLIDAYS = set().union(*(reserve_bank_holidays(year) for year in range(2023, 2027)))


def is_rebalance_day(day: date) -> bool:
    return day.weekday() < 5 and day not in HOLIDAYS


def action_days() -> tuple[date, ...]:
    return tuple(
        day
        for day in _date_range(EVALUATION_START, LAST_ACTION_DATE)
        if is_rebalance_day(day)
    )


def reference_days() -> tuple[date, ...]:
    required: set[date] = set()
    for action_day in action_days():
        required.update(action_day - timedelta(days=offset) for offset in range(180))
    ordered = tuple(sorted(required))
    if not ordered or ordered[0] != SOURCE_START or ordered[-1] != LAST_ACTION_DATE:
        raise StudyError("reference-day union differs from the frozen source contract")
    if ordered != tuple(_date_range(SOURCE_START, LAST_ACTION_DATE)):
        raise StudyError("reference-day union is not a continuous calendar range")
    return ordered


def local_hour_open(day: date, hour: int) -> datetime:
    return datetime.combine(day, day_time(hour=hour), tzinfo=NY).astimezone(UTC)


@dataclass(frozen=True)
class Scenario:
    name: str
    execution_local_hour: int
    cost_rate: float
    stress_funding: bool


SCENARIOS = {
    "base": Scenario("base", BASE_EXECUTION_HOUR, BASE_COST, False),
    "stress": Scenario("stress", STRESS_EXECUTION_HOUR, STRESS_COST, True),
}


@dataclass(frozen=True)
class ExpectedKey:
    roles: tuple[str, ...]
    source_object: str


def _add_expected(
    mutable: dict[datetime, set[str]], timestamp: datetime, role: str
) -> None:
    if timestamp.tzinfo != UTC or timestamp.minute or timestamp.second:
        raise StudyError("expected source key is not an exact UTC hour")
    mutable.setdefault(timestamp, set()).add(role)


def expected_source_object(kind: str, timestamp: datetime) -> str:
    if kind not in {"spot", "contract", "mark", "funding"}:
        raise StudyError(f"unknown frozen source kind: {kind}")
    terminal_daily = timestamp.date().isoformat() == TERMINAL_UTC_ARCHIVE_DATE
    if kind == "funding":
        filename = (
            f"BTCUSDT-fundingRate-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
            if terminal_daily
            else f"BTCUSDT-fundingRate-{timestamp:%Y-%m}.zip"
        )
    else:
        filename = (
            f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
            if terminal_daily
            else f"BTCUSDT-1h-{timestamp:%Y-%m}.zip"
        )
    if terminal_daily:
        return f"raw/{kind}/daily/{filename}"
    allowed_months = SPOT_MONTHS if kind == "spot" else PERP_MONTHS
    month = timestamp.strftime("%Y-%m")
    if month not in allowed_months:
        raise StudyError(
            f"consumed {kind} key falls outside frozen source objects: {timestamp}"
        )
    return f"raw/{kind}/monthly/{filename}"


def _freeze_expected(
    kind: str, mutable: dict[datetime, set[str]]
) -> dict[datetime, ExpectedKey]:
    return {
        timestamp: ExpectedKey(
            roles=tuple(sorted(roles)),
            source_object=expected_source_object(kind, timestamp),
        )
        for timestamp, roles in sorted(mutable.items())
    }


def expected_spot_keys() -> dict[datetime, ExpectedKey]:
    mutable: dict[datetime, set[str]] = {}
    for day in reference_days():
        _add_expected(mutable, local_hour_open(day, 15), "REFERENCE_CLOSE")
    for scenario in SCENARIOS.values():
        first = local_hour_open(EVALUATION_START, scenario.execution_local_hour)
        last = local_hour_open(TERMINAL_DATE, scenario.execution_local_hour)
        for timestamp in _hour_range(first, last):
            _add_expected(
                mutable,
                timestamp,
                f"{scenario.name.upper()}_BH_SPOT_OPEN",
            )
    return _freeze_expected("spot", mutable)


def expected_contract_keys() -> dict[datetime, ExpectedKey]:
    mutable: dict[datetime, set[str]] = {}
    for scenario in SCENARIOS.values():
        for day in action_days():
            _add_expected(
                mutable,
                local_hour_open(day, scenario.execution_local_hour),
                f"{scenario.name.upper()}_ACTION_CONTRACT_OPEN",
            )
    return _freeze_expected("contract", mutable)


def expected_mark_keys() -> dict[datetime, ExpectedKey]:
    mutable: dict[datetime, set[str]] = {}
    for scenario in SCENARIOS.values():
        first = local_hour_open(EVALUATION_START, scenario.execution_local_hour)
        last = local_hour_open(TERMINAL_DATE, scenario.execution_local_hour)
        for timestamp in _hour_range(first, last):
            _add_expected(
                mutable,
                timestamp,
                f"{scenario.name.upper()}_HOURLY_MARK_OHLC",
            )
    return _freeze_expected("mark", mutable)


def expected_funding_keys() -> dict[datetime, ExpectedKey]:
    mutable: dict[datetime, set[str]] = {}
    for scenario in SCENARIOS.values():
        first = local_hour_open(EVALUATION_START, scenario.execution_local_hour)
        last = local_hour_open(TERMINAL_DATE, scenario.execution_local_hour)
        for timestamp in _hour_range(first, last):
            _add_expected(
                mutable,
                timestamp,
                f"{scenario.name.upper()}_FUNDING_EVENT_CANDIDATE",
            )
    return _freeze_expected("funding", mutable)


def expected_key_contract_digest() -> str:
    def rows(expected: dict[datetime, ExpectedKey]) -> list[dict[str, Any]]:
        return [
            {
                "utc_open": timestamp.isoformat(),
                "roles": list(key.roles),
                "source_object": key.source_object,
            }
            for timestamp, key in expected.items()
        ]

    contract = {
        "spot": rows(expected_spot_keys()),
        "contract": rows(expected_contract_keys()),
        "mark": rows(expected_mark_keys()),
        "funding": {
            "event_candidate_keys": rows(expected_funding_keys()),
            "schema": [
                "calc_time",
                "funding_interval_hours",
                "last_funding_rate",
            ],
            "base_interval": [
                local_hour_open(EVALUATION_START, BASE_EXECUTION_HOUR).isoformat(),
                local_hour_open(TERMINAL_DATE, BASE_EXECUTION_HOUR).isoformat(),
            ],
            "stress_interval": [
                local_hour_open(EVALUATION_START, STRESS_EXECUTION_HOUR).isoformat(),
                local_hour_open(TERMINAL_DATE, STRESS_EXECUTION_HOUR).isoformat(),
            ],
            "event_time_inclusive": True,
        },
    }
    return sha256_bytes(canonical_bytes(contract))


@dataclass(frozen=True)
class SourceBundle:
    kind: str
    period: str
    identifier: str
    path: str
    url: str

    @property
    def checksum_path(self) -> str:
        return f"{self.path}.CHECKSUM"

    @property
    def checksum_url(self) -> str:
        return f"{self.url}.CHECKSUM"


def _bundle(
    kind: str,
    period: str,
    identifier: str,
    filename: str,
    root: str,
) -> SourceBundle:
    return SourceBundle(
        kind=kind,
        period=period,
        identifier=identifier,
        path=f"raw/{kind}/{period}/{filename}",
        url=f"{root}/{filename}",
    )


def source_bundles() -> tuple[SourceBundle, ...]:
    bundles: list[SourceBundle] = []
    for month in SPOT_MONTHS:
        filename = f"BTCUSDT-1h-{month}.zip"
        bundles.append(_bundle("spot", "monthly", month, filename, SPOT_MONTHLY_ROOT))
    for month in PERP_MONTHS:
        kline_name = f"BTCUSDT-1h-{month}.zip"
        funding_name = f"BTCUSDT-fundingRate-{month}.zip"
        bundles.extend(
            (
                _bundle(
                    "contract",
                    "monthly",
                    month,
                    kline_name,
                    CONTRACT_MONTHLY_ROOT,
                ),
                _bundle("mark", "monthly", month, kline_name, MARK_MONTHLY_ROOT),
                _bundle(
                    "funding",
                    "monthly",
                    month,
                    funding_name,
                    FUNDING_MONTHLY_ROOT,
                ),
            )
        )
    day = TERMINAL_UTC_ARCHIVE_DATE
    kline_day = f"BTCUSDT-1h-{day}.zip"
    funding_day = f"BTCUSDT-fundingRate-{day}.zip"
    bundles.extend(
        (
            _bundle("spot", "daily", day, kline_day, SPOT_DAILY_ROOT),
            _bundle("contract", "daily", day, kline_day, CONTRACT_DAILY_ROOT),
            _bundle("mark", "daily", day, kline_day, MARK_DAILY_ROOT),
            _bundle("funding", "daily", day, funding_day, FUNDING_DAILY_ROOT),
        )
    )
    return tuple(sorted(bundles, key=lambda item: item.path))


def expected_source_objects() -> tuple[dict[str, str], ...]:
    objects: list[dict[str, str]] = []
    for bundle in source_bundles():
        objects.extend(
            (
                {"path": bundle.checksum_path, "url": bundle.checksum_url},
                {"path": bundle.path, "url": bundle.url},
            )
        )
    return tuple(sorted(objects, key=lambda item: item["path"]))


def _checksum(payload: bytes, archive_name: str) -> str:
    text = payload.decode("utf-8", errors="strict").strip()
    match = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    if match is None or archive_name not in text:
        raise StudyError(f"malformed official checksum: {archive_name}")
    return match.group(1).lower()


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


def _local_path(relative: str) -> Path:
    return DATA_ROOT.joinpath(*relative.split("/"))


def _fetch_bundle(bundle: SourceBundle) -> list[dict[str, Any]]:
    archive = _local_path(bundle.path)
    checksum = _local_path(bundle.checksum_path)
    checksum_meta = _download(bundle.checksum_url, checksum)
    expected = _checksum(checksum.read_bytes(), archive.name)
    archive_meta = _download(bundle.url, archive)
    if archive_meta["sha256"] != expected:
        raise StudyError(f"official checksum mismatch: {bundle.path}")
    archive_meta.update(
        {
            "kind": bundle.kind,
            "period": bundle.period,
            "identifier": bundle.identifier,
            "official_sha256": expected,
            "official_checksum_path": checksum_meta["path"],
        }
    )
    checksum_meta.update(
        {
            "kind": bundle.kind,
            "period": bundle.period,
            "identifier": bundle.identifier,
        }
    )
    return [checksum_meta, archive_meta]


def _seal() -> dict[str, Any]:
    hashes = {name: sha256_file(STUDY_DIR / name) for name in SEMANTIC_FILES}
    return {
        "schema_version": 1,
        "sealed_at_utc": utc_now(),
        "semantic_files": hashes,
        "semantic_digest": sha256_bytes(canonical_bytes(hashes)),
        "status": "SEALED_BEFORE_SOURCE_PREFLIGHT_OR_OUTCOME",
    }


def command_seal() -> None:
    for name in SEMANTIC_FILES:
        if not (STUDY_DIR / name).is_file():
            raise StudyError(f"missing semantic file: {name}")
    for name in POST_SEAL_FILES:
        if (STUDY_DIR / name).exists():
            raise StudyError(
                f"refuse seal after source/outcome-side file exists: {name}"
            )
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
    if payload.get("status") != "SEALED_BEFORE_SOURCE_PREFLIGHT_OR_OUTCOME":
        raise StudyError("unexpected seal status")
    return payload


def command_fetch() -> None:
    seal = verify_seal()
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    objects: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            pool.submit(_fetch_bundle, bundle): bundle for bundle in source_bundles()
        }
        for future in as_completed(futures):
            bundle = futures[future]
            try:
                objects.extend(future.result())
            except Exception as exc:
                raise StudyError(f"failed source bundle {bundle.path}: {exc}") from exc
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
    verified = _verified_source_identity()
    print(
        json.dumps(
            {
                "status": "FETCHED",
                "objects": len(objects),
                "identity_digest": verified,
                "data_root": str(DATA_ROOT),
            },
            ensure_ascii=False,
        )
    )


def _verified_source_identity() -> str:
    if not FETCH_MANIFEST.exists():
        raise StudyError("fetch manifest missing")
    seal = verify_seal()
    manifest = read_json(FETCH_MANIFEST)
    if manifest.get("seal_semantic_digest") != seal["semantic_digest"]:
        raise StudyError("fetch manifest belongs to a different semantic seal")
    objects = manifest.get("objects")
    if not isinstance(objects, list):
        raise StudyError("fetch manifest objects must be a list")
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
    for item in expected_source_objects():
        path = _local_path(item["path"])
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
    current_rows.sort(key=lambda item: item["path"])
    if manifest_rows != current_rows:
        raise StudyError(
            "fetch manifest object set or current raw bytes differ from frozen identity"
        )
    identity = sha256_bytes(canonical_bytes(current_rows))
    if manifest.get("object_identity_digest") != identity:
        raise StudyError(
            "fetch manifest digest is not derivable from current raw bytes"
        )
    for bundle in source_bundles():
        archive = _local_path(bundle.path)
        checksum = _local_path(bundle.checksum_path)
        if sha256_file(archive) != _checksum(checksum.read_bytes(), archive.name):
            raise StudyError(f"official checksum changed: {bundle.path}")
    required_daily = {
        f"raw/{kind}/daily/"
        + (
            f"BTCUSDT-fundingRate-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
            if kind == "funding"
            else f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
        )
        for kind in ("spot", "contract", "mark", "funding")
    }
    if not required_daily.issubset({row["path"] for row in current_rows}):
        raise StudyError("one or more required 2026-07-01 daily archives are absent")
    return identity


def _archive_rows(archive: Path) -> Iterable[tuple[int, list[str]]]:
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
            yield from enumerate(csv.reader(text), start=1)


@dataclass(frozen=True)
class EpochValue:
    raw: int
    units_per_second: int
    instant: datetime


def parse_epoch(raw: str) -> EpochValue:
    try:
        value = int(raw)
    except ValueError as exc:
        raise StudyError(f"non-integer timestamp: {raw!r}") from exc
    if value >= 100_000_000_000_000:
        units = 1_000_000
    elif value >= 100_000_000_000:
        units = 1_000
    else:
        raise StudyError(f"ambiguous timestamp magnitude: {raw!r}")
    seconds, remainder = divmod(value, units)
    microseconds = remainder if units == 1_000_000 else remainder * 1_000
    instant = datetime.fromtimestamp(seconds, tz=UTC) + timedelta(
        microseconds=microseconds
    )
    return EpochValue(value, units, instant)


def is_exact_hour(value: datetime) -> bool:
    return value.minute == 0 and value.second == 0 and value.microsecond == 0


@dataclass(frozen=True)
class Bar:
    open: float
    high: float
    low: float
    close: float


def _valid_bar(row: list[str]) -> tuple[Bar | None, str | None]:
    if len(row) < 7:
        return None, "short_row"
    try:
        values = tuple(float(row[index]) for index in (1, 2, 3, 4))
    except ValueError:
        return None, "non_numeric_ohlc"
    opened, high, low, close = values
    if not all(math.isfinite(value) and value > 0.0 for value in values):
        return None, "non_positive_or_non_finite_ohlc"
    if high < max(opened, close) or low > min(opened, close) or high < low:
        return None, "invalid_ohlc_order"
    return Bar(opened, high, low, close), None


def _valid_close_time(row: list[str], opened: EpochValue) -> bool:
    if len(row) < 7:
        return False
    try:
        closed = int(row[6])
    except ValueError:
        return False
    return closed == opened.raw + 3600 * opened.units_per_second - 1


@dataclass
class RawDiagnostics:
    total_rows: int = 0
    consumed_rows: int = 0
    non_consumed_rows: int = 0
    timestamp_parse_errors: int = 0
    non_exact_timestamps: int = 0
    duplicate_non_consumed_timestamps: int = 0
    invalid_ohlc_rows: int = 0
    invalid_close_time_rows: int = 0
    samples: list[dict[str, Any]] | None = None

    def __post_init__(self) -> None:
        if self.samples is None:
            self.samples = []

    def add_sample(self, kind: str, source: str, detail: str) -> None:
        assert self.samples is not None
        if len(self.samples) < 20:
            self.samples.append({"kind": kind, "source": source, "detail": detail})

    def payload(self) -> dict[str, Any]:
        return {
            "total_rows": self.total_rows,
            "consumed_rows": self.consumed_rows,
            "non_consumed_rows": self.non_consumed_rows,
            "timestamp_parse_errors": self.timestamp_parse_errors,
            "non_exact_timestamps": self.non_exact_timestamps,
            "duplicate_non_consumed_timestamps": (
                self.duplicate_non_consumed_timestamps
            ),
            "invalid_ohlc_rows": self.invalid_ohlc_rows,
            "invalid_close_time_rows": self.invalid_close_time_rows,
            "samples": list(self.samples or []),
        }


class KlineScanner:
    def __init__(self, kind: str, expected: dict[datetime, ExpectedKey]):
        self.kind = kind
        self.expected = expected
        self.hits = {timestamp: 0 for timestamp in expected}
        self.values: dict[datetime, Bar] = {}
        self.seen_non_consumed: set[datetime] = set()
        self.strict_issues: list[dict[str, Any]] = []
        self.strict_issue_total = 0
        self.diagnostics = RawDiagnostics()

    def _strict(
        self, issue_kind: str, key: datetime, source: str, roles: tuple[str, ...]
    ) -> None:
        self.strict_issue_total += 1
        if len(self.strict_issues) < 50:
            self.strict_issues.append(
                {
                    "kind": issue_kind,
                    "utc_key": key.isoformat(),
                    "source": source,
                    "roles": list(roles),
                }
            )

    def consume(self, row: list[str], source: str, source_object: str) -> None:
        if row and not row[0].strip().isdigit():
            return
        self.diagnostics.total_rows += 1
        if not row:
            self.diagnostics.non_consumed_rows += 1
            self.diagnostics.invalid_ohlc_rows += 1
            self.diagnostics.add_sample("empty_row", source, "row has no fields")
            return
        try:
            opened = parse_epoch(row[0].strip())
        except StudyError as exc:
            self.diagnostics.non_consumed_rows += 1
            self.diagnostics.timestamp_parse_errors += 1
            self.diagnostics.add_sample("timestamp_parse_error", source, str(exc))
            return
        exact = is_exact_hour(opened.instant)
        bucket = opened.instant.replace(minute=0, second=0, microsecond=0)
        expected_exact = self.expected.get(opened.instant)
        expected_bucket = self.expected.get(bucket)
        if not exact:
            self.diagnostics.non_exact_timestamps += 1
            if expected_bucket is not None:
                self._strict(
                    "non_exact_consumed_key",
                    bucket,
                    source,
                    expected_bucket.roles,
                )
            else:
                self.diagnostics.add_sample(
                    "non_exact_unconsumed_timestamp",
                    source,
                    opened.instant.isoformat(),
                )
        if expected_exact is None:
            self.diagnostics.non_consumed_rows += 1
            if opened.instant in self.seen_non_consumed:
                self.diagnostics.duplicate_non_consumed_timestamps += 1
                self.diagnostics.add_sample(
                    "duplicate_unconsumed_timestamp",
                    source,
                    opened.instant.isoformat(),
                )
            self.seen_non_consumed.add(opened.instant)
            bar, error = _valid_bar(row)
            if bar is None:
                self.diagnostics.invalid_ohlc_rows += 1
                self.diagnostics.add_sample(
                    error or "invalid_ohlc", source, opened.instant.isoformat()
                )
            if not _valid_close_time(row, opened):
                self.diagnostics.invalid_close_time_rows += 1
                self.diagnostics.add_sample(
                    "invalid_unconsumed_close_time",
                    source,
                    opened.instant.isoformat(),
                )
            return
        self.diagnostics.consumed_rows += 1
        self.hits[opened.instant] += 1
        if source_object != expected_exact.source_object:
            self._strict(
                "consumed_key_wrong_source_object",
                opened.instant,
                source,
                expected_exact.roles,
            )
        if self.hits[opened.instant] > 1:
            self._strict(
                "duplicate_consumed_key",
                opened.instant,
                source,
                expected_exact.roles,
            )
        bar, error = _valid_bar(row)
        if bar is None:
            self.diagnostics.invalid_ohlc_rows += 1
            self._strict(
                error or "invalid_consumed_ohlc",
                opened.instant,
                source,
                expected_exact.roles,
            )
        elif self.hits[opened.instant] == 1:
            self.values[opened.instant] = bar
        if not _valid_close_time(row, opened):
            self.diagnostics.invalid_close_time_rows += 1
            self._strict(
                "invalid_consumed_close_time",
                opened.instant,
                source,
                expected_exact.roles,
            )

    def report(self) -> dict[str, Any]:
        missing = [
            {
                "kind": "missing_consumed_key",
                "utc_key": timestamp.isoformat(),
                "source": f"all_frozen_{self.kind}_archives",
                "roles": list(self.expected[timestamp].roles),
            }
            for timestamp, hits in self.hits.items()
            if hits == 0
        ]
        role_counts: dict[str, int] = {}
        for key in self.expected.values():
            for role in key.roles:
                role_counts[role] = role_counts.get(role, 0) + 1
        return {
            "kind": self.kind,
            "expected_unique_keys": len(self.expected),
            "expected_role_counts": dict(sorted(role_counts.items())),
            "matched_unique_keys": sum(hits == 1 for hits in self.hits.values()),
            "strict_issue_count": self.strict_issue_total + len(missing),
            "strict_issue_samples": (self.strict_issues + missing)[:50],
            "raw_diagnostics": self.diagnostics.payload(),
        }

    def require_pass(self) -> dict[str, Any]:
        report = self.report()
        if report["strict_issue_count"]:
            raise SourceContractError(
                f"one or more consumed {self.kind} keys violate the frozen contract",
                report,
            )
        return report


@dataclass(frozen=True)
class FundingEvent:
    timestamp: datetime
    interval_hours: float
    rate: float
    source_object: str


class FundingScanner:
    HEADER = ("calc_time", "funding_interval_hours", "last_funding_rate")

    def __init__(self, expected: dict[datetime, ExpectedKey]) -> None:
        self.expected = expected
        self.events: dict[datetime, FundingEvent] = {}
        self.strict_issues: list[dict[str, Any]] = []
        self.strict_issue_total = 0
        self.diagnostic_issues: list[dict[str, Any]] = []
        self.diagnostic_issue_total = 0
        self.total_rows = 0
        self.archives = 0
        self._coverage_validated = False

    def _strict(self, kind: str, source: str, detail: str) -> None:
        self.strict_issue_total += 1
        if len(self.strict_issues) < 50:
            self.strict_issues.append(
                {"kind": kind, "source": source, "detail": detail}
            )

    def _diagnostic(self, kind: str, source: str, detail: str) -> None:
        self.diagnostic_issue_total += 1
        if len(self.diagnostic_issues) < 50:
            self.diagnostic_issues.append(
                {"kind": kind, "source": source, "detail": detail}
            )

    def _is_consumed_time(self, timestamp: datetime) -> bool:
        return timestamp in self.expected

    def consume_archive(self, archive: Path, source_object: str) -> None:
        rows = iter(_archive_rows(archive))
        self.archives += 1
        try:
            header_number, header = next(rows)
        except StopIteration:
            self._strict("empty_funding_archive", source_object, "no CSV rows")
            return
        normalized = tuple(value.strip().lower() for value in header)
        if normalized != self.HEADER:
            self._strict(
                "unexpected_funding_header",
                f"{source_object}:{header_number}",
                repr(header),
            )
            return
        for row_number, row in rows:
            self.consume(
                row,
                f"{source_object}:{row_number}",
                source_object,
            )

    def consume(self, row: list[str], source: str, source_object: str) -> None:
        self.total_rows += 1
        if len(row) != 3:
            self._strict("invalid_funding_field_count", source, repr(row))
            return
        try:
            timestamp = parse_epoch(row[0].strip()).instant
            interval = float(row[1])
            rate = float(row[2])
        except (StudyError, ValueError) as exc:
            self._strict("invalid_funding_row", source, str(exc))
            return
        if not is_exact_hour(timestamp):
            issue = (
                self._strict
                if self._is_consumed_time(
                    timestamp.replace(minute=0, second=0, microsecond=0)
                )
                else self._diagnostic
            )
            issue("non_exact_funding_time", source, timestamp.isoformat())
            return
        consumed = self._is_consumed_time(timestamp)
        issue = self._strict if consumed else self._diagnostic
        expected = self.expected.get(timestamp)
        if expected is not None and source_object != expected.source_object:
            self._strict(
                "consumed_funding_key_wrong_source_object",
                source,
                (
                    f"actual={source_object!r}; "
                    f"expected={expected.source_object!r}; "
                    f"roles={expected.roles!r}"
                ),
            )
        if not (
            math.isfinite(interval)
            and interval > 0.0
            and interval <= 24.0
            and math.isclose(interval, round(interval), rel_tol=0.0, abs_tol=1e-12)
        ):
            issue("invalid_funding_interval", source, repr(interval))
            return
        if not math.isfinite(rate):
            issue("invalid_funding_rate", source, repr(rate))
            return
        if timestamp in self.events:
            issue("duplicate_funding_time", source, timestamp.isoformat())
            return
        self.events[timestamp] = FundingEvent(
            timestamp,
            interval,
            rate,
            source_object,
        )

    def _scenario_events(self, scenario: Scenario) -> list[FundingEvent]:
        start = local_hour_open(EVALUATION_START, scenario.execution_local_hour)
        end = local_hour_open(TERMINAL_DATE, scenario.execution_local_hour)
        return [
            event
            for timestamp, event in sorted(self.events.items())
            if start <= timestamp <= end
        ]

    def _validate_coverage(self, scenario: Scenario) -> None:
        start = local_hour_open(EVALUATION_START, scenario.execution_local_hour)
        end = local_hour_open(TERMINAL_DATE, scenario.execution_local_hour)
        events = self._scenario_events(scenario)
        if not events:
            self._strict(
                "missing_consumed_funding_events",
                scenario.name,
                f"{start.isoformat()}..{end.isoformat()}",
            )
            return
        first = events[0]
        last = events[-1]
        if (first.timestamp - start).total_seconds() > first.interval_hours * 3600:
            self._strict(
                "funding_start_coverage_gap",
                scenario.name,
                first.timestamp.isoformat(),
            )
        if (end - last.timestamp).total_seconds() >= last.interval_hours * 3600:
            self._strict(
                "funding_terminal_coverage_gap",
                scenario.name,
                last.timestamp.isoformat(),
            )
        for previous, current in zip(events, events[1:]):
            gap = (current.timestamp - previous.timestamp).total_seconds() / 3600
            if not (
                math.isclose(gap, previous.interval_hours, rel_tol=0.0, abs_tol=1e-12)
                or math.isclose(gap, current.interval_hours, rel_tol=0.0, abs_tol=1e-12)
            ):
                self._strict(
                    "funding_interval_gap",
                    scenario.name,
                    f"{previous.timestamp.isoformat()}->{current.timestamp.isoformat()}",
                )

    def report(self) -> dict[str, Any]:
        if not self._coverage_validated:
            for scenario in SCENARIOS.values():
                self._validate_coverage(scenario)
            self._coverage_validated = True
        counts = {
            scenario.name: len(self._scenario_events(scenario))
            for scenario in SCENARIOS.values()
        }
        return {
            "kind": "funding",
            "archives": self.archives,
            "total_rows": self.total_rows,
            "unique_event_times": len(self.events),
            "consumed_event_counts": counts,
            "strict_issue_count": self.strict_issue_total,
            "strict_issue_samples": list(self.strict_issues),
            "unconsumed_diagnostic_issue_count": self.diagnostic_issue_total,
            "unconsumed_diagnostic_issue_samples": list(self.diagnostic_issues),
            "schema": list(self.HEADER),
        }

    def require_pass(self) -> dict[str, Any]:
        report = self.report()
        if report["strict_issue_count"]:
            raise SourceContractError(
                "funding rows violate the frozen schema, timing or coverage contract",
                report,
            )
        return report


@dataclass(frozen=True)
class MarketData:
    references: dict[date, float]
    spot_bars: dict[datetime, Bar]
    contract_bars: dict[datetime, Bar]
    mark_bars: dict[datetime, Bar]
    funding_events: dict[datetime, FundingEvent]
    source_identity_digest: str
    key_contract_digest: str
    source_reports: dict[str, Any]


def _kind_bundles(kind: str) -> list[SourceBundle]:
    return [bundle for bundle in source_bundles() if bundle.kind == kind]


def _scan_kline_kind(
    kind: str, expected: dict[datetime, ExpectedKey]
) -> tuple[dict[datetime, Bar], dict[str, Any]]:
    scanner = KlineScanner(kind, expected)
    for bundle in _kind_bundles(kind):
        archive = _local_path(bundle.path)
        for row_number, row in _archive_rows(archive):
            scanner.consume(
                row,
                f"{bundle.path}:{row_number}",
                bundle.path,
            )
    return scanner.values, scanner.require_pass()


def _scan_source() -> MarketData:
    source_identity = _verified_source_identity()
    spot_values, spot_report = _scan_kline_kind("spot", expected_spot_keys())
    contract_values, contract_report = _scan_kline_kind(
        "contract", expected_contract_keys()
    )
    mark_values, mark_report = _scan_kline_kind("mark", expected_mark_keys())
    funding_scanner = FundingScanner(expected_funding_keys())
    for bundle in _kind_bundles("funding"):
        funding_scanner.consume_archive(
            _local_path(bundle.path),
            bundle.path,
        )
    funding_report = funding_scanner.require_pass()

    references: dict[date, float] = {}
    for day in reference_days():
        timestamp = local_hour_open(day, 15)
        references[day] = round(spot_values[timestamp].close, 2)
    return MarketData(
        references=references,
        spot_bars=spot_values,
        contract_bars=contract_values,
        mark_bars=mark_values,
        funding_events=dict(funding_scanner.events),
        source_identity_digest=source_identity,
        key_contract_digest=expected_key_contract_digest(),
        source_reports={
            "spot": spot_report,
            "contract": contract_report,
            "mark": mark_report,
            "funding": funding_report,
        },
    )


def command_preflight() -> None:
    seal = verify_seal()
    try:
        market = _scan_source()
        payload = {
            "schema_version": 1,
            "status": "PASS",
            "seal_semantic_digest": seal["semantic_digest"],
            "source_identity_digest": market.source_identity_digest,
            "expected_key_contract_digest": market.key_contract_digest,
            "coverage": {
                "source_start": SOURCE_START.isoformat(),
                "source_end": TERMINAL_DATE.isoformat(),
                "reference_first": min(market.references).isoformat(),
                "reference_last": max(market.references).isoformat(),
                "reference_count": len(market.references),
                "evaluation_first_action": EVALUATION_START.isoformat(),
                "split": SPLIT_DATE.isoformat(),
                "terminal_mark": TERMINAL_DATE.isoformat(),
                "terminal_action": None,
                "spot_monthly_archives": [SPOT_MONTHS[0], SPOT_MONTHS[-1]],
                "perp_monthly_archives": [PERP_MONTHS[0], PERP_MONTHS[-1]],
                "required_terminal_daily_archive": TERMINAL_UTC_ARCHIVE_DATE,
            },
            "source_contracts": market.source_reports,
            "computed_outcomes": False,
            "computed_bti_path": False,
        }
    except SourceContractError as exc:
        payload = {
            "schema_version": 1,
            "status": "FAIL",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "source_contract": exc.report,
            "computed_outcomes": False,
            "computed_bti_path": False,
        }
        write_json(STUDY_DIR / "preflight.json", payload)
        raise
    except Exception as exc:
        payload = {
            "schema_version": 1,
            "status": "FAIL",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "computed_outcomes": False,
            "computed_bti_path": False,
        }
        write_json(STUDY_DIR / "preflight.json", payload)
        raise

    manifest = read_json(FETCH_MANIFEST)
    source_manifest = {
        "schema_version": 1,
        "source_identity_digest": market.source_identity_digest,
        "expected_key_contract_digest": market.key_contract_digest,
        "fetch_manifest_sha256": sha256_file(FETCH_MANIFEST),
        "required_terminal_daily_archives": [
            bundle.path for bundle in source_bundles() if bundle.period == "daily"
        ],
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
    seal = verify_seal()
    if payload.get("seal_semantic_digest") != seal["semantic_digest"]:
        raise StudyError("preflight belongs to a different semantic seal")
    if payload.get("expected_key_contract_digest") != expected_key_contract_digest():
        raise StudyError("preflight belongs to a different consumed-key contract")
    return payload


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
    day: date, references: dict[date, float]
) -> tuple[int, float, tuple[int, ...]]:
    recent = [references[day - timedelta(days=offset)] for offset in range(180)]
    averages = tuple(_moving_average(recent, half_life) for half_life in HALF_LIVES)
    components = tuple(
        1 if averages[short] >= averages[long] else -1 for short, long in PAIR_INDEXES
    )
    indicator = sum(components) / 4.0
    if indicator not in INDICATOR_LEVELS:
        raise StudyError(f"impossible BTI value: {indicator}")
    return INDICATOR_LEVELS.index(indicator), indicator, components


def capped_applied_index(raw_index: int, previous: int | None) -> int:
    if raw_index not in range(len(INDICATOR_LEVELS)):
        raise StudyError("raw indicator index is outside the five frozen levels")
    if previous is None:
        return raw_index
    if previous not in range(len(INDICATOR_LEVELS)):
        raise StudyError("previous applied index is outside the five frozen levels")
    return min(max(raw_index, previous - 2), previous + 2)


@dataclass(frozen=True)
class AppliedRecord:
    day: date
    raw_index: int
    raw_indicator: float
    applied_index: int
    applied_indicator: float
    target_leverage: float
    changed: bool
    components: tuple[int, ...]


def _applied_records(market: MarketData) -> dict[date, AppliedRecord]:
    records: dict[date, AppliedRecord] = {}
    previous: int | None = None
    for day in action_days():
        raw_index, indicator, components = raw_indicator(day, market.references)
        applied = capped_applied_index(raw_index, previous)
        changed = previous is None or applied != previous
        target = 1.0 + 0.5 * INDICATOR_LEVELS[applied]
        if target not in (0.5, 0.75, 1.0, 1.25, 1.5):
            raise StudyError("target leverage escaped the frozen five levels")
        records[day] = AppliedRecord(
            day=day,
            raw_index=raw_index,
            raw_indicator=indicator,
            applied_index=applied,
            applied_indicator=INDICATOR_LEVELS[applied],
            target_leverage=target,
            changed=changed,
            components=components,
        )
        previous = applied
    if records[EVALUATION_START].applied_index != records[EVALUATION_START].raw_index:
        raise StudyError(
            "first action did not initialize applied from same-day raw BTI"
        )
    if SPLIT_DATE not in records:
        raise StudyError("frozen split date lacks an applied target")
    if TERMINAL_DATE in records:
        raise StudyError("terminal day must not have an action record")
    return records


@dataclass(frozen=True)
class Rebalance:
    quantity: float
    equity_after: float
    cost: float
    turnover_notional: float
    target_residual: float
    side: str


def _solve_target_quantity(
    equity: float,
    old_quantity: float,
    mark_open: float,
    contract_open: float,
    target_leverage: float,
    cost_rate: float,
) -> Rebalance:
    values = (
        equity,
        old_quantity,
        mark_open,
        contract_open,
        target_leverage,
        cost_rate,
    )
    if not all(math.isfinite(value) for value in values):
        raise LedgerPrerequisiteError(
            "non-finite target-root input", {"values": list(values)}
        )
    if (
        equity <= 0.0
        or old_quantity < 0.0
        or mark_open <= 0.0
        or contract_open <= 0.0
        or not 0.5 <= target_leverage <= 1.5
        or not 0.0 <= cost_rate < 1.0
    ):
        raise LedgerPrerequisiteError(
            "invalid target-root input", {"values": list(values)}
        )
    basis = mark_open - contract_open
    fee_per_quantity = cost_rate * contract_open
    candidates: list[Rebalance] = []
    for side, slope in (
        ("BUY_OR_EQUAL", basis - fee_per_quantity),
        ("SELL_OR_EQUAL", basis + fee_per_quantity),
    ):
        denominator = mark_open - target_leverage * slope
        numerator = target_leverage * (equity - old_quantity * slope)
        if denominator <= 0.0:
            continue
        quantity = numerator / denominator
        side_ok = (
            quantity >= old_quantity - ROOT_TOLERANCE
            if side == "BUY_OR_EQUAL"
            else quantity <= old_quantity + ROOT_TOLERANCE
        )
        if quantity < -ROOT_TOLERANCE or not side_ok or not math.isfinite(quantity):
            continue
        quantity = max(quantity, 0.0)
        delta = quantity - old_quantity
        turnover_notional = abs(delta) * contract_open
        cost = cost_rate * turnover_notional
        equity_after = equity + delta * basis - cost
        residual = quantity * mark_open - target_leverage * equity_after
        scale = max(
            1.0,
            abs(quantity * mark_open),
            abs(target_leverage * equity_after),
        )
        if (
            equity_after <= 0.0
            or not math.isfinite(equity_after)
            or abs(residual) > ROOT_TOLERANCE * scale
        ):
            continue
        candidates.append(
            Rebalance(
                quantity=quantity,
                equity_after=equity_after,
                cost=cost,
                turnover_notional=turnover_notional,
                target_residual=residual,
                side=side,
            )
        )
    unique: list[Rebalance] = []
    for candidate in candidates:
        if not any(
            math.isclose(
                candidate.quantity,
                existing.quantity,
                rel_tol=ROOT_TOLERANCE,
                abs_tol=ROOT_TOLERANCE,
            )
            for existing in unique
        ):
            unique.append(candidate)
    if len(unique) != 1:
        raise LedgerPrerequisiteError(
            "target quantity root is not unique and admissible",
            {
                "candidate_count": len(unique),
                "equity": equity,
                "old_quantity": old_quantity,
                "mark_open": mark_open,
                "contract_open": contract_open,
                "target_leverage": target_leverage,
                "cost_rate": cost_rate,
            },
        )
    return unique[0]


def _effective_funding_rate(rate: float, scenario: Scenario) -> float:
    if not math.isfinite(rate):
        raise LedgerPrerequisiteError("non-finite funding rate", {"rate": rate})
    return rate + 0.25 * abs(rate) if scenario.stress_funding else rate


def _apply_funding(
    equity: float,
    quantity: float,
    mark_open: float,
    archived_rate: float,
    scenario: Scenario,
) -> tuple[float, float, float]:
    effective = _effective_funding_rate(archived_rate, scenario)
    cashflow = -quantity * mark_open * effective
    after = equity + cashflow
    if not all(math.isfinite(value) for value in (cashflow, after)) or after <= 0.0:
        raise LedgerPrerequisiteError(
            "funding made the hourly ledger non-positive or non-finite",
            {
                "equity_before": equity,
                "quantity": quantity,
                "mark_open": mark_open,
                "archived_rate": archived_rate,
                "effective_rate": effective,
                "cashflow": cashflow,
            },
        )
    return after, cashflow, effective


def _maximum_drawdown(values: list[float]) -> float:
    if not values or values[0] <= 0.0:
        raise StudyError("drawdown path must start with positive wealth")
    peak = values[0]
    worst = 0.0
    for value in values:
        if not math.isfinite(value) or value <= 0.0:
            raise StudyError("drawdown path contains invalid wealth")
        peak = max(peak, value)
        worst = min(worst, value / peak - 1.0)
    return worst


def _benchmark(
    market: MarketData,
    scenario: Scenario,
    start: date,
    end: date,
) -> dict[str, Any]:
    first = local_hour_open(start, scenario.execution_local_hour)
    last = local_hour_open(end, scenario.execution_local_hour)
    first_price = market.spot_bars[first].open
    quantity = 1.0 / (first_price * (1.0 + scenario.cost_rate))
    wealth = [1.0]
    for timestamp in _hour_range(first, last):
        wealth.append(quantity * market.spot_bars[timestamp].open)
    return {
        "terminal": wealth[-1],
        "maximum_drawdown": _maximum_drawdown(wealth),
        "hourly_marks": len(wealth) - 1,
        "initial_quantity": quantity,
        "initial_cost": 1.0 - wealth[1],
    }


def _failure_result(
    *,
    start: date,
    end: date,
    timestamp: datetime,
    message: str,
    detail: dict[str, Any],
    benchmark: dict[str, Any],
    wealth: list[float],
) -> dict[str, Any]:
    return {
        "status": "PREREQUISITE_FAIL",
        "start": start.isoformat(),
        "end_mark": end.isoformat(),
        "failure": {
            "utc_hour": timestamp.isoformat(),
            "message": message,
            "detail": detail,
        },
        "strategy_terminal": None,
        "bh_terminal": benchmark["terminal"],
        "relative_to_bh": None,
        "strategy_maximum_drawdown_to_failure": (
            _maximum_drawdown(wealth) if wealth else None
        ),
        "bh_maximum_drawdown": benchmark["maximum_drawdown"],
    }


def _simulate(
    records: dict[date, AppliedRecord],
    market: MarketData,
    scenario: Scenario,
    start: date,
    end: date,
) -> dict[str, Any]:
    if start >= end:
        raise StudyError("simulation interval is empty")
    first = local_hour_open(start, scenario.execution_local_hour)
    last = local_hour_open(end, scenario.execution_local_hour)
    benchmark = _benchmark(market, scenario, start, end)
    equity = 1.0
    quantity = 0.0
    previous_mark: float | None = None
    wealth = [1.0]
    leverages: list[float] = []
    rebalances = 0
    turnover_notional = 0.0
    total_cost = 0.0
    total_funding = 0.0
    funding_events = 0
    minimum_buffer = math.inf
    maximum_root_residual = 0.0

    for timestamp in _hour_range(first, last):
        bar = market.mark_bars[timestamp]
        if previous_mark is not None:
            equity += quantity * (bar.open - previous_mark)
        if not math.isfinite(equity) or equity <= 0.0:
            return _failure_result(
                start=start,
                end=end,
                timestamp=timestamp,
                message="mark advance made equity non-positive or non-finite",
                detail={"equity": equity, "quantity": quantity},
                benchmark=benchmark,
                wealth=wealth,
            )

        event = market.funding_events.get(timestamp)
        if event is not None:
            try:
                equity, cashflow, _ = _apply_funding(
                    equity, quantity, bar.open, event.rate, scenario
                )
            except LedgerPrerequisiteError as exc:
                return _failure_result(
                    start=start,
                    end=end,
                    timestamp=timestamp,
                    message=str(exc),
                    detail=exc.detail,
                    benchmark=benchmark,
                    wealth=wealth,
                )
            total_funding += cashflow
            funding_events += 1

        local_day = timestamp.astimezone(NY).date()
        should_trade = False
        if timestamp == first:
            if local_day not in records:
                raise StudyError(f"simulation start lacks applied target: {local_day}")
            should_trade = True
        elif timestamp < last and local_day in records and records[local_day].changed:
            action_time = local_hour_open(local_day, scenario.execution_local_hour)
            should_trade = timestamp == action_time
        if should_trade:
            contract = market.contract_bars[timestamp].open
            try:
                rebalance = _solve_target_quantity(
                    equity,
                    quantity,
                    bar.open,
                    contract,
                    records[local_day].target_leverage,
                    scenario.cost_rate,
                )
            except LedgerPrerequisiteError as exc:
                return _failure_result(
                    start=start,
                    end=end,
                    timestamp=timestamp,
                    message=str(exc),
                    detail=exc.detail,
                    benchmark=benchmark,
                    wealth=wealth,
                )
            equity = rebalance.equity_after
            quantity = rebalance.quantity
            total_cost += rebalance.cost
            turnover_notional += rebalance.turnover_notional
            maximum_root_residual = max(
                maximum_root_residual, abs(rebalance.target_residual)
            )
            rebalances += 1

        equity_at_low = equity + quantity * (bar.low - bar.open)
        if not math.isfinite(equity_at_low) or equity_at_low <= 0.0:
            return _failure_result(
                start=start,
                end=end,
                timestamp=timestamp,
                message="mark-low equity is non-positive or non-finite",
                detail={
                    "equity_at_open_after_events": equity,
                    "quantity": quantity,
                    "mark_open": bar.open,
                    "mark_low": bar.low,
                    "equity_at_low": equity_at_low,
                },
                benchmark=benchmark,
                wealth=wealth,
            )
        if quantity > 0.0:
            buffer = equity_at_low / (quantity * bar.low)
            minimum_buffer = min(minimum_buffer, buffer)
            if buffer < MINIMUM_SOLVENCY_BUFFER:
                return _failure_result(
                    start=start,
                    end=end,
                    timestamp=timestamp,
                    message="frozen 50% equity-to-long-notional buffer failed",
                    detail={
                        "buffer": buffer,
                        "minimum": MINIMUM_SOLVENCY_BUFFER,
                        "equity_at_low": equity_at_low,
                        "long_notional_at_low": quantity * bar.low,
                    },
                    benchmark=benchmark,
                    wealth=wealth,
                )
        leverage = quantity * bar.open / equity
        if not math.isfinite(leverage) or leverage < 0.0:
            return _failure_result(
                start=start,
                end=end,
                timestamp=timestamp,
                message="hourly leverage is invalid",
                detail={"leverage": leverage},
                benchmark=benchmark,
                wealth=wealth,
            )
        wealth.append(equity)
        leverages.append(leverage)
        previous_mark = bar.open

    terminal = wealth[-1]
    elapsed_days = (end - start).days
    return {
        "status": "PASS",
        "start": start.isoformat(),
        "end_mark": end.isoformat(),
        "hourly_marks": len(wealth) - 1,
        "strategy_terminal": terminal,
        "bh_terminal": benchmark["terminal"],
        "relative_to_bh": terminal / benchmark["terminal"] - 1.0,
        "strategy_maximum_drawdown": _maximum_drawdown(wealth),
        "bh_maximum_drawdown": benchmark["maximum_drawdown"],
        "rebalances": rebalances,
        "turnover_notional": turnover_notional,
        "annualized_turnover_notional": turnover_notional / elapsed_days * 365.25,
        "total_cost_paid": total_cost,
        "total_funding_cashflow": total_funding,
        "funding_events": funding_events,
        "average_actual_leverage": sum(leverages) / len(leverages),
        "terminal_actual_leverage": leverages[-1],
        "minimum_hourly_solvency_buffer": (
            minimum_buffer if math.isfinite(minimum_buffer) else None
        ),
        "maximum_absolute_target_root_residual": maximum_root_residual,
    }


def _analysis(market: MarketData) -> dict[str, Any]:
    records = _applied_records(market)
    indicator_diagnostics = [
        {
            "date": day.isoformat(),
            "raw_indicator": record.raw_indicator,
            "applied_indicator": record.applied_indicator,
            "target_leverage": record.target_leverage,
            "changed": record.changed,
            "components": list(record.components),
        }
        for day, record in sorted(records.items())
    ]
    scenarios: dict[str, Any] = {}
    for name, scenario in SCENARIOS.items():
        scenarios[name] = {
            "full": _simulate(
                records, market, scenario, EVALUATION_START, TERMINAL_DATE
            ),
            "early": _simulate(records, market, scenario, EVALUATION_START, SPLIT_DATE),
            "late": _simulate(records, market, scenario, SPLIT_DATE, TERMINAL_DATE),
        }
    ledger_pass = all(
        result["status"] == "PASS"
        for scenario_results in scenarios.values()
        for result in scenario_results.values()
    )
    core = {
        "schema_version": 1,
        "mechanism_family_id": MECHANISM_FAMILY_ID,
        "candidate_family_id": CANDIDATE_FAMILY_ID,
        "candidate_id": CANDIDATE_ID,
        "sibling": {
            "path": SIBLING_PATH,
            "predeclared_variant": "2_OF_2_FINAL",
            "selection_rule": (
                "each variant must pass its own gates; no winner selection or "
                "third mapping"
            ),
        },
        "source_identity_digest": market.source_identity_digest,
        "expected_key_contract_digest": market.key_contract_digest,
        "evaluation": {
            "source_start": SOURCE_START.isoformat(),
            "first_action": EVALUATION_START.isoformat(),
            "split_date": SPLIT_DATE.isoformat(),
            "terminal_mark": TERMINAL_DATE.isoformat(),
            "terminal_action": None,
            "initial_applied_rule": "same-day raw BTI",
            "eligible_action_days": len(records),
            "applied_change_days": sum(record.changed for record in records.values()),
            "exposure_formula": "1 + 0.5 * applied_indicator",
            "exposure_levels": [0.5, 0.75, 1.0, 1.25, 1.5],
        },
        "prerequisites": {
            "hourly_ledger_and_solvency_buffer": ledger_pass,
            "minimum_solvency_buffer": MINIMUM_SOLVENCY_BUFFER,
            "target_root_tolerance": ROOT_TOLERANCE,
        },
        "scenarios": scenarios,
        "indicator_diagnostics": indicator_diagnostics,
    }
    return {"canonical_digest": sha256_bytes(canonical_bytes(core)), "core": core}


def command_analyze() -> None:
    seal = verify_seal()
    preflight = _require_preflight()
    market = _scan_source()
    if market.source_identity_digest != preflight["source_identity_digest"]:
        raise StudyError("raw identity differs from preflight")
    result = _analysis(market)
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
                "prerequisites": payload["core"]["prerequisites"],
            },
            ensure_ascii=False,
        )
    )


def command_replay() -> None:
    seal = verify_seal()
    _require_preflight()
    analysis = read_json(STUDY_DIR / "analysis.json")
    market = _scan_source()
    replayed = _analysis(market)
    exact = replayed["canonical_digest"] == analysis.get(
        "canonical_digest"
    ) and replayed["core"] == analysis.get("core")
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


ECONOMIC_GATE_NAMES = (
    "base_terminal_strictly_above_bh",
    "stress_terminal_strictly_above_bh",
    "stress_terminal_strictly_above_one",
    "stress_relative_to_bh_min_inclusive",
    "base_hourly_mdd_not_worse_than_bh",
    "stress_hourly_mdd_not_worse_than_bh",
    "early_stress_relative_to_bh_strictly_positive",
    "late_stress_relative_to_bh_strictly_positive",
)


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
    for artifact_name, artifact in (
        ("preflight", preflight),
        ("analysis", analysis),
        ("replay", replay),
    ):
        if artifact.get("seal_semantic_digest") != seal["semantic_digest"]:
            raise StudyError(f"{artifact_name} belongs to a different semantic seal")
    if analysis.get("core", {}).get("source_identity_digest") != raw_identity:
        raise StudyError("analysis source identity differs from current raw bytes")
    if preflight.get("source_identity_digest") != raw_identity:
        raise StudyError("preflight source identity differs from current raw bytes")
    if (
        replay.get("status") != "PASS"
        or not replay.get("exact_core_equality")
        or replay.get("analysis_digest") != analysis_digest
        or replay.get("replay_digest") != analysis_digest
    ):
        raise StudyError("deterministic replay prerequisite failed")

    core = analysis["core"]
    ledger_pass = core["prerequisites"]["hourly_ledger_and_solvency_buffer"]
    if not ledger_pass:
        gates: dict[str, bool | None] = {name: None for name in ECONOMIC_GATE_NAMES}
        passed = False
        conclusion = "INSUFFICIENT_EVIDENCE"
        failed_prerequisites = ["hourly_ledger_and_solvency_buffer"]
    else:
        scenarios = core["scenarios"]
        base = scenarios["base"]["full"]
        stress = scenarios["stress"]["full"]
        gates = {
            "base_terminal_strictly_above_bh": (
                base["strategy_terminal"] > base["bh_terminal"]
            ),
            "stress_terminal_strictly_above_bh": (
                stress["strategy_terminal"] > stress["bh_terminal"]
            ),
            "stress_terminal_strictly_above_one": stress["strategy_terminal"] > 1.0,
            "stress_relative_to_bh_min_inclusive": (stress["relative_to_bh"] >= 0.10),
            "base_hourly_mdd_not_worse_than_bh": (
                base["strategy_maximum_drawdown"] >= base["bh_maximum_drawdown"]
            ),
            "stress_hourly_mdd_not_worse_than_bh": (
                stress["strategy_maximum_drawdown"] >= stress["bh_maximum_drawdown"]
            ),
            "early_stress_relative_to_bh_strictly_positive": (
                scenarios["stress"]["early"]["relative_to_bh"] > 0.0
            ),
            "late_stress_relative_to_bh_strictly_positive": (
                scenarios["stress"]["late"]["relative_to_bh"] > 0.0
            ),
        }
        passed = all(gates.values())
        conclusion = (
            "SUPPORTS_WITHIN_SCOPE_FOR_SEPARATELY_AUTHORIZED_DEMO_OR_"
            "PAPER_FORWARD_VALIDATION_ONLY"
            if passed
            else "DOES_NOT_SUPPORT"
        )
        failed_prerequisites = []
    if tuple(gates) != ECONOMIC_GATE_NAMES:
        raise StudyError("economic gates differ from the frozen eight and order")
    payload = {
        "schema_version": 1,
        "status": "PASS" if passed else "FAIL",
        "conclusion": conclusion,
        "canonical_digest": analysis_digest,
        "prerequisites": {
            "source_preflight": True,
            "semantic_seal": True,
            "source_identity": True,
            "deterministic_replay": True,
            "hourly_ledger_and_solvency_buffer": ledger_pass,
        },
        "failed_prerequisites": failed_prerequisites,
        "economic_gates": gates,
        "failed_economic_gates": [
            name for name, gate_passed in gates.items() if gate_passed is False
        ],
        "scope": (
            "launch-initialized CoinDesk BTIS1 signal mapped to a frozen "
            "0.5x-to-1.5x long-only Binance USD-M perpetual research ledger; "
            "any PASS permits only proposing separately authorized Demo/paper "
            "forward validation"
        ),
    }
    write_json(STUDY_DIR / "qualification.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def _synthetic_kline_row(opened: datetime, price: float = 100.0) -> list[str]:
    if opened.tzinfo != UTC:
        raise StudyError("synthetic timestamp must be UTC")
    units = 1_000
    open_raw = int(opened.timestamp()) * units + opened.microsecond // 1_000
    close_raw = open_raw + 3600 * units - 1
    return [
        str(open_raw),
        str(price),
        str(price + 1.0),
        str(price - 1.0),
        str(price + 0.5),
        "1",
        str(close_raw),
        "1",
        "1",
        "1",
        "1",
        "0",
    ]


def _synthetic_funding_row(
    timestamp: datetime, interval: int = 8, rate: float = 0.0001
) -> list[str]:
    return [
        str(int(timestamp.timestamp()) * 1_000),
        str(interval),
        str(rate),
    ]


def command_self_check() -> None:
    spot_expected = expected_spot_keys()
    contract_expected = expected_contract_keys()
    mark_expected = expected_mark_keys()
    funding_expected = expected_funding_keys()
    if reference_days()[0] != SOURCE_START or reference_days()[-1] != LAST_ACTION_DATE:
        raise StudyError("synthetic/static reference boundary self-check failed")
    if len(tuple(_date_range(SOURCE_START, EVALUATION_START))) != 180:
        raise StudyError("180-day launch warmup self-check failed")
    if TERMINAL_DATE in action_days():
        raise StudyError("terminal no-action self-check failed")
    if local_hour_open(TERMINAL_DATE, BASE_EXECUTION_HOUR) != datetime(
        2026, 7, 1, 1, 0, tzinfo=UTC
    ) or local_hour_open(TERMINAL_DATE, STRESS_EXECUTION_HOUR) != datetime(
        2026, 7, 1, 2, 0, tzinfo=UTC
    ):
        raise StudyError("2026-07-01 terminal-object boundary self-check failed")
    if capped_applied_index(4, None) != 4:
        raise StudyError("first applied initialization self-check failed")
    if capped_applied_index(0, 4) != 2 or capped_applied_index(4, 0) != 2:
        raise StudyError("maximum two-level change self-check failed")
    increasing = [100.0 + index for index in range(180)]
    if not _moving_average(list(reversed(increasing)), 1.0) > _moving_average(
        list(reversed(increasing)), 5.0
    ):
        raise StudyError("EWMA direction self-check failed")

    buy = _solve_target_quantity(1.0, 0.0, 100.0, 99.5, 1.5, 0.01)
    achieved = buy.quantity * 100.0 / buy.equity_after
    if not math.isclose(achieved, 1.5, rel_tol=0.0, abs_tol=ROOT_TOLERANCE):
        raise StudyError("buy-side exact target root self-check failed")
    sell = _solve_target_quantity(
        buy.equity_after, buy.quantity, 101.0, 101.5, 0.5, 0.01
    )
    achieved = sell.quantity * 101.0 / sell.equity_after
    if not math.isclose(achieved, 0.5, rel_tol=0.0, abs_tol=ROOT_TOLERANCE):
        raise StudyError("sell-side exact target root self-check failed")
    funded, cashflow, effective = _apply_funding(
        1.0, 0.01, 100.0, 0.01, SCENARIOS["stress"]
    )
    if not (
        math.isclose(effective, 0.0125)
        and math.isclose(cashflow, -0.0125)
        and math.isclose(funded, 0.9875)
    ):
        raise StudyError("stress funding and funding-before-action self-check failed")
    if not math.isclose(_effective_funding_rate(-0.01, SCENARIOS["stress"]), -0.0075):
        raise StudyError("negative stress funding haircut self-check failed")

    if date(2024, 1, 1) not in HOLIDAYS:
        raise StudyError("fixed holiday self-check failed")
    if date(2023, 11, 10) in HOLIDAYS:
        raise StudyError("Saturday Federal Reserve rule self-check failed")
    if date(2024, 11, 28) not in HOLIDAYS:
        raise StudyError("Thanksgiving self-check failed")

    synthetic_key = datetime(2024, 3, 1, 20, 0, tzinfo=UTC)
    synthetic_source = "synthetic/required.csv"
    expected = {
        synthetic_key: ExpectedKey(
            roles=("SYNTHETIC_REFERENCE",),
            source_object=synthetic_source,
        ),
    }
    passing = KlineScanner("synthetic", expected)
    passing.consume(
        _synthetic_kline_row(synthetic_key),
        f"{synthetic_source}:valid",
        synthetic_source,
    )
    unrelated = synthetic_key + timedelta(hours=3, minutes=17)
    passing.consume(
        _synthetic_kline_row(unrelated),
        f"{synthetic_source}:unconsumed-nonexact",
        synthetic_source,
    )
    passing_report = passing.require_pass()
    if passing_report["raw_diagnostics"]["non_exact_timestamps"] != 1:
        raise StudyError("unconsumed anomaly diagnostic self-check failed")

    duplicate = KlineScanner("synthetic", expected)
    duplicate.consume(
        _synthetic_kline_row(synthetic_key),
        f"{synthetic_source}:duplicate-1",
        synthetic_source,
    )
    duplicate.consume(
        _synthetic_kline_row(synthetic_key),
        f"{synthetic_source}:duplicate-2",
        synthetic_source,
    )
    if duplicate.report()["strict_issue_count"] == 0:
        raise StudyError("duplicate consumed-key stop self-check failed")
    non_exact = KlineScanner("synthetic", expected)
    non_exact.consume(
        _synthetic_kline_row(synthetic_key + timedelta(minutes=28)),
        "synthetic:nonexact-consumed-hour",
        synthetic_source,
    )
    issue_kinds = {item["kind"] for item in non_exact.report()["strict_issue_samples"]}
    if not {"non_exact_consumed_key", "missing_consumed_key"}.issubset(issue_kinds):
        raise StudyError("non-exact consumed-key stop self-check failed")
    invalid_low = KlineScanner("synthetic", expected)
    bad_row = _synthetic_kline_row(synthetic_key)
    bad_row[3] = "102"
    invalid_low.consume(bad_row, "synthetic:invalid-low", synthetic_source)
    if invalid_low.report()["strict_issue_count"] == 0:
        raise StudyError("invalid consumed OHLC stop self-check failed")

    wrong_kline_source = KlineScanner("synthetic", expected)
    wrong_kline_source.consume(
        _synthetic_kline_row(synthetic_key),
        "synthetic/wrong.csv:source-mismatch",
        "synthetic/wrong.csv",
    )
    if "consumed_key_wrong_source_object" not in {
        item["kind"] for item in wrong_kline_source.report()["strict_issue_samples"]
    }:
        raise StudyError("consumed kline source-object binding self-check failed")

    funding_timestamps = tuple(
        timestamp
        for index, timestamp in enumerate(
            _hour_range(
                datetime(2024, 1, 1, 0, tzinfo=UTC),
                datetime(2024, 1, 2, 0, tzinfo=UTC),
            )
        )
        if index % 8 == 0
    )
    synthetic_funding_source = "synthetic/funding-required.csv"
    synthetic_funding_expected = {
        timestamp: ExpectedKey(
            roles=("SYNTHETIC_FUNDING_EVENT",),
            source_object=synthetic_funding_source,
        )
        for timestamp in funding_timestamps
    }
    funding = FundingScanner(synthetic_funding_expected)
    for timestamp in funding_timestamps:
        funding.consume(
            _synthetic_funding_row(timestamp),
            f"{synthetic_funding_source}:{timestamp.isoformat()}",
            synthetic_funding_source,
        )
    if len(funding.events) != 4:
        raise StudyError("synthetic funding parser self-check failed")
    duplicate_funding = FundingScanner(
        {
            synthetic_key: ExpectedKey(
                roles=("SYNTHETIC_FUNDING_EVENT",),
                source_object=synthetic_funding_source,
            )
        }
    )
    row = _synthetic_funding_row(synthetic_key)
    duplicate_funding.consume(
        row,
        "synthetic:funding-1",
        synthetic_funding_source,
    )
    duplicate_funding.consume(
        row,
        "synthetic:funding-2",
        synthetic_funding_source,
    )
    if duplicate_funding.strict_issue_total == 0:
        raise StudyError("duplicate funding stop self-check failed")
    wrong_funding_source = FundingScanner(
        {
            synthetic_key: ExpectedKey(
                roles=("SYNTHETIC_FUNDING_EVENT",),
                source_object=synthetic_funding_source,
            )
        }
    )
    wrong_funding_source.consume(
        row,
        "synthetic/funding-wrong.csv:source-mismatch",
        "synthetic/funding-wrong.csv",
    )
    if "consumed_funding_key_wrong_source_object" not in {
        item["kind"] for item in wrong_funding_source.strict_issues
    }:
        raise StudyError("consumed funding source-object binding self-check failed")
    unconsumed_funding = FundingScanner({})
    unconsumed_row = _synthetic_funding_row(
        datetime(2023, 10, 1, 0, tzinfo=UTC), interval=0
    )
    unconsumed_funding.consume(
        unconsumed_row,
        "synthetic:unconsumed-funding",
        synthetic_funding_source,
    )
    if (
        unconsumed_funding.strict_issue_total != 0
        or unconsumed_funding.diagnostic_issue_total != 1
    ):
        raise StudyError("unconsumed funding diagnostic self-check failed")

    object_count = (len(SPOT_MONTHS) + len(PERP_MONTHS) * 3 + 4) * 2
    if len(expected_source_objects()) != object_count:
        raise StudyError("source-object count self-check failed")

    terminal_base = local_hour_open(TERMINAL_DATE, BASE_EXECUTION_HOUR)
    terminal_stress = local_hour_open(TERMINAL_DATE, STRESS_EXECUTION_HOUR)
    terminal_expectations = {
        "spot_base": spot_expected[terminal_base].source_object,
        "spot_stress": spot_expected[terminal_stress].source_object,
        "mark_base": mark_expected[terminal_base].source_object,
        "mark_stress": mark_expected[terminal_stress].source_object,
        "funding_base": funding_expected[terminal_base].source_object,
        "funding_stress": funding_expected[terminal_stress].source_object,
    }
    for label, source_object in terminal_expectations.items():
        kind = label.split("_", 1)[0]
        expected_daily = expected_source_object(kind, terminal_base)
        if source_object != expected_daily:
            raise StudyError(
                f"terminal {label} key is not bound to its frozen daily object"
            )
    if terminal_base in contract_expected or terminal_stress in contract_expected:
        raise StudyError("terminal no-action contract key was invented")
    contract_daily = expected_source_object("contract", terminal_base)
    if contract_daily not in {item["path"] for item in expected_source_objects()}:
        raise StudyError("frozen terminal contract daily object is not closed")
    print(
        json.dumps(
            {
                "status": "PASS",
                "market_data_used": False,
                "market_outcomes_computed": False,
                "source_months": {
                    "spot": [SPOT_MONTHS[0], SPOT_MONTHS[-1]],
                    "perp": [PERP_MONTHS[0], PERP_MONTHS[-1]],
                },
                "expected_source_objects": len(expected_source_objects()),
                "expected_unique_consumed_keys": {
                    "spot": len(spot_expected),
                    "contract": len(contract_expected),
                    "mark": len(mark_expected),
                    "funding_event_candidates": len(funding_expected),
                },
                "expected_key_contract_digest": expected_key_contract_digest(),
                "initial_applied": "same-day raw BTI",
                "maximum_level_change_after_initialization": 2,
                "target_leverage_levels": [0.5, 0.75, 1.0, 1.25, 1.5],
                "event_order": [
                    "mark advance",
                    "funding on old quantity",
                    "rebalance at contract open",
                    "mark-low buffer",
                    "record hourly equity",
                ],
                "minimum_solvency_buffer": MINIMUM_SOLVENCY_BUFFER,
                "target_root_tolerance": ROOT_TOLERANCE,
                "terminal_daily_object_date": TERMINAL_UTC_ARCHIVE_DATE,
                "terminal_daily_source_bindings": terminal_expectations,
                "terminal_contract_consumed_key": False,
                "terminal_contract_frozen_object": contract_daily,
                "strict_consumed_vs_diagnostic_unconsumed": True,
                "economic_gate_count": len(ECONOMIC_GATE_NAMES),
                "zoneinfo": str(NY),
            },
            ensure_ascii=False,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=(
            "self-check",
            "seal",
            "fetch",
            "preflight",
            "analyze",
            "replay",
            "qualify",
        ),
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
