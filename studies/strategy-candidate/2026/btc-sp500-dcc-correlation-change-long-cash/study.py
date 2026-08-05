from __future__ import annotations

import os

# Freeze numerical thread counts before importing NumPy/SciPy so independent replay is stable.
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, date, datetime, time as dt_time, timedelta
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import scipy
from scipy.optimize import minimize
from scipy.signal import lfilter


STUDY_DIR = Path(__file__).resolve().parent
STUDY_SLUG = STUDY_DIR.name
DEFAULT_DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / STUDY_SLUG
RAW_DIR = DEFAULT_DATA_ROOT / "raw"
FETCH_MANIFEST_PATH = DEFAULT_DATA_ROOT / "fetch_manifest.json"

SEMANTIC_FILES = (
    "README.md",
    "sources.md",
    "preregistration.md",
    "checkpoint.json",
    "study.py",
)
GENERATED_FILES = (
    "seal.json",
    "source_manifest.json",
    "preflight.json",
    "analysis.json",
    "replay.json",
    "qualification.json",
    "result.md",
)

FRED_URL = (
    "https://fred.stlouisfed.org/graph/fredgraph.csv"
    "?id=SP500&cosd=2017-08-17&coed=2026-06-29"
)
BINANCE_ROOT = "https://data.binance.vision/data/spot/monthly/klines"
FIRST_DAILY_DATE = date(2017, 8, 17)
LAST_DAILY_DATE = date(2026, 6, 30)
EVALUATION_START = date(2021, 9, 7)
EVALUATION_END_EXCLUSIVE = date(2026, 6, 30)
EARLY_END_EXCLUSIVE = date(2024, 1, 2)
MIN_TRAINING_OBSERVATIONS = 500

GARCH_FIXED_STARTS = ((0.05, 0.90), (0.10, 0.80), (0.15, 0.75))
DCC_FIXED_STARTS = ((0.02, 0.95), (0.05, 0.90), (0.10, 0.80))
OPTIMIZER_BOUNDS = ((-20.0, 20.0), (-20.0, 10.0), (-12.0, 12.0), (-12.0, 12.0))
DCC_BOUNDS = ((-12.0, 12.0), (-12.0, 12.0))
OPTIMIZER_OPTIONS = {"maxiter": 1000, "ftol": 1e-12, "gtol": 1e-8}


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


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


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


def utc_now_text() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def month_range(start: date, end: date) -> list[str]:
    cursor = date(start.year, start.month, 1)
    final = date(end.year, end.month, 1)
    values: list[str] = []
    while cursor <= final:
        values.append(cursor.strftime("%Y-%m"))
        if cursor.month == 12:
            cursor = date(cursor.year + 1, 1, 1)
        else:
            cursor = date(cursor.year, cursor.month + 1, 1)
    return values


DAILY_MONTHS = tuple(month_range(date(2017, 8, 1), date(2026, 6, 1)))
HOURLY_MONTHS = tuple(month_range(date(2021, 9, 1), date(2026, 6, 1)))


def _download(url: str, destination: Path) -> dict[str, Any]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        return {
            "url": url,
            "path": str(destination.relative_to(DEFAULT_DATA_ROOT)).replace("\\", "/"),
            "size": destination.stat().st_size,
            "sha256": sha256_file(destination),
            "cached": True,
            "headers": {},
        }

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Halpha-research-source-audit/1.0"},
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
                "path": str(destination.relative_to(DEFAULT_DATA_ROOT)).replace("\\", "/"),
                "size": len(payload),
                "sha256": sha256_bytes(payload),
                "cached": False,
                "headers": headers,
            }
        except Exception as exc:  # pragma: no cover - network path
            last_error = exc
            if attempt < 2:
                time.sleep(1 + attempt)
    raise StudyError(f"download failed after three attempts: {url}: {last_error}")


def _expected_checksum(payload: bytes, archive_name: str) -> str:
    text = payload.decode("utf-8", errors="strict").strip()
    match = re.search(r"\b([0-9a-fA-F]{64})\b", text)
    if match is None:
        raise StudyError(f"official checksum is malformed for {archive_name}")
    expected = match.group(1).lower()
    if archive_name not in text:
        raise StudyError(f"official checksum does not name {archive_name}")
    return expected


def _fetch_binance_object(interval: str, month: str) -> list[dict[str, Any]]:
    archive_name = f"BTCUSDT-{interval}-{month}.zip"
    relative = f"BTCUSDT/{interval}/{archive_name}"
    url = f"{BINANCE_ROOT}/{relative}"
    directory = RAW_DIR / "binance" / interval
    checksum_path = directory / f"{archive_name}.CHECKSUM"
    archive_path = directory / archive_name

    checksum_meta = _download(f"{url}.CHECKSUM", checksum_path)
    expected = _expected_checksum(checksum_path.read_bytes(), archive_name)
    archive_meta = _download(url, archive_path)
    actual = archive_meta["sha256"]
    if actual != expected:
        raise StudyError(
            f"official checksum mismatch for {archive_name}: expected {expected}, got {actual}"
        )
    archive_meta["official_sha256"] = expected
    archive_meta["official_checksum_path"] = checksum_meta["path"]
    return [checksum_meta, archive_meta]


