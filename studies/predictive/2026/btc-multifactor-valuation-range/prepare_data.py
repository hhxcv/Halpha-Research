from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import numpy as np
import pandas as pd
import requests


STUDY_ID = "btc-multifactor-valuation-range"
CACHE_VERSION = "2026-07-23-v3"
CUTOFF = pd.Timestamp("2026-07-21")
START = "2010-07-18"
STABLECOIN_START = "2014-10-06"
HORIZONS = (6, 12, 18)
STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"])
CACHE_DIR = DATA_ROOT / STUDY_ID / CACHE_VERSION
RAW_DIR = CACHE_DIR / "raw"
PROCESSED_DIR = CACHE_DIR / "processed"
PANEL_PATH = PROCESSED_DIR / "monthly_panel.csv"
SOURCE_MANIFEST_PATH = CACHE_DIR / "source-manifest.json"

CM_API = "https://community-api.coinmetrics.io/v4"
FED_DDP_OUTPUT = "https://www.federalreserve.gov/datadownload/Output.aspx"
H15_DAILY_TIPS_PACKAGE = "a5efc8cebeae2f178010054da08cb1f1"
H10_DAILY_INDEX_PACKAGE = "122e3bcb627e8e53f1bf72a1a09cfb81"
USER_AGENT = "Halpha-independent-research/1.0"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_url(base: str, params: dict[str, Any]) -> str:
    return f"{base}?{urlencode(params, doseq=True)}"


