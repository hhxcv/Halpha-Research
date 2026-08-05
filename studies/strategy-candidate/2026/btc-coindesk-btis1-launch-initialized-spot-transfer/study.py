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
        "HALPHA_BTIS1_LAUNCH_DATA_ROOT",
        str(Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / f'{STUDY_SLUG}'),
    )
)
RAW_DIR = DATA_ROOT / "raw"
FETCH_MANIFEST = DATA_ROOT / "fetch_manifest.json"
NY = ZoneInfo("America/New_York")

CANDIDATE_FAMILY_ID = "BTC_COINDESK_BTIS1_BINANCE_SPOT_TRANSFER_2026"
CANDIDATE_ID = "BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_BINANCE_SPOT_TRANSFER_2026"
PARENT_PATH = (
    "research/studies/strategy-candidate/2026/"
    "btc-coindesk-btis1-spot-allocation-transfer"
)
PARENT_SEMANTIC_DIGEST = (
    "184f9278f1cd0cafe72f0216f99dacb0252cb4f38c6b7c0ff67090dd04a13bad"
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

BINANCE_MONTHLY_ROOT = "https://data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h"
BINANCE_DAILY_ROOT = "https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1h"
FIRST_ARCHIVE_MONTH = date(2023, 4, 1)
LAST_ARCHIVE_MONTH = date(2026, 6, 1)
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


class StudyError(RuntimeError):
    pass


class SourceContractError(StudyError):
    def __init__(self, message: str, report: dict[str, Any]):
        super().__init__(message)
        self.report = report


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
class ExpectedKey:
    day: date
    roles: tuple[str, ...]
    source_object: str


def expected_source_object(timestamp: datetime) -> str:
    terminal_name = f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
    if timestamp.date().isoformat() == TERMINAL_UTC_ARCHIVE_DATE:
        return f"raw/binance/daily/{terminal_name}"
    month = timestamp.strftime("%Y-%m")
    if month not in MONTHS:
        raise StudyError(f"consumed key falls outside frozen source objects: {timestamp}")
    return f"raw/binance/BTCUSDT-1h-{month}.zip"


def expected_consumed_keys() -> dict[datetime, ExpectedKey]:
    mutable: dict[datetime, tuple[date, set[str]]] = {}

    def add(timestamp: datetime, day: date, role: str) -> None:
        if timestamp in mutable:
            existing_day, roles = mutable[timestamp]
            if existing_day != day:
                raise StudyError("one UTC key maps to two local dates")
            roles.add(role)
        else:
            mutable[timestamp] = (day, {role})

    for day in reference_days():
        add(local_hour_open(day, 15), day, "REFERENCE_CLOSE")
    action_set = set(action_days())
    for day in _date_range(EVALUATION_START, TERMINAL_DATE):
        base_key = local_hour_open(day, BASE_EXECUTION_HOUR)
        stress_key = local_hour_open(day, STRESS_EXECUTION_HOUR)
        add(base_key, day, "BASE_MARK_OPEN")
        add(stress_key, day, "STRESS_MARK_OPEN")
        if day in action_set:
            add(base_key, day, "BASE_ACTION_OPEN")
            add(stress_key, day, "STRESS_ACTION_OPEN")

    return {
        timestamp: ExpectedKey(
            day=day,
            roles=tuple(sorted(roles)),
            source_object=expected_source_object(timestamp),
        )
        for timestamp, (day, roles) in sorted(mutable.items())
    }


def expected_key_contract_digest() -> str:
    rows = [
        {
            "utc_open": timestamp.isoformat(),
            "local_day": key.day.isoformat(),
            "roles": list(key.roles),
            "source_object": key.source_object,
        }
        for timestamp, key in expected_consumed_keys().items()
    ]
    return sha256_bytes(canonical_bytes(rows))


def _expected_source_objects() -> tuple[dict[str, str], ...]:
    objects: list[dict[str, str]] = []
    for month in MONTHS:
        archive_name = f"BTCUSDT-1h-{month}.zip"
        relative = f"raw/binance/{archive_name}"
        url = f"{BINANCE_MONTHLY_ROOT}/{archive_name}"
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


def _fetch_month(month: str) -> list[dict[str, Any]]:
    archive_name = f"BTCUSDT-1h-{month}.zip"
    url = f"{BINANCE_MONTHLY_ROOT}/{archive_name}"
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
    for item in _expected_source_objects():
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
    terminal_path = f"raw/binance/daily/BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
    if terminal_path not in {row["path"] for row in current_rows}:
        raise StudyError("required 2026-07-01 terminal daily archive is absent")
    return identity


def _archive_path(month: str) -> Path:
    archive_name = f"BTCUSDT-1h-{month}.zip"
    directory = RAW_DIR / "binance"
    archive = directory / archive_name
    checksum = directory / f"{archive_name}.CHECKSUM"
    if not archive.is_file() or not checksum.is_file():
        raise StudyError(f"missing archive/checksum: {archive_name}")
    expected = _checksum(checksum.read_bytes(), archive_name)
    if sha256_file(archive) != expected:
        raise StudyError(f"official checksum changed: {archive_name}")
    return archive


def _terminal_archive_path() -> Path:
    archive_name = f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
    directory = RAW_DIR / "binance" / "daily"
    archive = directory / archive_name
    checksum = directory / f"{archive_name}.CHECKSUM"
    if not archive.is_file() or not checksum.is_file():
        raise StudyError(f"missing required terminal archive/checksum: {archive_name}")
    expected = _checksum(checksum.read_bytes(), archive_name)
    if sha256_file(archive) != expected:
        raise StudyError(f"official checksum changed: {archive_name}")
    return archive


def _rows(archive: Path) -> Iterable[tuple[int, list[str]]]:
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
                yield row_number, row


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
    return EpochValue(raw=value, units_per_second=units, instant=instant)


def is_exact_hour(value: datetime) -> bool:
    return value.minute == 0 and value.second == 0 and value.microsecond == 0


def _valid_ohlc(
    row: list[str],
) -> tuple[tuple[float, float, float, float] | None, str | None]:
    if len(row) < 7:
        return None, "short_row"
    try:
        values = tuple(float(row[index]) for index in (1, 2, 3, 4))
    except ValueError:
        return None, "non_numeric_ohlc"
    open_value, high, low, close = values
    if not all(math.isfinite(value) and value > 0.0 for value in values):
        return None, "non_positive_or_non_finite_ohlc"
    if high < max(open_value, close) or low > min(open_value, close) or high < low:
        return None, "invalid_ohlc_order"
    return (open_value, high, low, close), None


def _valid_close_time(row: list[str], opened: EpochValue) -> bool:
    if len(row) < 7:
        return False
    try:
        closed = int(row[6])
    except ValueError:
        return False
    expected = opened.raw + 3600 * opened.units_per_second - 1
    return closed == expected


@dataclass
class RawDiagnostics:
    total_rows: int = 0
    consumed_rows: int = 0
    non_consumed_rows: int = 0
    timestamp_parse_errors: int = 0
    non_exact_timestamps: int = 0
    duplicate_non_consumed_timestamps: int = 0
    short_or_invalid_ohlc_rows: int = 0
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
            "short_or_invalid_ohlc_rows": self.short_or_invalid_ohlc_rows,
            "invalid_close_time_rows": self.invalid_close_time_rows,
            "samples": list(self.samples or []),
        }