def command_fetch() -> None:
    DEFAULT_DATA_ROOT.mkdir(parents=True, exist_ok=True)
    objects: list[dict[str, Any]] = []

    fred_path = RAW_DIR / "fred" / "SP500_2017-08-17_2026-06-29.csv"
    fred_meta = _download(FRED_URL, fred_path)
    objects.append(fred_meta)

    tasks = [("1d", month) for month in DAILY_MONTHS]
    tasks.extend(("1h", month) for month in HOURLY_MONTHS)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            pool.submit(_fetch_binance_object, interval, month): (interval, month)
            for interval, month in tasks
        }
        for future in as_completed(futures):
            interval, month = futures[future]
            try:
                objects.extend(future.result())
            except Exception as exc:
                raise StudyError(f"failed Binance object {interval} {month}: {exc}") from exc

    objects.sort(key=lambda row: row["path"])
    manifest = {
        "schema_version": 1,
        "study": STUDY_SLUG,
        "acquired_at_utc": utc_now_text(),
        "data_root": str(DEFAULT_DATA_ROOT),
        "objects": objects,
    }
    manifest["object_identity_digest"] = sha256_bytes(
        canonical_bytes(
            [
                {
                    "path": row["path"],
                    "sha256": row["sha256"],
                    "size": row["size"],
                    "url": row["url"],
                }
                for row in objects
            ]
        )
    )
    write_json(FETCH_MANIFEST_PATH, manifest)
    print(
        json.dumps(
            {
                "status": "FETCHED",
                "objects": len(objects),
                "identity_digest": manifest["object_identity_digest"],
                "data_root": str(DEFAULT_DATA_ROOT),
            },
            ensure_ascii=False,
        )
    )


def _timestamp_from_archive(raw: str) -> datetime:
    value = int(raw)
    if value >= 100_000_000_000_000:
        seconds = value / 1_000_000
    elif value >= 100_000_000_000:
        seconds = value / 1_000
    else:
        raise StudyError(f"ambiguous Binance timestamp magnitude: {raw}")
    result = datetime.fromtimestamp(seconds, tz=UTC)
    if result.second != 0 or result.microsecond != 0:
        raise StudyError(f"Binance kline open is not on an exact minute: {raw}")
    return result


def _verified_archive(interval: str, month: str) -> Path:
    archive_name = f"BTCUSDT-{interval}-{month}.zip"
    directory = RAW_DIR / "binance" / interval
    archive = directory / archive_name
    checksum = directory / f"{archive_name}.CHECKSUM"
    if not archive.exists() or not checksum.exists():
        raise StudyError(f"missing fetched archive/checksum: {archive_name}")
    expected = _expected_checksum(checksum.read_bytes(), archive_name)
    actual = sha256_file(archive)
    if actual != expected:
        raise StudyError(f"checksum mismatch during parse: {archive_name}")
    return archive


def _iter_archive_rows(archive: Path) -> Iterable[list[str]]:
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


def _parse_binance(interval: str, months: Iterable[str]) -> dict[Any, float]:
    values: dict[Any, float] = {}
    for month in months:
        archive = _verified_archive(interval, month)
        for row in _iter_archive_rows(archive):
            if len(row) < 12:
                raise StudyError(f"short Binance row in {archive.name}")
            opened = _timestamp_from_archive(row[0].strip())
            try:
                open_value = float(row[1])
                high_value = float(row[2])
                low_value = float(row[3])
                close_value = float(row[4])
            except ValueError as exc:
                raise StudyError(f"non-numeric OHLC in {archive.name}") from exc
            ohlc = (open_value, high_value, low_value, close_value)
            if not all(math.isfinite(value) and value > 0 for value in ohlc):
                raise StudyError(f"non-positive/non-finite OHLC in {archive.name}")
            if high_value < max(open_value, close_value) or low_value > min(
                open_value, close_value
            ):
                raise StudyError(f"invalid OHLC ordering in {archive.name}")
            if interval == "1d":
                if (
                    opened.hour != 0
                    or opened.minute != 0
                    or opened.second != 0
                    or opened.microsecond != 0
                ):
                    raise StudyError(f"daily bar not UTC midnight: {opened.isoformat()}")
                key: Any = opened.date()
                value = close_value
            elif interval == "1h":
                if opened.minute != 0:
                    raise StudyError(f"hourly bar not on hour: {opened.isoformat()}")
                key = opened
                value = open_value
            else:
                raise AssertionError(interval)
            if key in values:
                raise StudyError(f"duplicate Binance {interval} key: {key}")
            values[key] = value
    return values