def fetch_once(
    url: str, destination: Path, known_record: dict[str, Any] | None
) -> dict[str, Any]:
    if destination.exists():
        payload = destination.read_bytes()
        if known_record is None:
            raise ValueError(
                f"Cached file has no provenance record; use a new cache version: {destination}"
            )
        if known_record.get("url") != url:
            raise ValueError(f"Cached URL identity mismatch for {destination}")
        if known_record.get("sha256") != sha256_bytes(payload):
            raise ValueError(f"Cached SHA-256 mismatch for {destination}")
        return {
            "url": url,
            "path": str(destination),
            "reused": True,
            "bytes": len(payload),
            "sha256": sha256_bytes(payload),
            "acquired_at_utc": known_record["acquired_at_utc"],
        }

    response = None
    last_error: requests.RequestException | None = None
    for attempt in range(4):
        try:
            response = requests.get(
                url,
                timeout=(20, 90),
                headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"},
            )
            response.raise_for_status()
            break
        except requests.RequestException as error:
            last_error = error
            if attempt == 3:
                raise
            time.sleep(2**attempt)
    if response is None:
        raise RuntimeError(f"No response for {url}") from last_error
    payload = response.content
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload)
    return {
        "url": url,
        "path": str(destination),
        "reused": False,
        "bytes": len(payload),
        "sha256": sha256_bytes(payload),
        "http_status": response.status_code,
        "content_type": response.headers.get("Content-Type"),
        "acquired_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def source_requests() -> list[tuple[str, str]]:
    btc_params = {
        "assets": "btc",
        "metrics": "PriceUSD,CapMVRVCur,CapMrktCurUSD,HashRate",
        "frequency": "1d",
        "start_time": START,
        "end_time": CUTOFF.strftime("%Y-%m-%d"),
        "page_size": 10000,
        "paging_from": "start",
    }
    stable_params = {
        "assets": "usdt,usdc",
        "metrics": "CapMrktCurUSD",
        "frequency": "1d",
        "start_time": STABLECOIN_START,
        "end_time": CUTOFF.strftime("%Y-%m-%d"),
        "page_size": 10000,
        "paging_from": "start",
    }
    catalog_btc_params = {"assets": "btc", "page_size": 10000}
    catalog_stable_params = {"assets": "usdt,usdc", "page_size": 10000}
    return [
        (
            canonical_url(f"{CM_API}/timeseries/asset-metrics", btc_params),
            "coinmetrics-btc.json",
        ),
        (
            canonical_url(f"{CM_API}/timeseries/asset-metrics", stable_params),
            "coinmetrics-stablecoins.json",
        ),
        (
            canonical_url(f"{CM_API}/catalog-v2/asset-metrics", catalog_btc_params),
            "coinmetrics-btc-catalog.json",
        ),
        (
            canonical_url(
                f"{CM_API}/catalog-v2/asset-metrics", catalog_stable_params
            ),
            "coinmetrics-stablecoin-catalog.json",
        ),
        (
            canonical_url(
                FED_DDP_OUTPUT,
                {
                    "rel": "H15",
                    "series": H15_DAILY_TIPS_PACKAGE,
                    "lastobs": "",
                    "from": "",
                    "to": "",
                    "filetype": "csv",
                    "label": "include",
                    "layout": "seriescolumn",
                },
            ),
            "frb-h15-daily.csv",
        ),
        (
            canonical_url(
                FED_DDP_OUTPUT,
                {
                    "rel": "H10",
                    "series": H10_DAILY_INDEX_PACKAGE,
                    "lastobs": "",
                    "from": "",
                    "to": "",
                    "filetype": "csv",
                    "label": "include",
                    "layout": "seriescolumn",
                    "type": "package",
                },
            ),
            "frb-h10-daily.csv",
        ),
    ]


def fetch_sources() -> list[dict[str, Any]]:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if SOURCE_MANIFEST_PATH.exists():
        source_manifest = json.loads(SOURCE_MANIFEST_PATH.read_text(encoding="utf-8"))
        known_by_filename = {
            item["filename"]: item for item in source_manifest.get("files", [])
        }
    else:
        known_by_filename = {}
    records = []
    for url, filename in source_requests():
        record = fetch_once(url, RAW_DIR / filename, known_by_filename.get(filename))
        records.append(record)
        known_by_filename[filename] = {
            "filename": filename,
            "url": url,
            "bytes": record["bytes"],
            "sha256": record["sha256"],
            "acquired_at_utc": record["acquired_at_utc"],
        }
        SOURCE_MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
        SOURCE_MANIFEST_PATH.write_text(
            json.dumps(
                {
                    "study_id": STUDY_ID,
                    "cache_version": CACHE_VERSION,
                    "files": sorted(
                        known_by_filename.values(), key=lambda item: item["filename"]
                    ),
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
    return records


def read_cm(path: Path, required: tuple[str, ...]) -> pd.DataFrame:
    document = json.loads(path.read_text(encoding="utf-8"))
    if document.get("next_page_url") or document.get("next_page_token"):
        raise ValueError(f"Unexpected pagination for fixed page_size: {path}")
    rows = document.get("data")
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"No Coin Metrics rows in {path}")
    frame = pd.DataFrame(rows)
    absent = sorted(set(required) - set(frame.columns))
    if absent:
        raise ValueError(f"Missing fields {absent} in {path}")
    frame["date"] = pd.to_datetime(frame["time"], utc=True).dt.tz_localize(None).dt.normalize()
    for column in required:
        if column not in {"asset", "time", "date"}:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
            values = frame[column].to_numpy(dtype=float)
            if not np.isfinite(values).all():
                raise ValueError(f"Non-finite required Coin Metrics field {column} in {path}")
    return frame.sort_values(["asset", "date"]).reset_index(drop=True)


def validate_cm_catalog(
    path: Path, requirements: dict[str, tuple[str, ...]]
) -> dict[str, Any]:
    document = json.loads(path.read_text(encoding="utf-8"))
    rows = document.get("data")
    if not isinstance(rows, list):
        raise ValueError(f"Invalid Coin Metrics catalog: {path}")
    by_asset = {row.get("asset"): row for row in rows}
    coverage: dict[str, Any] = {}
    for asset, metrics in requirements.items():
        if asset not in by_asset:
            raise ValueError(f"Catalog {path} has no asset {asset}")
        metric_rows = {
            item.get("metric"): item for item in by_asset[asset].get("metrics", [])
        }
        coverage[asset] = {}
        for metric in metrics:
            if metric not in metric_rows:
                raise ValueError(f"Catalog {path} has no {asset}/{metric}")
            daily = [
                item
                for item in metric_rows[metric].get("frequencies", [])
                if item.get("frequency") == "1d" and item.get("community") is True
            ]
            if len(daily) != 1:
                raise ValueError(
                    f"Catalog {path} has no unique community 1d row for {asset}/{metric}"
                )
            max_time = pd.Timestamp(daily[0]["max_time"]).tz_localize(None).normalize()
            if max_time < CUTOFF:
                raise ValueError(
                    f"Catalog coverage ends before cutoff for {asset}/{metric}: {max_time}"
                )
            coverage[asset][metric] = {
                "min_time": daily[0]["min_time"],
                "max_time": daily[0]["max_time"],
                "community": True,
            }
    return coverage


def validate_unique_daily(frame: pd.DataFrame, name: str) -> None:
    duplicate_count = int(frame.duplicated(["asset", "date"]).sum())
    if duplicate_count:
        raise ValueError(f"{name} contains {duplicate_count} duplicate asset-days")
    if not frame["date"].is_monotonic_increasing and frame["asset"].nunique() == 1:
        raise ValueError(f"{name} is not date sorted")


def read_fed_ddp(path: Path, series_id: str) -> pd.Series:
    # DDP CSV files contain five metadata rows followed by the actual header.
    frame = pd.read_csv(path, skiprows=5, dtype=str)
    if "Time Period" not in frame or series_id not in frame:
        raise ValueError(
            f"Unexpected Federal Reserve DDP columns for {series_id}: {list(frame.columns)}"
        )
    frame["date"] = pd.to_datetime(frame["Time Period"], errors="raise")
    frame[series_id] = pd.to_numeric(
        frame[series_id].replace({"ND": np.nan, "NA": np.nan, "": np.nan}),
        errors="raise",
    )
    series = frame.set_index("date")[series_id].sort_index()
    if series.index.has_duplicates:
        raise ValueError(f"Duplicate Federal Reserve DDP dates for {series_id}")
    if series.dropna().empty:
        raise ValueError(f"No Federal Reserve DDP observations for {series_id}")
    if not np.isfinite(series.dropna().to_numpy(dtype=float)).all():
        raise ValueError(f"Non-finite Federal Reserve DDP values for {series_id}")
    return series


def daily_asof_series(
    series: pd.Series,
    index: pd.DatetimeIndex,
    availability_lag_days: int,
    maximum_age_days: int,
) -> pd.Series:
    effective = series.dropna().rename("value").reset_index()
    effective["available_date"] = effective["date"] + pd.Timedelta(
        days=availability_lag_days
    )
    effective["available_date"] = effective["available_date"].astype("datetime64[ns]")
    queries = pd.DataFrame(
        {"query_date": pd.DatetimeIndex(index).astype("datetime64[ns]")}
    )
    aligned = pd.merge_asof(
        queries.sort_values("query_date"),
        effective[["available_date", "value"]].sort_values("available_date"),
        left_on="query_date",
        right_on="available_date",
        direction="backward",
        tolerance=pd.Timedelta(days=maximum_age_days),
    )
    return pd.Series(aligned["value"].to_numpy(), index=index)


def forecast_origin_rows(frame: pd.DataFrame) -> pd.DataFrame:
    indexed = frame.set_index("date").sort_index()
    monthly = indexed.groupby(indexed.index.to_period("M")).tail(1).copy()
    monthly = monthly[monthly.index.day == monthly.index.days_in_month].copy()
    monthly["origin_kind"] = "month_end"
    if CUTOFF not in monthly.index:
        cutoff_snapshot = indexed.loc[[CUTOFF]].copy()
        cutoff_snapshot["origin_kind"] = "cutoff_snapshot"
        monthly = pd.concat([monthly, cutoff_snapshot]).sort_index()
    monthly.index.name = "origin_date"
    monthly["forecast_available_date"] = monthly.index + pd.Timedelta(days=1)
    monthly["target_start_date"] = monthly.index + pd.Timedelta(days=1)
    return monthly


def build_panel() -> tuple[pd.DataFrame, dict[str, Any]]:
    btc_catalog = validate_cm_catalog(
        RAW_DIR / "coinmetrics-btc-catalog.json",
        {
            "btc": (
                "PriceUSD",
                "CapMVRVCur",
                "CapMrktCurUSD",
                "HashRate",
            )
        },
    )
    stablecoin_catalog = validate_cm_catalog(
        RAW_DIR / "coinmetrics-stablecoin-catalog.json",
        {"usdt": ("CapMrktCurUSD",), "usdc": ("CapMrktCurUSD",)},
    )
    btc = read_cm(
        RAW_DIR / "coinmetrics-btc.json",
        ("asset", "time", "PriceUSD", "CapMVRVCur", "CapMrktCurUSD", "HashRate"),
    )
    validate_unique_daily(btc, "btc")
    if set(btc["asset"]) != {"btc"}:
        raise ValueError("BTC response contains unexpected assets")
    if btc["date"].min() != pd.Timestamp(START) or btc["date"].max() != CUTOFF:
        raise ValueError(
            f"Unexpected BTC bounds: {btc['date'].min()} to {btc['date'].max()}"
        )

    expected_days = pd.date_range(btc["date"].min(), btc["date"].max(), freq="D")
    missing_btc_days = expected_days.difference(pd.DatetimeIndex(btc["date"]))
    if len(missing_btc_days):
        raise ValueError(f"BTC series has {len(missing_btc_days)} missing calendar days")
    required_btc = btc[["PriceUSD", "CapMVRVCur", "CapMrktCurUSD", "HashRate"]]
    if not np.isfinite(required_btc.to_numpy(dtype=float)).all():
        raise ValueError("BTC source contains missing or non-finite required values")
    if (required_btc <= 0).any().any():
        raise ValueError("BTC source contains non-positive required values")

    btc = btc.set_index("date").sort_index()
    btc["price"] = btc["PriceUSD"]
    btc["mvrv"] = btc["CapMVRVCur"]
    btc["realized_price"] = btc["price"] / btc["mvrv"]
    implied_cap = btc["CapMrktCurUSD"] / btc["mvrv"]
    implied_supply = btc["CapMrktCurUSD"] / btc["price"]
    reconstructed_realized_price = implied_cap / implied_supply
    max_identity_error = float(
        np.max(np.abs(reconstructed_realized_price / btc["realized_price"] - 1.0))
    )
    if max_identity_error > 1e-10:
        raise ValueError(f"Realized-price identity error too large: {max_identity_error}")

    log_price = np.log(btc["price"])
    log_realized = np.log(btc["realized_price"])
    log_return = log_price.diff()
    hash_ma30 = btc["HashRate"].rolling(30, min_periods=25).mean()
    btc["log_mvrv"] = np.log(btc["mvrv"])
    btc["realized_price_growth_365d"] = log_realized - log_realized.shift(365)
    btc["price_momentum_365d"] = log_price - log_price.shift(365)
    btc["realized_volatility_90d"] = (
        log_return.rolling(90, min_periods=80).std(ddof=1) * np.sqrt(365.0)
    )
    btc["hashrate_growth_365d"] = np.log(hash_ma30) - np.log(hash_ma30.shift(365))

    fed_real = read_fed_ddp(RAW_DIR / "frb-h15-daily.csv", "RIFLGFCY10_XII_N.B")
    fed_usd = read_fed_ddp(RAW_DIR / "frb-h10-daily.csv", "JRXWTFB_N.B")
    # H.15 daily observations are conservatively delayed to the next UTC date.
    # H.10 daily observations are delayed by a full week because the release is weekly.
    # Maximum ages prevent silent indefinite forward filling during source outages.
    real_daily = daily_asof_series(
        fed_real,
        btc.index,
        availability_lag_days=1,
        maximum_age_days=10,
    )
    usd_daily = daily_asof_series(
        fed_usd,
        btc.index,
        availability_lag_days=7,
        maximum_age_days=14,
    )
    btc["real_yield_change_90d"] = real_daily - real_daily.shift(90)
    btc["broad_usd_change_90d"] = np.log(usd_daily) - np.log(usd_daily.shift(90))

    stable = read_cm(
        RAW_DIR / "coinmetrics-stablecoins.json",
        ("asset", "time", "CapMrktCurUSD"),
    )
    validate_unique_daily(stable, "stablecoins")
    if not set(stable["asset"]).issubset({"usdt", "usdc"}):
        raise ValueError("Stablecoin response contains unexpected assets")
    if not np.isfinite(stable["CapMrktCurUSD"].to_numpy(dtype=float)).all():
        raise ValueError("Stablecoin source contains missing or non-finite market caps")
    if (stable["CapMrktCurUSD"] <= 0).any():
        raise ValueError("Stablecoin source contains non-positive market caps")
    stable_wide = stable.pivot(index="date", columns="asset", values="CapMrktCurUSD")
    stable_wide = stable_wide.reindex(pd.date_range(stable_wide.index.min(), CUTOFF, freq="D"))
    stable_missing_after_start: dict[str, int] = {}
    for asset in ("usdt", "usdc"):
        if asset not in stable_wide:
            raise ValueError(f"Stablecoin response has no {asset}")
        first = stable_wide[asset].first_valid_index()
        missing_after = int(stable_wide.loc[first:, asset].isna().sum())
        stable_missing_after_start[asset] = missing_after
        stable_wide.loc[first:, asset] = stable_wide.loc[first:, asset].ffill(limit=2)
        if stable_wide.loc[first:, asset].isna().any():
            raise ValueError(f"{asset} has a stablecoin gap longer than two days")
    stable_total = stable_wide[["usdt", "usdc"]].sum(axis=1, min_count=1)
    stable_growth = np.log(stable_total) - np.log(stable_total.shift(365))
    btc["stablecoin_cap_growth_365d"] = stable_growth.reindex(btc.index)

    feature_columns = [
        "log_mvrv",
        "realized_price_growth_365d",
        "price_momentum_365d",
        "realized_volatility_90d",
        "hashrate_growth_365d",
        "real_yield_change_90d",
        "broad_usd_change_90d",
        "stablecoin_cap_growth_365d",
    ]
    monthly = forecast_origin_rows(
        btc.reset_index()[
            ["date", "price", "realized_price", "mvrv", *feature_columns]
        ]
    )
    monthly = monthly.rename(columns={"price": "origin_price"})

    for horizon in HORIZONS:
        low_values: list[float] = []
        high_values: list[float] = []
        label_ends: list[pd.Timestamp] = []
        for origin, row in monthly.iterrows():
            label_end = origin + pd.DateOffset(months=horizon)
            label_ends.append(label_end)
            if label_end > CUTOFF:
                low_values.append(np.nan)
                high_values.append(np.nan)
                continue
            future = btc.loc[(btc.index > origin) & (btc.index <= label_end), "price"]
            expected_observations = int((label_end - origin).days)
            if (
                future.empty
                or future.index.max() != label_end
                or len(future) != expected_observations
                or not np.isfinite(future.to_numpy(dtype=float)).all()
            ):
                raise ValueError(f"Incomplete {horizon}m label at {origin.date()}")
            returns = np.log(future / float(row["origin_price"]))
            low_values.append(float(min(0.0, returns.min())))
            high_values.append(float(max(0.0, returns.max())))
        monthly[f"label_end_{horizon}m"] = label_ends
        monthly[f"label_available_date_{horizon}m"] = [
            value + pd.Timedelta(days=1) for value in label_ends
        ]
        monthly[f"target_low_{horizon}m"] = low_values
        monthly[f"target_high_{horizon}m"] = high_values

    monthly = monthly.reset_index()
    if monthly["origin_date"].duplicated().any():
        raise ValueError("Duplicate monthly origins")
    finite_columns = [
        "origin_price",
        "realized_price",
        "mvrv",
        *feature_columns,
        *[
            f"target_{direction}_{horizon}m"
            for horizon in HORIZONS
            for direction in ("low", "high")
        ],
    ]
    for column in finite_columns:
        non_missing = monthly[column].dropna().to_numpy(dtype=float)
        if not np.isfinite(non_missing).all():
            raise ValueError(f"Monthly panel contains non-finite values in {column}")

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    monthly.to_csv(PANEL_PATH, index=False, date_format="%Y-%m-%d")

    core_features = feature_columns[:-1]
    audit = {
        "coinmetrics_catalog": {
            "btc": btc_catalog["btc"],
            "stablecoins": stablecoin_catalog,
        },
        "btc": {
            "rows": int(len(btc)),
            "min_date": btc.index.min().strftime("%Y-%m-%d"),
            "max_date": btc.index.max().strftime("%Y-%m-%d"),
            "missing_calendar_days": int(len(missing_btc_days)),
            "duplicate_asset_days": 0,
            "max_realized_price_identity_error": max_identity_error,
        },
        "federal_reserve_board": {
            "RIFLGFCY10_XII_N.B": {
                "rows": int(len(fed_real)),
                "non_null": int(fed_real.notna().sum()),
                "first_non_null": fed_real.first_valid_index().strftime("%Y-%m-%d"),
                "last_non_null": fed_real.last_valid_index().strftime("%Y-%m-%d"),
                "availability_lag_days": 1,
                "maximum_age_days": 10,
            },
            "JRXWTFB_N.B": {
                "rows": int(len(fed_usd)),
                "non_null": int(fed_usd.notna().sum()),
                "first_non_null": fed_usd.first_valid_index().strftime("%Y-%m-%d"),
                "last_non_null": fed_usd.last_valid_index().strftime("%Y-%m-%d"),
                "availability_lag_days": 7,
                "maximum_age_days": 14,
            },
        },
        "stablecoins": {
            "source_rows": int(len(stable)),
            "asset_rows": {
                asset: int((stable["asset"] == asset).sum()) for asset in ("usdt", "usdc")
            },
            "first_dates": {
                asset: stable.loc[stable["asset"] == asset, "date"].min().strftime("%Y-%m-%d")
                for asset in ("usdt", "usdc")
            },
            "missing_after_asset_start_before_short_fill": stable_missing_after_start,
        },
        "monthly_panel": {
            "rows": int(len(monthly)),
            "min_origin": monthly["origin_date"].min().strftime("%Y-%m-%d"),
            "max_origin": monthly["origin_date"].max().strftime("%Y-%m-%d"),
            "month_end_rows": int((monthly["origin_kind"] == "month_end").sum()),
            "cutoff_snapshot_rows": int(
                (monthly["origin_kind"] == "cutoff_snapshot").sum()
            ),
            "core_complete_rows": int(monthly[core_features].notna().all(axis=1).sum()),
            "satellite_complete_rows": int(monthly[feature_columns].notna().all(axis=1).sum()),
            "complete_targets": {
                f"{horizon}m": int(monthly[f"target_low_{horizon}m"].notna().sum())
                for horizon in HORIZONS
            },
        },
    }
    return monthly, audit


def build_manifest(fetch_records: list[dict[str, Any]], audit: dict[str, Any]) -> dict[str, Any]:
    raw_records = []
    for record in fetch_records:
        path = Path(record["path"])
        raw_records.append(
            {
                "filename": path.name,
                "url": record["url"],
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "acquired_at_utc": record["acquired_at_utc"],
            }
        )
    return {
        "study_id": STUDY_ID,
        "cache_version": CACHE_VERSION,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "cutoff": CUTOFF.strftime("%Y-%m-%d"),
        "raw_files": raw_records,
        "processed": {
            "path": str(PANEL_PATH),
            "bytes": PANEL_PATH.stat().st_size,
            "sha256": sha256_file(PANEL_PATH),
        },
        "audit": audit,
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "requests": requests.__version__,
        },
        "point_in_time_limit": (
            "Coin Metrics and Federal Reserve Board DDP files are frozen current-vintage histories. "
            "The study applies conservative availability lags but cannot reconstruct historical "
            "vendor revisions; results are current-vintage sequential replay evidence, not a PIT archive."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=("fetch", "build", "all"), default="all"
    )
    args = parser.parse_args()

    records: list[dict[str, Any]] = []
    if args.mode in {"fetch", "all"}:
        records = fetch_sources()
    else:
        if not SOURCE_MANIFEST_PATH.exists():
            raise FileNotFoundError(
                f"Missing source provenance manifest: {SOURCE_MANIFEST_PATH}"
            )
        source_manifest = json.loads(SOURCE_MANIFEST_PATH.read_text(encoding="utf-8"))
        known_by_filename = {
            item["filename"]: item for item in source_manifest.get("files", [])
        }
        for url, filename in source_requests():
            path = RAW_DIR / filename
            if not path.exists():
                raise FileNotFoundError(f"Run --mode fetch first: {path}")
            known = known_by_filename.get(filename)
            if known is None or known.get("url") != url:
                raise ValueError(f"Missing or mismatched provenance for {filename}")
            if known.get("sha256") != sha256_file(path):
                raise ValueError(f"Cached SHA-256 mismatch for {filename}")
            records.append(
                {
                    "url": url,
                    "path": str(path),
                    "reused": True,
                    "bytes": path.stat().st_size,
                    "sha256": sha256_file(path),
                    "acquired_at_utc": known["acquired_at_utc"],
                }
            )

    if args.mode == "fetch":
        print(json.dumps({"raw_files": records}, indent=2, ensure_ascii=False))
        return

    _, audit = build_panel()
    manifest = build_manifest(records, audit)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = EVIDENCE_DIR / "data-manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "panel": str(PANEL_PATH),
                "panel_sha256": manifest["processed"]["sha256"],
                "manifest": str(manifest_path),
                "audit": audit,
            },
            indent=2,
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