class SourceScanner:
    def __init__(self, expected: dict[datetime, ExpectedKey]):
        self.expected = expected
        self.hits = {timestamp: 0 for timestamp in expected}
        self.values: dict[datetime, tuple[float, float, float, float]] = {}
        self.seen_non_consumed: set[datetime] = set()
        self.strict_issues: list[dict[str, Any]] = []
        self.strict_issue_total = 0
        self.diagnostics = RawDiagnostics()

    def _strict(
        self, kind: str, key: datetime, source: str, roles: tuple[str, ...]
    ) -> None:
        self.strict_issue_total += 1
        if len(self.strict_issues) < 50:
            self.strict_issues.append(
                {
                    "kind": kind,
                    "utc_key": key.isoformat(),
                    "source": source,
                    "roles": list(roles),
                }
            )

    def consume(self, row: list[str], source: str, source_object: str) -> None:
        self.diagnostics.total_rows += 1
        if not row:
            self.diagnostics.non_consumed_rows += 1
            self.diagnostics.short_or_invalid_ohlc_rows += 1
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
        hour_bucket = opened.instant.replace(minute=0, second=0, microsecond=0)
        expected_exact = self.expected.get(opened.instant)
        expected_bucket = self.expected.get(hour_bucket)

        if not exact:
            self.diagnostics.non_exact_timestamps += 1
            if expected_bucket is not None:
                self._strict(
                    "non_exact_consumed_key",
                    hour_bucket,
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
            values, ohlc_error = _valid_ohlc(row)
            if values is None:
                self.diagnostics.short_or_invalid_ohlc_rows += 1
                self.diagnostics.add_sample(
                    ohlc_error or "invalid_ohlc",
                    source,
                    opened.instant.isoformat(),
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
        values, ohlc_error = _valid_ohlc(row)
        if values is None:
            self.diagnostics.short_or_invalid_ohlc_rows += 1
            self._strict(
                ohlc_error or "invalid_consumed_ohlc",
                opened.instant,
                source,
                expected_exact.roles,
            )
        elif self.hits[opened.instant] == 1:
            self.values[opened.instant] = values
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
                "source": "all_frozen_archives",
                "roles": list(self.expected[timestamp].roles),
            }
            for timestamp, hits in self.hits.items()
            if hits == 0
        ]
        strict = self.strict_issues + missing
        role_counts: dict[str, int] = {}
        for key in self.expected.values():
            for role in key.roles:
                role_counts[role] = role_counts.get(role, 0) + 1
        return {
            "expected_unique_keys": len(self.expected),
            "expected_role_counts": dict(sorted(role_counts.items())),
            "matched_unique_keys": sum(hits == 1 for hits in self.hits.values()),
            "strict_issue_count": self.strict_issue_total + len(missing),
            "strict_issue_samples": strict[:50],
            "raw_diagnostics": self.diagnostics.payload(),
        }

    def require_pass(self) -> dict[str, Any]:
        report = self.report()
        if report["strict_issue_count"]:
            raise SourceContractError(
                "one or more consumed reference/action/mark keys violate the frozen contract",
                report,
            )
        return report