def _parse_fred() -> dict[date, float]:
    path = RAW_DIR / "fred" / "SP500_2017-08-17_2026-06-29.csv"
    if not path.exists():
        raise StudyError("missing FRED CSV")
    values: dict[date, float] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None or len(reader.fieldnames) < 2:
            raise StudyError("malformed FRED header")
        date_field = reader.fieldnames[0]
        value_field = "SP500" if "SP500" in reader.fieldnames else reader.fieldnames[1]
        for row in reader:
            raw_date = (row.get(date_field) or "").strip()
            raw_value = (row.get(value_field) or "").strip()
            if not raw_date:
                continue
            current = date.fromisoformat(raw_date)
            if raw_value in {"", "."}:
                continue
            value = float(raw_value)
            if not math.isfinite(value) or value <= 0:
                raise StudyError(f"invalid FRED SP500 value on {current}")
            if current in values:
                raise StudyError(f"duplicate FRED date: {current}")
            values[current] = value
    return values


@dataclass(frozen=True)
class MarketData:
    stock_dates: tuple[date, ...]
    btc_daily_closes: np.ndarray
    sp500_closes: np.ndarray
    evaluation_dates: tuple[date, ...]
    base_execution_prices: np.ndarray
    stress_execution_prices: np.ndarray
    source_identity_digest: str


def _validate_daily_continuity(daily: dict[date, float]) -> None:
    cursor = FIRST_DAILY_DATE
    while cursor <= LAST_DAILY_DATE:
        if cursor not in daily:
            raise StudyError(f"missing Binance daily bar: {cursor}")
        cursor += timedelta(days=1)


def _market_data() -> MarketData:
    if not FETCH_MANIFEST_PATH.exists():
        raise StudyError("fetch_manifest.json is missing; run fetch first")
    fetch_manifest = read_json(FETCH_MANIFEST_PATH)
    daily = _parse_binance("1d", DAILY_MONTHS)
    hourly = _parse_binance("1h", HOURLY_MONTHS)
    fred = _parse_fred()
    _validate_daily_continuity(daily)

    stock_dates = tuple(sorted(day for day in fred if FIRST_DAILY_DATE <= day < EVALUATION_END_EXCLUSIVE))
    if not stock_dates or stock_dates[0] != FIRST_DAILY_DATE:
        raise StudyError("FRED effective coverage does not begin on frozen start date")
    if stock_dates[-1] != date(2026, 6, 29):
        raise StudyError("FRED effective coverage does not end on frozen final market date")
    if any(day not in daily for day in stock_dates):
        missing = next(day for day in stock_dates if day not in daily)
        raise StudyError(f"missing matched Binance daily close on {missing}")

    evaluation_dates = tuple(
        day for day in stock_dates if EVALUATION_START <= day < EVALUATION_END_EXCLUSIVE
    )
    if not evaluation_dates or evaluation_dates[0] != EVALUATION_START:
        raise StudyError("evaluation start is not an effective matched stock date")
    if evaluation_dates[-1] != date(2026, 6, 29):
        raise StudyError("evaluation final matched stock date is not 2026-06-29")
    if EARLY_END_EXCLUSIVE not in evaluation_dates:
        raise StudyError("fixed late-segment start is not an effective stock date")

    base_prices: list[float] = []
    stress_prices: list[float] = []
    for day in evaluation_dates:
        next_day = day + timedelta(days=1)
        base_time = datetime.combine(next_day, dt_time(1, 0), tzinfo=UTC)
        stress_time = datetime.combine(next_day, dt_time(2, 0), tzinfo=UTC)
        if base_time not in hourly:
            raise StudyError(f"missing required base execution bar: {base_time.isoformat()}")
        if stress_time not in hourly:
            raise StudyError(f"missing required stress execution bar: {stress_time.isoformat()}")
        base_prices.append(hourly[base_time])
        stress_prices.append(hourly[stress_time])

    btc_closes = np.asarray([daily[day] for day in stock_dates], dtype=np.float64)
    sp_closes = np.asarray([fred[day] for day in stock_dates], dtype=np.float64)
    if not np.all(np.isfinite(btc_closes)) or not np.all(np.isfinite(sp_closes)):
        raise StudyError("non-finite matched close array")
    if len(stock_dates) < MIN_TRAINING_OBSERVATIONS + len(evaluation_dates):
        raise StudyError("unexpectedly short matched history")

    return MarketData(
        stock_dates=stock_dates,
        btc_daily_closes=btc_closes,
        sp500_closes=sp_closes,
        evaluation_dates=evaluation_dates,
        base_execution_prices=np.asarray(base_prices, dtype=np.float64),
        stress_execution_prices=np.asarray(stress_prices, dtype=np.float64),
        source_identity_digest=str(fetch_manifest["object_identity_digest"]),
    )