@dataclass(frozen=True)
class PriceData:
    references: dict[date, float]
    base_marks: dict[date, float]
    stress_marks: dict[date, float]
    source_identity_digest: str
    key_contract_digest: str
    source_report: dict[str, Any]


def _scan_source() -> PriceData:
    source_identity = _verified_source_identity()
    expected = expected_consumed_keys()
    scanner = SourceScanner(expected)
    archives = [_archive_path(month) for month in MONTHS]
    terminal_archive = _terminal_archive_path()
    archives.append(terminal_archive)
    for archive in archives:
        source_object = str(archive.relative_to(DATA_ROOT)).replace("\\", "/")
        for row_number, row in _rows(archive):
            scanner.consume(
                row,
                f"{source_object}:{row_number}",
                source_object,
            )
    report = scanner.require_pass()

    references: dict[date, float] = {}
    base: dict[date, float] = {}
    stress: dict[date, float] = {}
    for timestamp, key in expected.items():
        values = scanner.values[timestamp]
        open_value, _, _, close = values
        if "REFERENCE_CLOSE" in key.roles:
            if key.day in references:
                raise StudyError(f"duplicate normalized reference day: {key.day}")
            references[key.day] = round(close, 2)
        if "BASE_MARK_OPEN" in key.roles:
            if key.day in base:
                raise StudyError(f"duplicate normalized base mark: {key.day}")
            base[key.day] = open_value
        if "STRESS_MARK_OPEN" in key.roles:
            if key.day in stress:
                raise StudyError(f"duplicate normalized stress mark: {key.day}")
            stress[key.day] = open_value
    return PriceData(
        references=references,
        base_marks=base,
        stress_marks=stress,
        source_identity_digest=source_identity,
        key_contract_digest=expected_key_contract_digest(),
        source_report=report,
    )


def command_preflight() -> None:
    seal = verify_seal()
    try:
        prices = _scan_source()
        payload = {
            "schema_version": 1,
            "status": "PASS",
            "seal_semantic_digest": seal["semantic_digest"],
            "source_identity_digest": prices.source_identity_digest,
            "expected_key_contract_digest": prices.key_contract_digest,
            "coverage": {
                "source_start": SOURCE_START.isoformat(),
                "source_end": TERMINAL_DATE.isoformat(),
                "reference_first": min(prices.references).isoformat(),
                "reference_last": max(prices.references).isoformat(),
                "reference_count": len(prices.references),
                "evaluation_first_action": EVALUATION_START.isoformat(),
                "split": SPLIT_DATE.isoformat(),
                "terminal_mark": TERMINAL_DATE.isoformat(),
                "terminal_action": None,
                "monthly_archives": [MONTHS[0], MONTHS[-1]],
                "required_terminal_daily_archive": (
                    f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
                ),
            },
            "source_contract": prices.source_report,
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
        "source_identity_digest": prices.source_identity_digest,
        "fetch_manifest_sha256": sha256_file(FETCH_MANIFEST),
        "required_terminal_daily_archive": (
            f"raw/binance/daily/BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
        ),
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
    day: date,
    references: dict[date, float],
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
    target_weight: float
    changed: bool
    components: tuple[int, ...]


def _applied_records(prices: PriceData) -> dict[date, AppliedRecord]:
    records: dict[date, AppliedRecord] = {}
    previous: int | None = None
    for day in action_days():
        raw_index, indicator, components = raw_indicator(day, prices.references)
        applied = capped_applied_index(raw_index, previous)
        changed = previous is None or applied != previous
        records[day] = AppliedRecord(
            day=day,
            raw_index=raw_index,
            raw_indicator=indicator,
            applied_index=applied,
            applied_indicator=INDICATOR_LEVELS[applied],
            target_weight=(INDICATOR_LEVELS[applied] + 1.0) / 2.0,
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


def _rebalance(
    cash: float,
    btc: float,
    price: float,
    target_weight: float,
    cost_rate: float,
) -> tuple[float, float, float, float]:
    if not (
        cash >= 0.0
        and btc >= 0.0
        and price > 0.0
        and 0.0 <= target_weight <= 1.0
        and 0.0 <= cost_rate < 1.0
    ):
        raise StudyError("invalid rebalance input")
    equity = cash + btc * price
    current_notional = btc * price
    if target_weight * equity >= current_notional:
        target_notional = (
            target_weight
            * (equity + cost_rate * current_notional)
            / (1.0 + target_weight * cost_rate)
        )
    else:
        target_notional = (
            target_weight
            * (equity - cost_rate * current_notional)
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


def _simulate(
    records: dict[date, AppliedRecord],
    marks: dict[date, float],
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
        price = marks[day]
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

    first_price = marks[start]
    bh_btc = 1.0 / (first_price * (1.0 + cost_rate))
    bh_wealth = [1.0] + [bh_btc * marks[day] for day in _date_range(start, end)]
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
    indicator_diagnostics = [
        {
            "date": day.isoformat(),
            "raw_indicator": record.raw_indicator,
            "applied_indicator": record.applied_indicator,
            "target_weight": record.target_weight,
            "changed": record.changed,
            "components": list(record.components),
        }
        for day, record in sorted(records.items())
    ]
    scenarios: dict[str, Any] = {}
    for name, cost_rate, marks in (
        ("base", BASE_COST, prices.base_marks),
        ("stress", STRESS_COST, prices.stress_marks),
    ):
        scenarios[name] = {
            "full": _simulate(
                records, marks, EVALUATION_START, TERMINAL_DATE, cost_rate
            ),
            "early": _simulate(records, marks, EVALUATION_START, SPLIT_DATE, cost_rate),
            "late": _simulate(records, marks, SPLIT_DATE, TERMINAL_DATE, cost_rate),
        }
    core = {
        "schema_version": 1,
        "candidate_family_id": CANDIDATE_FAMILY_ID,
        "candidate_id": CANDIDATE_ID,
        "lineage": {
            "parent_path": PARENT_PATH,
            "parent_semantic_digest": PARENT_SEMANTIC_DIGEST,
            "parent_conclusion": "INSUFFICIENT_EVIDENCE_STOP",
            "parent_economic_outcomes": "NOT_COMPUTED",
        },
        "source_identity_digest": prices.source_identity_digest,
        "expected_key_contract_digest": prices.key_contract_digest,
        "evaluation": {
            "source_start": SOURCE_START.isoformat(),
            "first_action": EVALUATION_START.isoformat(),
            "split_date": SPLIT_DATE.isoformat(),
            "terminal_mark": TERMINAL_DATE.isoformat(),
            "terminal_action": None,
            "initial_applied_rule": "same-day raw BTI",
            "eligible_action_days": len(records),
            "applied_change_days": sum(record.changed for record in records.values()),
        },
        "scenarios": scenarios,
        "indicator_diagnostics": indicator_diagnostics,
    }
    return {"canonical_digest": sha256_bytes(canonical_bytes(core)), "core": core}


def command_analyze() -> None:
    seal = verify_seal()
    preflight = _require_preflight()
    prices = _scan_source()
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
    prices = _scan_source()
    replayed = _analysis(prices)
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
        raise StudyError("analysis source identity differs from current raw bytes")
    if preflight.get("source_identity_digest") != raw_identity:
        raise StudyError("preflight source identity differs from current raw bytes")
    if replay.get("seal_semantic_digest") != seal["semantic_digest"]:
        raise StudyError("replay belongs to a different semantic seal")
    if (
        replay.get("status") != "PASS"
        or not replay.get("exact_core_equality")
        or replay.get("analysis_digest") != analysis_digest
        or replay.get("replay_digest") != analysis_digest
    ):
        raise StudyError("deterministic replay prerequisite failed")

    scenarios = analysis["core"]["scenarios"]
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
        "stress_relative_to_bh_min_inclusive": stress["relative_to_bh"] >= 0.10,
        "base_mdd_improvement_min_inclusive": base["mdd_improvement"] >= 0.10,
        "stress_mdd_improvement_min_inclusive": stress["mdd_improvement"] >= 0.10,
        "early_stress_relative_to_bh_strictly_positive": (
            scenarios["stress"]["early"]["relative_to_bh"] > 0.0
        ),
        "late_stress_relative_to_bh_strictly_positive": (
            scenarios["stress"]["late"]["relative_to_bh"] > 0.0
        ),
    }
    if len(gates) != 8:
        raise StudyError("economic gate count differs from the frozen eight")
    passed = all(gates.values())
    payload = {
        "schema_version": 1,
        "status": "PASS" if passed else "FAIL",
        "conclusion": "SUPPORTS_WITHIN_SCOPE" if passed else "DOES_NOT_SUPPORT",
        "canonical_digest": analysis_digest,
        "prerequisites": {
            "source_preflight": True,
            "semantic_seal": True,
            "source_identity": True,
            "deterministic_replay": True,
        },
        "economic_gates": gates,
        "failed_economic_gates": [
            name for name, gate_passed in gates.items() if not gate_passed
        ],
        "scope": (
            "post-BTIS1-launch initialized Binance Spot venue/rule transfer only; "
            "never BTIS1 point replication; any PASS permits only proposing a "
            "separately authorized Demo/paper forward validation"
        ),
    }
    write_json(STUDY_DIR / "qualification.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def _synthetic_row(opened: datetime, price: float = 100.0) -> list[str]:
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


def command_self_check() -> None:
    expected = expected_consumed_keys()
    role_counts: dict[str, int] = {}
    for key in expected.values():
        for role in key.roles:
            role_counts[role] = role_counts.get(role, 0) + 1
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
    recent = list(reversed(increasing))
    if not _moving_average(recent, 1.0) > _moving_average(recent, 5.0):
        raise StudyError("EWMA direction self-check failed")

    cash, btc, _, _ = _rebalance(1.0, 0.0, 100.0, 0.75, 0.01)
    equity = cash + btc * 100.0
    if not math.isclose(btc * 100.0 / equity, 0.75, rel_tol=0, abs_tol=1e-12):
        raise StudyError("partial-allocation buy ledger self-check failed")
    cash, btc, _, _ = _rebalance(cash, btc, 100.0, 0.25, 0.01)
    equity = cash + btc * 100.0
    if not math.isclose(btc * 100.0 / equity, 0.25, rel_tol=0, abs_tol=1e-12):
        raise StudyError("partial-allocation sell ledger self-check failed")

    if date(2024, 1, 1) not in HOLIDAYS:
        raise StudyError("fixed holiday self-check failed")
    if date(2023, 11, 10) in HOLIDAYS:
        raise StudyError("Saturday Federal Reserve rule self-check failed")
    if date(2024, 11, 28) not in HOLIDAYS:
        raise StudyError("Thanksgiving self-check failed")

    synthetic_key = datetime(2024, 3, 1, 20, 0, tzinfo=UTC)
    synthetic_expected = {
        synthetic_key: ExpectedKey(
            day=date(2024, 3, 1),
            roles=("SYNTHETIC_REFERENCE",),
            source_object="synthetic/required.csv",
        )
    }
    passing = SourceScanner(synthetic_expected)
    passing.consume(
        _synthetic_row(synthetic_key),
        "synthetic/required.csv:valid",
        "synthetic/required.csv",
    )
    unrelated = synthetic_key + timedelta(hours=3, minutes=17)
    passing.consume(
        _synthetic_row(unrelated),
        "synthetic/required.csv:unconsumed-nonexact",
        "synthetic/required.csv",
    )
    passing_report = passing.require_pass()
    if passing_report["raw_diagnostics"]["non_exact_timestamps"] != 1:
        raise StudyError("unconsumed anomaly diagnostic self-check failed")

    duplicate = SourceScanner(synthetic_expected)
    duplicate.consume(
        _synthetic_row(synthetic_key),
        "synthetic/required.csv:duplicate-1",
        "synthetic/required.csv",
    )
    duplicate.consume(
        _synthetic_row(synthetic_key),
        "synthetic/required.csv:duplicate-2",
        "synthetic/required.csv",
    )
    if duplicate.report()["strict_issue_count"] == 0:
        raise StudyError("duplicate consumed-key stop self-check failed")

    non_exact = SourceScanner(synthetic_expected)
    non_exact.consume(
        _synthetic_row(synthetic_key + timedelta(minutes=28)),
        "synthetic:nonexact-consumed-hour",
        "synthetic/required.csv",
    )
    issue_kinds = {item["kind"] for item in non_exact.report()["strict_issue_samples"]}
    if "non_exact_consumed_key" not in issue_kinds:
        raise StudyError("non-exact consumed-key stop self-check failed")
    if "missing_consumed_key" not in issue_kinds:
        raise StudyError("missing consumed-key stop self-check failed")

    invalid_close = SourceScanner(synthetic_expected)
    bad_row = _synthetic_row(synthetic_key)
    bad_row[6] = str(int(bad_row[6]) - 1)
    invalid_close.consume(
        bad_row,
        "synthetic/required.csv:invalid-close",
        "synthetic/required.csv",
    )
    if "invalid_consumed_close_time" not in {
        item["kind"] for item in invalid_close.report()["strict_issue_samples"]
    }:
        raise StudyError("consumed close-time stop self-check failed")

    wrong_source = SourceScanner(synthetic_expected)
    wrong_source.consume(
        _synthetic_row(synthetic_key),
        "synthetic/wrong.csv:source-mismatch",
        "synthetic/wrong.csv",
    )
    if "consumed_key_wrong_source_object" not in {
        item["kind"] for item in wrong_source.report()["strict_issue_samples"]
    }:
        raise StudyError("consumed source-object binding self-check failed")

    terminal_base_key = local_hour_open(TERMINAL_DATE, BASE_EXECUTION_HOUR)
    terminal_stress_key = local_hour_open(TERMINAL_DATE, STRESS_EXECUTION_HOUR)
    required_terminal_object = (
        f"raw/binance/daily/BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
    )
    if (
        expected[terminal_base_key].source_object != required_terminal_object
        or expected[terminal_stress_key].source_object != required_terminal_object
    ):
        raise StudyError("terminal consumed keys are not bound to the daily object")

    if len(_expected_source_objects()) != len(MONTHS) * 2 + 2:
        raise StudyError("source-object count self-check failed")
    print(
        json.dumps(
            {
                "status": "PASS",
                "market_data_used": False,
                "market_outcomes_computed": False,
                "source_months": [MONTHS[0], MONTHS[-1]],
                "expected_source_objects": len(_expected_source_objects()),
                "expected_unique_consumed_keys": len(expected),
                "expected_role_counts": dict(sorted(role_counts.items())),
                "reference_boundary": [
                    reference_days()[0].isoformat(),
                    reference_days()[-1].isoformat(),
                ],
                "initial_applied": "same-day raw BTI",
                "maximum_level_change_after_initialization": 2,
                "terminal_daily_object": (
                    f"BTCUSDT-1h-{TERMINAL_UTC_ARCHIVE_DATE}.zip"
                ),
                "strict_consumed_vs_diagnostic_unconsumed": True,
                "economic_gate_count": 8,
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