def command_preflight() -> None:
    try:
        market = _market_data()
        payload = {
            "schema_version": 1,
            "status": "PASS",
            "source_identity_digest": market.source_identity_digest,
            "package_versions": {
                "python": sys.version.split()[0],
                "numpy": np.__version__,
                "scipy": scipy.__version__,
            },
            "coverage": {
                "matched_stock_first": market.stock_dates[0].isoformat(),
                "matched_stock_last": market.stock_dates[-1].isoformat(),
                "matched_stock_count": len(market.stock_dates),
                "evaluation_first": market.evaluation_dates[0].isoformat(),
                "evaluation_last": market.evaluation_dates[-1].isoformat(),
                "evaluation_count": len(market.evaluation_dates),
                "daily_required_first": FIRST_DAILY_DATE.isoformat(),
                "daily_required_last": LAST_DAILY_DATE.isoformat(),
                "base_execution_count": len(market.base_execution_prices),
                "stress_execution_count": len(market.stress_execution_prices),
            },
            "quality": {
                "fred_unique_positive_effective_closes": True,
                "binance_daily_contiguous_unique_valid_ohlc": True,
                "required_hourly_execution_bars_unique_valid_ohlc": True,
                "official_binance_checksums_reverified": True,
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

    fetch_manifest = read_json(FETCH_MANIFEST_PATH)
    source_manifest = {
        "schema_version": 1,
        "source_identity_digest": market.source_identity_digest,
        "fetch_manifest_sha256": sha256_file(FETCH_MANIFEST_PATH),
        "objects": [
            {
                "path": row["path"],
                "sha256": row["sha256"],
                "size": row["size"],
                "url": row["url"],
            }
            for row in fetch_manifest["objects"]
        ],
        "raw_values_committed": False,
        "fred_copyrighted_values_location": "external research-data only",
    }
    write_json(STUDY_DIR / "source_manifest.json", source_manifest)
    write_json(STUDY_DIR / "preflight.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def _pair_to_unconstrained(first: float, second: float) -> tuple[float, float]:
    residual = 0.999 - first - second
    if first <= 0 or second <= 0 or residual <= 0:
        raise StudyError(f"invalid pair start: {(first, second)}")
    return math.log(first / residual), math.log(second / residual)


def _unconstrained_to_pair(first: float, second: float) -> tuple[float, float]:
    exp_first = math.exp(first)
    exp_second = math.exp(second)
    denominator = 1.0 + exp_first + exp_second
    return 0.999 * exp_first / denominator, 0.999 * exp_second / denominator


def _garch_variance(
    residuals: np.ndarray,
    omega: float,
    alpha: float,
    beta: float,
) -> np.ndarray:
    count = residuals.size
    if count < 2:
        raise StudyError("GARCH requires at least two observations")
    initial = float(np.mean(residuals * residuals))
    if not math.isfinite(initial) or initial <= 0:
        raise StudyError("invalid GARCH initial variance")
    variance = np.empty(count, dtype=np.float64)
    variance[0] = initial
    inputs = omega + alpha * residuals[:-1] * residuals[:-1]
    variance[1:] = lfilter([1.0], [1.0, -beta], inputs, zi=[beta * initial])[0]
    return variance


def _garch_objective(parameters: np.ndarray, returns: np.ndarray) -> float:
    mean = float(parameters[0])
    omega = math.exp(float(parameters[1]))
    alpha, beta = _unconstrained_to_pair(float(parameters[2]), float(parameters[3]))
    residuals = returns - mean
    variance = _garch_variance(residuals, omega, alpha, beta)
    if np.any(~np.isfinite(variance)) or np.any(variance <= 0):
        return float("inf")
    values = np.log(2.0 * math.pi) + np.log(variance) + residuals * residuals / variance
    result = 0.5 * float(np.sum(values))
    return result if math.isfinite(result) else float("inf")


def _garch_start(returns: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    variance = max(float(np.var(returns)), 1e-8)
    omega = max(variance * (1.0 - alpha - beta), 1e-8)
    first, second = _pair_to_unconstrained(alpha, beta)
    return np.asarray([float(np.mean(returns)), math.log(omega), first, second])


def _run_minimizations(
    objective: Any,
    starts: list[np.ndarray],
    bounds: tuple[tuple[float, float], ...],
    args: tuple[Any, ...],
) -> tuple[Any, int, list[dict[str, Any]]]:
    candidates: list[tuple[int, Any]] = []
    attempts: list[dict[str, Any]] = []
    for index, start in enumerate(starts):
        result = minimize(
            objective,
            start,
            args=args,
            method="L-BFGS-B",
            bounds=bounds,
            options=OPTIMIZER_OPTIONS,
        )
        attempt = {
            "index": index,
            "success": bool(result.success),
            "objective": float(result.fun) if math.isfinite(float(result.fun)) else None,
            "status": int(result.status),
            "iterations": int(result.nit),
        }
        attempts.append(attempt)
        if result.success and math.isfinite(float(result.fun)) and np.all(np.isfinite(result.x)):
            candidates.append((index, result))
    if not candidates:
        raise StudyError(f"all deterministic optimizer starts failed: {attempts}")
    selected_index, selected = min(candidates, key=lambda item: (float(item[1].fun), item[0]))
    return selected, selected_index, attempts


@dataclass
class GarchFit:
    unconstrained: np.ndarray
    standardized_residuals: np.ndarray
    mean: float
    omega: float
    alpha: float
    beta: float
    objective: float
    selected_start: int
    attempts: list[dict[str, Any]]


def fit_garch(returns: np.ndarray, warm: np.ndarray | None) -> GarchFit:
    if warm is None:
        starts = [_garch_start(returns, alpha, beta) for alpha, beta in GARCH_FIXED_STARTS]
    else:
        starts = [np.asarray(warm, dtype=np.float64), _garch_start(returns, 0.05, 0.90)]
    result, selected_start, attempts = _run_minimizations(
        _garch_objective,
        starts,
        OPTIMIZER_BOUNDS,
        (returns,),
    )
    mean = float(result.x[0])
    omega = math.exp(float(result.x[1]))
    alpha, beta = _unconstrained_to_pair(float(result.x[2]), float(result.x[3]))
    residuals = returns - mean
    variance = _garch_variance(residuals, omega, alpha, beta)
    standardized = residuals / np.sqrt(variance)
    if np.any(~np.isfinite(standardized)):
        raise StudyError("non-finite standardized GARCH residual")
    return GarchFit(
        unconstrained=np.asarray(result.x, dtype=np.float64),
        standardized_residuals=standardized,
        mean=mean,
        omega=omega,
        alpha=alpha,
        beta=beta,
        objective=float(result.fun),
        selected_start=selected_start,
        attempts=attempts,
    )


def _dcc_path(z: np.ndarray, first: float, second: float) -> np.ndarray:
    qbar = (z.T @ z) / z.shape[0]
    if np.any(~np.isfinite(qbar)):
        raise StudyError("non-finite DCC Qbar")
    if float(np.linalg.det(qbar)) <= 1e-12 or np.any(np.diag(qbar) <= 0):
        raise StudyError("DCC Qbar is not positive definite")
    count = z.shape[0]
    q11 = np.empty(count, dtype=np.float64)
    q22 = np.empty(count, dtype=np.float64)
    q12 = np.empty(count, dtype=np.float64)
    q11[0], q22[0], q12[0] = qbar[0, 0], qbar[1, 1], qbar[0, 1]
    constant = 1.0 - first - second
    q11[1:] = lfilter(
        [1.0],
        [1.0, -second],
        constant * qbar[0, 0] + first * z[:-1, 0] * z[:-1, 0],
        zi=[second * qbar[0, 0]],
    )[0]
    q22[1:] = lfilter(
        [1.0],
        [1.0, -second],
        constant * qbar[1, 1] + first * z[:-1, 1] * z[:-1, 1],
        zi=[second * qbar[1, 1]],
    )[0]
    q12[1:] = lfilter(
        [1.0],
        [1.0, -second],
        constant * qbar[0, 1] + first * z[:-1, 0] * z[:-1, 1],
        zi=[second * qbar[0, 1]],
    )[0]
    denominator = np.sqrt(q11 * q22)
    rho = q12 / denominator
    if np.any(~np.isfinite(rho)) or np.any(np.abs(rho) >= 1.0):
        raise StudyError("invalid DCC conditional correlation path")
    return rho


def _dcc_objective(parameters: np.ndarray, z: np.ndarray) -> float:
    first, second = _unconstrained_to_pair(float(parameters[0]), float(parameters[1]))
    rho = _dcc_path(z, first, second)
    determinant = 1.0 - rho * rho
    quadratic = (
        z[:, 0] * z[:, 0]
        - 2.0 * rho * z[:, 0] * z[:, 1]
        + z[:, 1] * z[:, 1]
    ) / determinant
    marginal = z[:, 0] * z[:, 0] + z[:, 1] * z[:, 1]
    result = 0.5 * float(np.sum(np.log(determinant) + quadratic - marginal))
    return result if math.isfinite(result) else float("inf")


@dataclass
class DccFit:
    unconstrained: np.ndarray
    rho: np.ndarray
    first: float
    second: float
    objective: float
    selected_start: int
    attempts: list[dict[str, Any]]


def fit_dcc(z: np.ndarray, warm: np.ndarray | None) -> DccFit:
    if warm is None:
        starts = [
            np.asarray(_pair_to_unconstrained(first, second), dtype=np.float64)
            for first, second in DCC_FIXED_STARTS
        ]
    else:
        starts = [
            np.asarray(warm, dtype=np.float64),
            np.asarray(_pair_to_unconstrained(0.02, 0.95), dtype=np.float64),
        ]
    result, selected_start, attempts = _run_minimizations(
        _dcc_objective,
        starts,
        DCC_BOUNDS,
        (z,),
    )
    first, second = _unconstrained_to_pair(float(result.x[0]), float(result.x[1]))
    rho = _dcc_path(z, first, second)
    return DccFit(
        unconstrained=np.asarray(result.x, dtype=np.float64),
        rho=rho,
        first=first,
        second=second,
        objective=float(result.fun),
        selected_start=selected_start,
        attempts=attempts,
    )


def maximum_drawdown(values: np.ndarray) -> float:
    peaks = np.maximum.accumulate(values)
    return float(np.min(values / peaks - 1.0))


def _simulate(
    stock_dates: tuple[date, ...],
    signals: tuple[bool, ...],
    prices: np.ndarray,
    cost: float,
) -> dict[str, Any]:
    if len(stock_dates) != len(prices) or len(signals) != len(stock_dates) - 1:
        raise StudyError("simulation dimensions do not match frozen action/mark convention")
    cash = 1.0
    btc = 0.0
    long_state = False
    transitions = 0
    wealth: list[float] = []
    for index, price in enumerate(prices):
        if index < len(signals):
            target = signals[index]
            if target != long_state:
                if target:
                    btc = cash / (float(price) * (1.0 + cost))
                    cash = 0.0
                else:
                    cash = btc * float(price) * (1.0 - cost)
                    btc = 0.0
                long_state = target
                transitions += 1
        wealth.append(cash + btc * float(price))

    bh_btc = 1.0 / (float(prices[0]) * (1.0 + cost))
    bh_wealth = prices * bh_btc
    strategy_values = np.asarray(wealth, dtype=np.float64)
    elapsed_days = max((stock_dates[-1] - stock_dates[0]).days, 1)
    strategy_terminal = float(strategy_values[-1])
    bh_terminal = float(bh_wealth[-1])
    strategy_mdd = maximum_drawdown(
        np.concatenate((np.asarray([1.0]), strategy_values))
    )
    bh_mdd = maximum_drawdown(np.concatenate((np.asarray([1.0]), bh_wealth)))
    return {
        "stock_date_first": stock_dates[0].isoformat(),
        "stock_date_last": stock_dates[-1].isoformat(),
        "observations": len(stock_dates),
        "strategy_terminal": strategy_terminal,
        "bh_terminal": bh_terminal,
        "relative_to_bh": strategy_terminal / bh_terminal - 1.0,
        "strategy_maximum_drawdown": strategy_mdd,
        "bh_maximum_drawdown": bh_mdd,
        "mdd_improvement": strategy_mdd - bh_mdd,
        "transitions": transitions,
        "transition_rate_per_year": transitions / elapsed_days * 365.25,
        "terminal_state": "BTC" if long_state else "CASH",
    }


def _slice_simulation(
    evaluation_dates: tuple[date, ...],
    signals_by_date: dict[date, bool],
    prices_by_date: dict[date, float],
    start: date,
    end_exclusive: date,
    cost: float,
) -> dict[str, Any]:
    dates = tuple(day for day in evaluation_dates if start <= day < end_exclusive)
    if len(dates) < 2:
        raise StudyError("fixed evaluation slice has fewer than two observations")
    signals = tuple(signals_by_date[day] for day in dates[:-1])
    prices = np.asarray([prices_by_date[day] for day in dates], dtype=np.float64)
    return _simulate(dates, signals, prices, cost)


def _compute_analysis(market: MarketData) -> dict[str, Any]:
    btc_returns = np.diff(np.log(market.btc_daily_closes)) * 100.0
    sp_returns = np.diff(np.log(market.sp500_closes)) * 100.0
    return_dates = market.stock_dates[1:]
    index_by_date = {day: index for index, day in enumerate(return_dates)}
    signal_dates = market.evaluation_dates[:-1]

    warm_btc: np.ndarray | None = None
    warm_sp: np.ndarray | None = None
    warm_dcc: np.ndarray | None = None
    signals: list[bool] = []
    diagnostics: list[dict[str, Any]] = []

    for day in signal_dates:
        end = index_by_date[day] + 1
        if end < MIN_TRAINING_OBSERVATIONS:
            raise StudyError(f"insufficient expanding training observations on {day}")
        btc_fit = fit_garch(btc_returns[:end], warm_btc)
        sp_fit = fit_garch(sp_returns[:end], warm_sp)
        z = np.column_stack(
            (btc_fit.standardized_residuals, sp_fit.standardized_residuals)
        )
        dcc_fit = fit_dcc(z, warm_dcc)
        if dcc_fit.rho.size < 2:
            raise StudyError(f"short DCC path on {day}")
        previous = float(dcc_fit.rho[-2])
        current = float(dcc_fit.rho[-1])
        target_long = current < previous
        signals.append(target_long)
        diagnostics.append(
            {
                "stock_date": day.isoformat(),
                "training_observations": end,
                "rho_previous": previous,
                "rho_current": current,
                "rho_change": current - previous,
                "target": "BTC" if target_long else "CASH",
                "btc_garch": {
                    "mean": btc_fit.mean,
                    "omega": btc_fit.omega,
                    "alpha": btc_fit.alpha,
                    "beta": btc_fit.beta,
                    "objective": btc_fit.objective,
                    "selected_start": btc_fit.selected_start,
                },
                "sp500_garch": {
                    "mean": sp_fit.mean,
                    "omega": sp_fit.omega,
                    "alpha": sp_fit.alpha,
                    "beta": sp_fit.beta,
                    "objective": sp_fit.objective,
                    "selected_start": sp_fit.selected_start,
                },
                "dcc": {
                    "a": dcc_fit.first,
                    "b": dcc_fit.second,
                    "objective": dcc_fit.objective,
                    "selected_start": dcc_fit.selected_start,
                },
            }
        )
        warm_btc = btc_fit.unconstrained
        warm_sp = sp_fit.unconstrained
        warm_dcc = dcc_fit.unconstrained

    signal_tuple = tuple(signals)
    signals_by_date = dict(zip(signal_dates, signal_tuple, strict=True))
    base_prices_by_date = dict(
        zip(market.evaluation_dates, market.base_execution_prices, strict=True)
    )
    stress_prices_by_date = dict(
        zip(market.evaluation_dates, market.stress_execution_prices, strict=True)
    )

    scenarios: dict[str, Any] = {}
    for name, cost, prices, price_map in (
        ("base", 0.002, market.base_execution_prices, base_prices_by_date),
        ("stress", 0.005, market.stress_execution_prices, stress_prices_by_date),
    ):
        full = _simulate(market.evaluation_dates, signal_tuple, prices, cost)
        early = _slice_simulation(
            market.evaluation_dates,
            signals_by_date,
            price_map,
            EVALUATION_START,
            EARLY_END_EXCLUSIVE,
            cost,
        )
        late = _slice_simulation(
            market.evaluation_dates,
            signals_by_date,
            price_map,
            EARLY_END_EXCLUSIVE,
            EVALUATION_END_EXCLUSIVE,
            cost,
        )
        scenarios[name] = {"full": full, "early": early, "late": late}

    core = {
        "schema_version": 1,
        "candidate_family_id": "BTC_SP500_DCC_CORRELATION_CHANGE_LONG_CASH_2026",
        "source_identity_digest": market.source_identity_digest,
        "runtime": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "numerical_threads": {
                name: os.environ.get(name)
                for name in (
                    "OPENBLAS_NUM_THREADS",
                    "OMP_NUM_THREADS",
                    "MKL_NUM_THREADS",
                    "NUMEXPR_NUM_THREADS",
                )
            },
        },
        "evaluation": {
            "stock_date_first": market.evaluation_dates[0].isoformat(),
            "stock_date_last": market.evaluation_dates[-1].isoformat(),
            "stock_date_count": len(market.evaluation_dates),
            "signal_count": len(signal_tuple),
            "long_signal_count": sum(signal_tuple),
            "cash_signal_count": len(signal_tuple) - sum(signal_tuple),
        },
        "scenarios": scenarios,
        "fit_diagnostics": diagnostics,
    }
    digest = sha256_bytes(canonical_bytes(core))
    return {"canonical_digest": digest, "core": core}


def _seal_payload() -> dict[str, Any]:
    hashes = {name: sha256_file(STUDY_DIR / name) for name in SEMANTIC_FILES}
    return {
        "schema_version": 1,
        "sealed_at_utc": utc_now_text(),
        "semantic_files": hashes,
        "semantic_digest": sha256_bytes(canonical_bytes(hashes)),
        "status": "SEALED_BEFORE_MARKET_SIGNAL_OR_RETURN_REPLAY",
    }


def command_seal() -> None:
    for name in SEMANTIC_FILES:
        if not (STUDY_DIR / name).exists():
            raise StudyError(f"semantic file missing: {name}")
    for name in GENERATED_FILES[1:]:
        if (STUDY_DIR / name).exists():
            raise StudyError(f"refuse to seal after generated outcome-side file exists: {name}")
    payload = _seal_payload()
    write_json(STUDY_DIR / "seal.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def verify_seal() -> dict[str, Any]:
    path = STUDY_DIR / "seal.json"
    if not path.exists():
        raise StudyError("seal.json is missing")
    sealed = read_json(path)
    current_hashes = {name: sha256_file(STUDY_DIR / name) for name in SEMANTIC_FILES}
    if sealed.get("semantic_files") != current_hashes:
        raise StudyError("semantic files no longer match the frozen seal")
    if sealed.get("semantic_digest") != sha256_bytes(canonical_bytes(current_hashes)):
        raise StudyError("seal semantic digest mismatch")
    return sealed


def _require_preflight() -> dict[str, Any]:
    path = STUDY_DIR / "preflight.json"
    if not path.exists():
        raise StudyError("preflight.json is missing")
    payload = read_json(path)
    if payload.get("status") != "PASS":
        raise StudyError("source/data preflight did not pass")
    return payload


def command_analyze() -> None:
    seal = verify_seal()
    preflight = _require_preflight()
    market = _market_data()
    if preflight["source_identity_digest"] != market.source_identity_digest:
        raise StudyError("preflight source identity no longer matches raw data")
    result = _compute_analysis(market)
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
    analysis_path = STUDY_DIR / "analysis.json"
    if not analysis_path.exists():
        raise StudyError("analysis.json is missing")
    analysis = read_json(analysis_path)
    market = _market_data()
    replayed = _compute_analysis(market)
    matches = (
        replayed["canonical_digest"] == analysis.get("canonical_digest")
        and replayed["core"] == analysis.get("core")
    )
    payload = {
        "schema_version": 1,
        "status": "PASS" if matches else "FAIL",
        "seal_semantic_digest": seal["semantic_digest"],
        "analysis_digest": analysis.get("canonical_digest"),
        "replay_digest": replayed["canonical_digest"],
        "exact_core_equality": matches,
    }
    write_json(STUDY_DIR / "replay.json", payload)
    if not matches:
        raise StudyError("independent replay does not exactly match analysis")
    print(json.dumps(payload, ensure_ascii=False))


def command_qualify() -> None:
    verify_seal()
    preflight = _require_preflight()
    analysis = read_json(STUDY_DIR / "analysis.json")
    replay = read_json(STUDY_DIR / "replay.json")
    if replay.get("status") != "PASS" or not replay.get("exact_core_equality"):
        raise StudyError("replay gate did not pass")
    scenarios = analysis["core"]["scenarios"]
    base = scenarios["base"]["full"]
    stress = scenarios["stress"]["full"]
    gates = {
        "source_data_optimizer_replay": preflight["status"] == "PASS",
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
        "failed_gates": [name for name, value in gates.items() if not value],
        "scope": (
            "historical post-publication pressure replay only; PASS would permit proposing "
            "separately authorized Demo/paper forward validation, never product or account action"
        ),
    }
    write_json(STUDY_DIR / "qualification.json", payload)
    print(json.dumps(payload, ensure_ascii=False))


def command_self_check() -> None:
    rng = np.random.default_rng(20260723)
    count = 700
    shocks = rng.multivariate_normal(
        mean=np.zeros(2),
        cov=np.asarray([[1.0, -0.20], [-0.20, 1.0]]),
        size=count,
    )
    synthetic = np.empty((count, 2), dtype=np.float64)
    for column in range(2):
        variance = 1.0
        previous = 0.0
        for index in range(count):
            variance = 0.05 + 0.05 * previous * previous + 0.90 * variance
            synthetic[index, column] = math.sqrt(variance) * shocks[index, column]
            previous = synthetic[index, column]

    first = fit_garch(synthetic[:, 0], None)
    second = fit_garch(synthetic[:, 1], None)
    z = np.column_stack((first.standardized_residuals, second.standardized_residuals))
    dcc = fit_dcc(z, None)
    if not np.all(np.isfinite(dcc.rho)) or dcc.rho.size != count:
        raise StudyError("synthetic DCC self-check failed")

    dates = (date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 4))
    ledger = _simulate(
        dates,
        (True, False),
        np.asarray([100.0, 110.0, 100.0]),
        0.01,
    )
    expected = (1.0 / (100.0 * 1.01)) * 110.0 * 0.99
    if not math.isclose(ledger["strategy_terminal"], expected, rel_tol=0, abs_tol=1e-15):
        raise StudyError("ledger cost/order self-check failed")

    repeated = fit_dcc(z, None)
    if not np.array_equal(dcc.rho, repeated.rho):
        raise StudyError("deterministic DCC replay self-check failed")
    print(
        json.dumps(
            {
                "status": "PASS",
                "synthetic_observations": count,
                "garch_success": True,
                "dcc_success": True,
                "deterministic_replay": True,
                "ledger_event_order": True,
                "numpy": np.__version__,
                "scipy": scipy.__version__,
            },
            ensure_ascii=False,
        )
    )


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
