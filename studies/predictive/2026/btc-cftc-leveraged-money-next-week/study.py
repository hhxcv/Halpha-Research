from __future__ import annotations

import argparse
import concurrent.futures
import csv
import hashlib
import http.client
import json
import math
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import scipy
import statsmodels
import statsmodels.api as sm


HERE = Path(__file__).resolve().parent
BASELINE_COMMIT = "60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92"
DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-cftc-leveraged-money-next-week/2026-07-23-v1"
CFTC_API = "https://publicreporting.cftc.gov/resource/gpe5-46if.json"
CFTC_WEEKLY_ROOTS = (
    "https://www.cftc.gov/files/dea/cotarchives",
    "https://www.cftc.gov/sites/default/files/files/dea/cotarchives",
)
BINANCE_ROOT = "https://data.binance.vision/data/futures/um"
BINANCE_REST = "https://fapi.binance.com/fapi/v1/klines"
CONTRACT_CODE = "133741"
CONTRACT_NAME = "BITCOIN - CHICAGO MERCANTILE EXCHANGE"
CONTRACT_UNITS = "(5 Bitcoins)"
EASTERN = ZoneInfo("America/New_York")
OUTCOME_DAYS = 7
QUERY_WARMUP_DAYS = 60
PRICE_WARMUP_DAYS = 14
BOOTSTRAP_DRAWS = 5000
BOOTSTRAP_BLOCK = 4
BOOTSTRAP_SEED = 20260723
HAC_LAGS = 4

PHASES = {
    "development": (date(2019, 10, 1), date(2021, 8, 1)),
    "evaluation": (date(2021, 8, 1), date(2024, 1, 11)),
    "confirmation": (date(2024, 1, 11), date(2026, 7, 1)),
}
PHASE_SEED_OFFSET = {"development": 0, "evaluation": 100_000, "confirmation": 200_000}
PRIOR_PHASE = {"evaluation": "development", "confirmation": "evaluation"}
GATES = {
    "development": {
        "minimum_scored": 80,
        "minimum_nonzero_coverage": 0.95,
        "minimum_minority_signal_share": 0.20,
        "minimum_mean_signed": 0.003,
        "minimum_accuracy": 0.53,
        "minimum_hac_t": 1.65,
        "minimum_bootstrap_positive": 0.80,
        "minimum_bootstrap_vs_momentum": 0.70,
        "minimum_bootstrap_vs_long": 0.70,
        "minimum_positive_years": 2,
    },
    "evaluation": {
        "minimum_scored": 110,
        "minimum_nonzero_coverage": 0.95,
        "minimum_minority_signal_share": 0.20,
        "minimum_mean_signed": 0.002,
        "minimum_accuracy": 0.53,
        "minimum_hac_t": 1.28,
        "minimum_bootstrap_positive": 0.75,
        "minimum_bootstrap_vs_momentum": 0.65,
        "minimum_bootstrap_vs_long": 0.65,
        "minimum_positive_years": 2,
    },
    "confirmation": {
        "minimum_scored": 105,
        "minimum_nonzero_coverage": 0.95,
        "minimum_minority_signal_share": 0.20,
        "minimum_mean_signed": 0.001,
        "minimum_accuracy": 0.51,
        "minimum_hac_t": 0.0,
        "minimum_bootstrap_positive": 0.65,
        "minimum_bootstrap_vs_momentum": 0.55,
        "minimum_bootstrap_vs_long": 0.55,
        "minimum_positive_years": 2,
    },
}

# These dates are used only as URL-resolution candidates. The accepted raw page
# must independently parse to the exact report date, and its own Updated text is
# the authoritative availability value.
KNOWN_PUBLISH_DATES = {
    "2018-12-24": "2019-02-01",
    "2018-12-31": "2019-02-05",
    "2019-01-08": "2019-02-08",
    "2019-01-15": "2019-02-12",
    "2019-01-22": "2019-02-15",
    "2019-01-29": "2019-02-19",
    "2019-02-05": "2019-02-22",
    "2019-02-12": "2019-02-26",
    "2019-02-19": "2019-03-01",
    "2019-02-26": "2019-03-05",
    "2019-03-05": "2019-03-08",
    "2020-12-21": "2020-12-28",
    "2021-06-15": "2021-06-21",
    "2023-01-31": "2023-02-24",
    "2023-02-07": "2023-03-03",
    "2023-02-14": "2023-03-08",
    "2023-02-21": "2023-03-10",
    "2023-02-28": "2023-03-14",
    "2023-03-07": "2023-03-16",
    "2023-03-14": "2023-03-21",
    "2025-01-07": "2025-01-13",
    "2025-09-30": "2025-11-19",
    "2025-10-07": "2025-11-21",
    "2025-10-14": "2025-11-25",
    "2025-10-21": "2025-12-02",
    "2025-10-28": "2025-12-05",
    "2025-11-04": "2025-12-09",
    "2025-11-10": "2025-12-10",
    "2025-11-18": "2025-12-12",
    "2025-11-25": "2025-12-15",
    "2025-12-02": "2025-12-17",
    "2025-12-09": "2025-12-19",
    "2025-12-16": "2025-12-23",
    "2025-12-23": "2025-12-29",
}

KLINE_COLUMNS = [
    "open_time", "open", "high", "low", "close", "volume", "close_time",
    "quote_volume", "trades", "taker_base", "taker_quote", "ignore",
]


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


def canonical_digest(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256_bytes(raw.encode("utf-8"))


def stable_payload(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if key not in {"generated_at_utc", "content_digest"}}


def write_json(path: Path, value: dict[str, Any]) -> None:
    payload = dict(value)
    payload["content_digest"] = canonical_digest(stable_payload(payload))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_self_digest(value: dict[str, Any], label: str) -> None:
    expected = canonical_digest(stable_payload(value))
    if value.get("content_digest") != expected:
        raise RuntimeError(f"{label} content digest mismatch")


def write_bytes_atomic(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_bytes(raw)
    partial.replace(path)


def fetch_url(url: str, attempts: int = 4) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Halpha-research/1.0"})
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500 and exc.code != 429:
                raise
            last_error = exc
            if attempt + 1 < attempts:
                time.sleep(0.75 * (attempt + 1))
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


def parse_iso_date(value: str) -> date:
    return datetime.fromisoformat(value[:10]).date()


def parse_us_date(value: str) -> date:
    return datetime.strptime(value.strip(), "%B %d, %Y").date()


def parse_weekly_page(raw: bytes) -> tuple[date, date]:
    text = raw.decode("latin-1", errors="replace")
    position_matches = re.findall(
        r"(?:Futures Only )?Positions as of\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})",
        text,
        flags=re.IGNORECASE,
    )
    updated_matches = re.findall(
        r"Updated\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})",
        text,
        flags=re.IGNORECASE,
    )
    if not position_matches or not updated_matches:
        raise ValueError("weekly page lacks Positions as of or Updated date")
    positions = {parse_us_date(item.title()) for item in position_matches}
    updates = {parse_us_date(item.title()) for item in updated_matches}
    if len(positions) != 1 or len(updates) != 1:
        raise ValueError(f"ambiguous weekly page dates: positions={positions}, updates={updates}")
    return next(iter(positions)), next(iter(updates))


def parse_weekly_contract(raw: bytes) -> dict[str, Any]:
    positions_date, updated_date = parse_weekly_page(raw)
    text = raw.decode("latin-1", errors="replace")
    pattern = re.compile(
        r"BITCOIN\s+-\s+CHICAGO MERCANTILE EXCHANGE\s+\(5 Bitcoins\)\s+"
        r"CFTC Code #133741\s+Open Interest is\s+([\d,]+)\s+Positions\s+([^\r\n<]+)",
        flags=re.IGNORECASE,
    )
    matches = pattern.findall(text)
    if len(matches) != 1:
        raise ValueError(f"expected one standard-Bitcoin position block, found {len(matches)}")
    open_interest_text, position_line = matches[0]
    values = [int(item.replace(",", "")) for item in re.findall(r"-?[\d,]+", position_line)]
    if len(values) != 14:
        raise ValueError(f"expected 14 TFF position values, found {len(values)}")
    return {
        "positions_date": positions_date,
        "updated_date": updated_date,
        "open_interest": int(open_interest_text.replace(",", "")),
        "leveraged_long": values[6],
        "leveraged_short": values[7],
    }


def command_checkpoint(_args: argparse.Namespace) -> None:
    if (HERE / "checkpoint.json").exists():
        raise RuntimeError(
            "checkpoint already exists; do not overwrite a frozen question in place"
        )
    frozen = ["README.md", "sources.md", "preregistration.md", "study.py"]
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "baseline_commit": BASELINE_COMMIT,
        "research_kind": "PREDICTIVE",
        "predictor_id": "RESEARCH_BTC_CFTC_LM_DNP_NEXT7D_2026",
        "question": (
            "Does the sign of the weekly change in release-aligned CFTC CME Bitcoin "
            "leveraged-money net-position share predict the next 7-day BTCUSDT perpetual "
            "return beyond lagged 7-day momentum and always-long?"
        ),
        "source_paper_sample_end": "2021-07-31",
        "replication_status": (
            "availability-corrected CME-only transfer to Binance perpetual outcomes; "
            "not a numerical replication"
        ),
        "phases": {name: [start.isoformat(), end.isoformat()] for name, (start, end) in PHASES.items()},
        "signal": {
            "contract_code": CONTRACT_CODE,
            "formula": "sign(delta((leveraged_money_long-leveraged_money_short)/open_interest_all))",
            "zero_change": "NO_SIGNAL",
            "same_action_backlog": "keep_latest_report_date",
        },
        "availability": {
            "source": "official archived weekly HTML Updated date",
            "available_at": (
                "later(current, previous): normal timely Friday uses 15:30 America/New_York; "
                "known backlog, non-Friday, or >4-day lag uses the end of that ET date"
            ),
            "action": "first Binance 00:00 UTC daily open strictly after available_at",
            "vintage": "CURRENT_VINTAGE_NOT_POINT_IN_TIME",
        },
        "outcome": "BTCUSDT USD-M perpetual action-open to action+7-calendar-day open simple return",
        "control": "BTCUSDT action-7-calendar-day open to action-open simple return",
        "statistics": {
            "regression": "future_return ~ const + lag7_return + signal",
            "hac_maxlags": HAC_LAGS,
            "bootstrap": {
                "method": "paired circular moving block over scored action-observation sequence",
                "block_observations": BOOTSTRAP_BLOCK,
                "draws": BOOTSTRAP_DRAWS,
                "seed": BOOTSTRAP_SEED,
            },
            "tail_trim": "drop ceil(5 percent of n) largest absolute future returns",
        },
        "gates": GATES,
        "data_root": str(DATA_ROOT),
        "frozen_file_sha256": {name: sha256_path(HERE / name) for name in frozen},
        "pre_checkpoint_attempts_sha256": sha256_path(HERE / "attempts.md"),
        "pre_checkpoint_attempts_summary": (
            "No target-return summary, regression, bootstrap, gate, or parameter alternative "
            "for this question was viewed before checkpoint."
        ),
        "research_requirements_sha256": sha256_path(HERE.parents[3] / "requirements.txt"),
        "environment": {
            "python": __import__("platform").python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "statsmodels": statsmodels.__version__,
        },
        "framework_decision": (
            "standard-library download and identity controls reuse repository patterns; "
            "existing NumPy/statsmodels provide mature regression and HAC covariance"
        ),
        "stage_open_rule": "development -> evaluation on PASS -> confirmation on PASS",
        "known_exposure": (
            "broad BTC history was previously inspected; sealing prevents within-question "
            "result-driven changes but is not claimed as psychological untouchedness"
        ),
        "product_effects": "NONE",
    }
    write_json(HERE / "checkpoint.json", payload)
    print(json.dumps({"content_digest": read_json(HERE / "checkpoint.json")["content_digest"]}))


def assert_checkpoint() -> dict[str, Any]:
    checkpoint = read_json(HERE / "checkpoint.json")
    verify_self_digest(checkpoint, "checkpoint")
    if checkpoint.get("baseline_commit") != BASELINE_COMMIT:
        raise RuntimeError("baseline commit mismatch")
    checks = {
        name: sha256_path(HERE / name) == expected
        for name, expected in checkpoint["frozen_file_sha256"].items()
    }
    if not all(checks.values()):
        raise RuntimeError(f"frozen file identity mismatch: {checks}")
    if checkpoint.get("gates") != GATES:
        raise RuntimeError("gate configuration drift")
    if checkpoint.get("research_requirements_sha256") != sha256_path(HERE.parents[3] / "requirements.txt"):
        raise RuntimeError("research requirements identity mismatch")
    return checkpoint


def prior_bundle(phase: str) -> dict[str, Any] | None:
    prior = PRIOR_PHASE.get(phase)
    if prior is None:
        return None
    checkpoint = assert_checkpoint()
    gate_path = HERE / f"{prior}_gate.json"
    result_path = HERE / f"{prior}.json"
    replay_path = HERE / f"{prior}_replay.json"
    manifest_path = HERE / f"source_manifest_{prior}.json"
    lock_path = HERE / f"pre_result_lock_{prior}.json"
    preflight_path = HERE / f"preflight_{prior}.json"
    required_paths = [gate_path, result_path, replay_path, manifest_path, lock_path, preflight_path]
    if not all(path.exists() for path in required_paths):
        raise RuntimeError(f"{phase} remains sealed: incomplete {prior} evidence bundle")
    gate = read_json(gate_path)
    result = read_json(result_path)
    replay = read_json(replay_path)
    manifest = read_json(manifest_path)
    lock = read_json(lock_path)
    preflight = read_json(preflight_path)
    verify_self_digest(gate, f"{prior} gate")
    verify_self_digest(result, f"{prior} result")
    verify_self_digest(replay, f"{prior} replay")
    verify_self_digest(manifest, f"{prior} manifest")
    verify_self_digest(lock, f"{prior} lock")
    verify_self_digest(preflight, f"{prior} preflight")
    if gate.get("status") != "PASS" or not gate.get("holdout_authorized"):
        raise RuntimeError(f"{phase} remains sealed: {prior} did not authorize holdout")
    current_checkpoint_sha = sha256_path(HERE / "checkpoint.json")
    expected_common = {
        "checkpoint_sha256": current_checkpoint_sha,
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
    }
    for label, value in (
        ("gate", gate), ("result", result), ("replay", replay),
        ("manifest", manifest), ("lock", lock), ("preflight", preflight),
    ):
        if value.get("phase") != prior:
            raise RuntimeError(f"{prior} {label} phase mismatch")
        if label in {"lock", "preflight"}:
            continue
        for key, expected in expected_common.items():
            if value.get(key) != expected:
                raise RuntimeError(f"{prior} {label} identity mismatch for {key}")
    if (
        lock.get("checkpoint_sha256") != current_checkpoint_sha
        or lock.get("checkpoint_content_digest") != checkpoint["content_digest"]
        or lock.get("study_sha256") != expected_common["study_sha256"]
    ):
        raise RuntimeError(f"{prior} lock does not bind current checkpoint/study")
    if (
        preflight.get("checkpoint_sha256") != current_checkpoint_sha
        or preflight.get("checkpoint_content_digest") != checkpoint["content_digest"]
        or preflight.get("study_sha256") != expected_common["study_sha256"]
    ):
        raise RuntimeError(f"{prior} preflight does not bind current checkpoint/study")
    if gate.get("input_content_digest") != result.get("content_digest") or gate.get("input_sha256") != sha256_path(result_path):
        raise RuntimeError(f"{prior} gate/result binding mismatch")
    if gate.get("replay_content_digest") != replay.get("content_digest") or gate.get("replay_sha256") != sha256_path(replay_path):
        raise RuntimeError(f"{prior} gate/replay binding mismatch")
    if result.get("content_digest") != replay.get("content_digest"):
        raise RuntimeError(f"{prior} main/replay semantic mismatch")
    if gate.get("manifest_sha256") != sha256_path(manifest_path) or result.get("manifest_content_digest") != manifest.get("content_digest"):
        raise RuntimeError(f"{prior} manifest binding mismatch")
    if gate.get("pre_result_lock_sha256") != sha256_path(lock_path) or gate.get("pre_result_lock_content_digest") != lock.get("content_digest"):
        raise RuntimeError(f"{prior} lock binding mismatch")
    if lock.get("preflight_sha256") != sha256_path(preflight_path) or lock.get("preflight_content_digest") != preflight.get("content_digest"):
        raise RuntimeError(f"{prior} preflight binding mismatch")
    if lock.get("rule_state") != "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION":
        raise RuntimeError(f"{prior} lock rule state mismatch")
    return {
        "phase": prior,
        "result_sha256": sha256_path(result_path),
        "result_content_digest": result["content_digest"],
        "gate_sha256": sha256_path(gate_path),
        "gate_content_digest": gate["content_digest"],
    }


def cftc_query_url(phase: str) -> str:
    start, end = PHASES[phase]
    query_start = start - timedelta(days=QUERY_WARMUP_DAYS)
    where = (
        f"cftc_contract_market_code='{CONTRACT_CODE}' AND "
        f"report_date_as_yyyy_mm_dd >= '{query_start.isoformat()}T00:00:00.000' AND "
        f"report_date_as_yyyy_mm_dd < '{end.isoformat()}T00:00:00.000'"
    )
    params = {
        "$select": (
            "report_date_as_yyyy_mm_dd,cftc_contract_market_code,market_and_exchange_names,"
            "contract_units,open_interest_all,lev_money_positions_long,lev_money_positions_short"
        ),
        "$where": where,
        "$order": "report_date_as_yyyy_mm_dd ASC",
        "$limit": "5000",
    }
    return CFTC_API + "?" + urllib.parse.urlencode(params)


def validate_cftc_api_rows(rows: Any) -> list[dict[str, str]]:
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("CFTC API returned no rows")
    normalized: list[dict[str, str]] = []
    seen: set[str] = set()
    required = {
        "report_date_as_yyyy_mm_dd", "cftc_contract_market_code",
        "market_and_exchange_names", "contract_units", "open_interest_all",
        "lev_money_positions_long", "lev_money_positions_short",
    }
    for raw in rows:
        if not isinstance(raw, dict) or not required.issubset(raw):
            raise RuntimeError(f"CFTC API row lacks required fields: {raw}")
        row = {key: str(raw[key]).strip() for key in required}
        report = parse_iso_date(row["report_date_as_yyyy_mm_dd"]).isoformat()
        if report in seen:
            raise RuntimeError(f"duplicate CFTC report date: {report}")
        seen.add(report)
        if row["cftc_contract_market_code"] != CONTRACT_CODE:
            raise RuntimeError(f"unexpected CFTC contract code: {row}")
        if row["market_and_exchange_names"].upper() != CONTRACT_NAME:
            raise RuntimeError(f"unexpected CFTC market name: {row}")
        if row["contract_units"] != CONTRACT_UNITS:
            raise RuntimeError(f"unexpected CFTC contract units: {row}")
        row["report_date_as_yyyy_mm_dd"] = report
        normalized.append(row)
    normalized.sort(key=lambda item: item["report_date_as_yyyy_mm_dd"])
    return normalized


def candidate_weekly_urls(report: date) -> list[str]:
    candidate_dates: list[date] = [report]
    known = KNOWN_PUBLISH_DATES.get(report.isoformat())
    if known:
        candidate_dates.append(parse_iso_date(known))
    friday_offset = (4 - report.weekday()) % 7
    candidate_dates.append(report + timedelta(days=friday_offset))
    candidate_dates.extend(report + timedelta(days=offset) for offset in range(1, 15))
    unique: list[date] = []
    for item in candidate_dates:
        if item not in unique:
            unique.append(item)
    return [
        f"{root}/{report.year}/futures/financial_lf{item.strftime('%m%d%y')}.htm"
        for item in unique
        for root in CFTC_WEEKLY_ROOTS
    ]


def resolve_weekly_page(report: date, phase: str) -> dict[str, Any]:
    directory = DATA_ROOT / phase / "cftc" / "weekly"
    raw_path = directory / f"{report.isoformat()}.html"
    metadata_path = directory / f"{report.isoformat()}.metadata.json"
    if raw_path.exists() and metadata_path.exists():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        raw = raw_path.read_bytes()
        parsed = parse_weekly_contract(raw)
        positions = parsed["positions_date"]
        updated = parsed["updated_date"]
        if positions != report or metadata.get("sha256") != sha256_bytes(raw):
            raise RuntimeError(f"cached weekly page identity mismatch for {report}")
        if metadata.get("positions_date") != report.isoformat() or metadata.get("updated_date") != updated.isoformat():
            raise RuntimeError(f"cached weekly page metadata mismatch for {report}")
        for key in ("open_interest", "leveraged_long", "leveraged_short"):
            if metadata.get(key) != parsed[key]:
                raise RuntimeError(f"cached weekly contract metadata mismatch for {report}: {key}")
        url = metadata["url"]
    else:
        raw = b""
        updated: date | None = None
        url = ""
        errors: list[str] = []
        for candidate in candidate_weekly_urls(report):
            try:
                candidate_raw = fetch_url(candidate, attempts=4)
                parsed = parse_weekly_contract(candidate_raw)
                positions = parsed["positions_date"]
                candidate_updated = parsed["updated_date"]
            except Exception as exc:  # Candidate discovery must continue after 404/mismatch.
                errors.append(f"{candidate}:{type(exc).__name__}")
                continue
            if positions != report:
                errors.append(f"{candidate}:positions={positions.isoformat()}")
                continue
            raw = candidate_raw
            updated = candidate_updated
            url = candidate
            break
        if not raw or updated is None:
            raise RuntimeError(f"no validated official weekly page for {report}: {errors[:6]}")
        write_bytes_atomic(raw_path, raw)
        metadata = {
            "url": url,
            "positions_date": report.isoformat(),
            "updated_date": updated.isoformat(),
            "sha256": sha256_bytes(raw),
            "open_interest": parsed["open_interest"],
            "leveraged_long": parsed["leveraged_long"],
            "leveraged_short": parsed["leveraged_short"],
        }
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "source": "cftc_archived_weekly_html",
        "report_date": report.isoformat(),
        "updated_date": updated.isoformat(),
        "url": url,
        "relative_path": raw_path.relative_to(DATA_ROOT).as_posix(),
        "sha256": sha256_path(raw_path),
        "bytes": raw_path.stat().st_size,
        "metadata_relative_path": metadata_path.relative_to(DATA_ROOT).as_posix(),
        "metadata_sha256": sha256_path(metadata_path),
    }


def month_start(value: date) -> date:
    return value.replace(day=1)


def next_month(value: date) -> date:
    return date(value.year + (1 if value.month == 12 else 0), 1 if value.month == 12 else value.month + 1, 1)


def binance_archive_specs(phase: str) -> list[dict[str, str]]:
    start, end = PHASES[phase]
    required_start = max(start - timedelta(days=PRICE_WARMUP_DAYS), date(2020, 1, 1))
    required_end = end
    specs: list[dict[str, str]] = []
    cursor = month_start(required_start)
    while cursor <= required_end:
        following = next_month(cursor)
        last = following - timedelta(days=1)
        overlap_start = max(required_start, cursor)
        overlap_end = min(required_end, last)
        if overlap_start == cursor and overlap_end == last:
            token = cursor.strftime("%Y-%m")
            filename = f"BTCUSDT-1d-{token}.zip"
            specs.append({
                "kind": "monthly", "period": token, "filename": filename,
                "url": f"{BINANCE_ROOT}/monthly/klines/BTCUSDT/1d/{filename}",
            })
        else:
            day = overlap_start
            while day <= overlap_end:
                token = day.isoformat()
                filename = f"BTCUSDT-1d-{token}.zip"
                specs.append({
                    "kind": "daily", "period": token, "filename": filename,
                    "url": f"{BINANCE_ROOT}/daily/klines/BTCUSDT/1d/{filename}",
                })
                day += timedelta(days=1)
        cursor = following
    return specs


def binance_rest_specs(phase: str) -> list[dict[str, str]]:
    start, _end = PHASES[phase]
    required_start = start - timedelta(days=PRICE_WARMUP_DAYS)
    archive_start = date(2020, 1, 1)
    if required_start >= archive_start:
        return []
    start_ms = int(datetime.combine(required_start, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000)
    end_ms = int(datetime.combine(archive_start, datetime.min.time(), tzinfo=timezone.utc).timestamp() * 1000) - 1
    params = {
        "symbol": "BTCUSDT",
        "interval": "1d",
        "startTime": str(start_ms),
        "endTime": str(end_ms),
        "limit": "1500",
    }
    return [{
        "kind": "bounded_rest",
        "period": f"{required_start.isoformat()}_to_2019-12-31",
        "filename": f"BTCUSDT-1d-{required_start.isoformat()}_to_2019-12-31.json",
        "url": BINANCE_REST + "?" + urllib.parse.urlencode(params),
    }]


def fetch_binance_item(phase: str, spec: dict[str, str]) -> dict[str, Any]:
    directory = DATA_ROOT / phase / "binance" / spec["kind"]
    path = directory / spec["filename"]
    checksum_path = directory / (spec["filename"] + ".CHECKSUM")
    checksum_url = spec["url"] + ".CHECKSUM"
    if checksum_path.exists():
        checksum_raw = checksum_path.read_bytes()
    else:
        checksum_raw = fetch_url(checksum_url)
        write_bytes_atomic(checksum_path, checksum_raw)
    upstream_sha = checksum_raw.decode("utf-8").strip().split()[0].lower()
    if len(upstream_sha) != 64:
        raise RuntimeError(f"invalid Binance checksum: {checksum_url}")
    if not path.exists() or sha256_path(path) != upstream_sha:
        raw = fetch_url(spec["url"])
        if sha256_bytes(raw) != upstream_sha:
            raise RuntimeError(f"Binance upstream checksum mismatch: {spec['url']}")
        write_bytes_atomic(path, raw)
    return {
        "source": "binance_public_archive",
        "kind": spec["kind"],
        "period": spec["period"],
        "interval": "1d",
        "url": spec["url"],
        "checksum_url": checksum_url,
        "relative_path": path.relative_to(DATA_ROOT).as_posix(),
        "sha256": sha256_path(path),
        "upstream_sha256": upstream_sha,
        "bytes": path.stat().st_size,
        "checksum_relative_path": checksum_path.relative_to(DATA_ROOT).as_posix(),
        "checksum_sha256": sha256_path(checksum_path),
    }


def fetch_binance_rest_item(phase: str, spec: dict[str, str]) -> dict[str, Any]:
    directory = DATA_ROOT / phase / "binance" / "rest"
    path = directory / spec["filename"]
    metadata_path = directory / (spec["filename"] + ".metadata.json")
    if path.exists() or metadata_path.exists():
        if not path.exists() or not metadata_path.exists():
            raise RuntimeError("incomplete cached Binance REST identity")
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("url") != spec["url"] or metadata.get("sha256") != sha256_path(path):
            raise RuntimeError("cached Binance REST URL or content identity mismatch")
    else:
        raw = fetch_url(spec["url"])
        parsed = json.loads(raw)
        if not isinstance(parsed, list) or not parsed:
            raise RuntimeError("Binance REST returned no kline rows")
        write_bytes_atomic(path, raw)
        metadata = {"url": spec["url"], "fetched_at_utc": utc_now(), "sha256": sha256_path(path)}
        metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "source": "binance_public_rest",
        "kind": spec["kind"],
        "period": spec["period"],
        "interval": "1d",
        "url": spec["url"],
        "relative_path": path.relative_to(DATA_ROOT).as_posix(),
        "sha256": sha256_path(path),
        "bytes": path.stat().st_size,
        "metadata_relative_path": metadata_path.relative_to(DATA_ROOT).as_posix(),
        "metadata_sha256": sha256_path(metadata_path),
    }


def command_fetch(args: argparse.Namespace) -> None:
    if any((HERE / name).exists() for name in (
        f"pre_result_lock_{args.phase}.json", f"{args.phase}.json", f"{args.phase}_gate.json"
    )):
        raise RuntimeError("phase is already locked or scored; refusing source-manifest overwrite")
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    phase_dir = DATA_ROOT / args.phase
    cftc_dir = phase_dir / "cftc"
    cftc_dir.mkdir(parents=True, exist_ok=True)
    query_url = cftc_query_url(args.phase)
    query_path = cftc_dir / "query.json"
    query_metadata_path = cftc_dir / "query.metadata.json"
    if query_path.exists() or query_metadata_path.exists():
        if not query_path.exists() or not query_metadata_path.exists():
            raise RuntimeError("incomplete cached CFTC query identity")
        query_metadata = json.loads(query_metadata_path.read_text(encoding="utf-8"))
        if query_metadata.get("url") != query_url or query_metadata.get("sha256") != sha256_path(query_path):
            raise RuntimeError("cached CFTC query URL or content identity mismatch")
    else:
        write_bytes_atomic(query_path, fetch_url(query_url))
        query_metadata = {
            "url": query_url,
            "fetched_at_utc": utc_now(),
            "sha256": sha256_path(query_path),
        }
        query_metadata_path.write_text(
            json.dumps(query_metadata, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    query_raw = query_path.read_bytes()
    rows = validate_cftc_api_rows(json.loads(query_raw))

    page_entries: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {
            pool.submit(resolve_weekly_page, parse_iso_date(row["report_date_as_yyyy_mm_dd"]), args.phase): row
            for row in rows
        }
        for future in concurrent.futures.as_completed(futures):
            page_entries.append(future.result())

    price_entries: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            *[pool.submit(fetch_binance_item, args.phase, spec) for spec in binance_archive_specs(args.phase)],
            *[pool.submit(fetch_binance_rest_item, args.phase, spec) for spec in binance_rest_specs(args.phase)],
        ]
        for future in concurrent.futures.as_completed(futures):
            price_entries.append(future.result())

    query_entry = {
        "source": "cftc_socrata_current_vintage",
        "dataset": "gpe5-46if",
        "url": query_url,
        "relative_path": query_path.relative_to(DATA_ROOT).as_posix(),
        "sha256": sha256_path(query_path),
        "bytes": query_path.stat().st_size,
        "rows": len(rows),
        "metadata_relative_path": query_metadata_path.relative_to(DATA_ROOT).as_posix(),
        "metadata_sha256": sha256_path(query_metadata_path),
    }
    entries = [query_entry, *page_entries, *price_entries]
    entries.sort(key=lambda item: (
        item["source"], item.get("report_date", ""), item.get("period", "")
    ))
    start, end = PHASES[args.phase]
    manifest = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior,
        "source_vintage": "CURRENT_VINTAGE_NOT_POINT_IN_TIME",
        "request_boundary": {
            "cftc_report_start_inclusive": (start - timedelta(days=QUERY_WARMUP_DAYS)).isoformat(),
            "cftc_report_end_exclusive": end.isoformat(),
            "price_start_inclusive": (start - timedelta(days=PRICE_WARMUP_DAYS)).isoformat(),
            "price_end_inclusive": end.isoformat(),
        },
        "entries": entries,
        "source_identity_digest": canonical_digest(entries),
        "total_bytes": sum(int(item["bytes"]) for item in entries),
        "cftc_rows": len(rows),
        "validated_weekly_pages": len(page_entries),
        "binance_price_objects": len(price_entries),
        "data_root": str(DATA_ROOT),
    }
    write_json(HERE / f"source_manifest_{args.phase}.json", manifest)
    print(json.dumps({
        "phase": args.phase,
        "cftc_rows": len(rows),
        "weekly_pages": len(page_entries),
        "binance_price_objects": len(price_entries),
        "bytes": manifest["total_bytes"],
        "manifest_content_digest": read_json(HERE / f"source_manifest_{args.phase}.json")["content_digest"],
    }))


def verify_manifest(phase: str) -> dict[str, Any]:
    manifest_path = HERE / f"source_manifest_{phase}.json"
    manifest = read_json(manifest_path)
    verify_self_digest(manifest, f"{phase} manifest")
    checkpoint = assert_checkpoint()
    expected = {
        "phase": phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise RuntimeError(f"manifest mismatch for {key}")
    if manifest.get("prior_phase_bundle") != prior_bundle(phase):
        raise RuntimeError("manifest prior-phase binding mismatch")
    failures: list[str] = []
    for item in manifest["entries"]:
        path = DATA_ROOT / item["relative_path"]
        if not path.exists() or sha256_path(path) != item["sha256"]:
            failures.append(f"source:{item['relative_path']}")
            continue
        if item["source"] == "binance_public_archive":
            if item["sha256"] != item["upstream_sha256"]:
                failures.append(f"upstream:{item['relative_path']}")
            checksum = DATA_ROOT / item["checksum_relative_path"]
            if not checksum.exists() or sha256_path(checksum) != item["checksum_sha256"]:
                failures.append(f"checksum:{item['checksum_relative_path']}")
        if item["source"] == "cftc_archived_weekly_html":
            metadata = DATA_ROOT / item["metadata_relative_path"]
            if not metadata.exists() or sha256_path(metadata) != item["metadata_sha256"]:
                failures.append(f"metadata:{item['metadata_relative_path']}")
        if item["source"] == "cftc_socrata_current_vintage":
            metadata = DATA_ROOT / item["metadata_relative_path"]
            if not metadata.exists() or sha256_path(metadata) != item["metadata_sha256"]:
                failures.append(f"metadata:{item['metadata_relative_path']}")
            else:
                cached = json.loads(metadata.read_text(encoding="utf-8"))
                if cached.get("url") != item["url"] or cached.get("sha256") != item["sha256"]:
                    failures.append(f"query-metadata:{item['metadata_relative_path']}")
        if item["source"] == "binance_public_rest":
            metadata = DATA_ROOT / item["metadata_relative_path"]
            if not metadata.exists() or sha256_path(metadata) != item["metadata_sha256"]:
                failures.append(f"metadata:{item['metadata_relative_path']}")
            else:
                cached = json.loads(metadata.read_text(encoding="utf-8"))
                if cached.get("url") != item["url"] or cached.get("sha256") != item["sha256"]:
                    failures.append(f"rest-metadata:{item['metadata_relative_path']}")
    if failures:
        raise RuntimeError(f"manifest source verification failed: {failures[:8]}")
    if manifest["source_identity_digest"] != canonical_digest(manifest["entries"]):
        raise RuntimeError("manifest source identity digest mismatch")
    return manifest


def parse_number(value: str) -> float:
    cleaned = str(value).strip().replace(",", "")
    if cleaned in {"", "."}:
        raise ValueError("missing numeric value")
    number = float(cleaned)
    if not math.isfinite(number):
        raise ValueError("non-finite numeric value")
    return number


def load_cftc(manifest: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    query_entries = [item for item in manifest["entries"] if item["source"] == "cftc_socrata_current_vintage"]
    page_entries = [item for item in manifest["entries"] if item["source"] == "cftc_archived_weekly_html"]
    if len(query_entries) != 1:
        raise RuntimeError("manifest must contain exactly one CFTC query")
    query_path = DATA_ROOT / query_entries[0]["relative_path"]
    rows = validate_cftc_api_rows(json.loads(query_path.read_bytes()))
    pages = {item["report_date"]: item for item in page_entries}
    parsed: list[dict[str, Any]] = []
    invalid_numeric = 0
    invalid_pages = 0
    api_page_value_mismatches = 0
    updated_before_report = 0
    for row in rows:
        report = parse_iso_date(row["report_date_as_yyyy_mm_dd"])
        page = pages.get(report.isoformat())
        if page is None:
            invalid_pages += 1
            continue
        page_path = DATA_ROOT / page["relative_path"]
        try:
            page_values = parse_weekly_contract(page_path.read_bytes())
        except ValueError:
            invalid_pages += 1
            continue
        positions = page_values["positions_date"]
        updated = page_values["updated_date"]
        if positions != report or updated.isoformat() != page["updated_date"]:
            invalid_pages += 1
            continue
        if updated < report:
            updated_before_report += 1
            continue
        try:
            api_oi = parse_number(row["open_interest_all"])
            api_long = parse_number(row["lev_money_positions_long"])
            api_short = parse_number(row["lev_money_positions_short"])
            if api_oi <= 0 or min(api_long, api_short) < 0:
                raise ValueError("invalid CFTC level")
        except ValueError:
            invalid_numeric += 1
            continue
        oi = float(page_values["open_interest"])
        long = float(page_values["leveraged_long"])
        short = float(page_values["leveraged_short"])
        if (oi, long, short) != (api_oi, api_long, api_short):
            api_page_value_mismatches += 1
            continue
        parsed.append({
            "report_date": report,
            "updated_date": updated,
            "open_interest": oi,
            "leveraged_long": long,
            "leveraged_short": short,
            "net_position_share": (long - short) / oi,
        })
    parsed.sort(key=lambda item: item["report_date"])
    duplicate_reports = len(parsed) - len({item["report_date"] for item in parsed})
    gaps = [
        (parsed[index]["report_date"] - parsed[index - 1]["report_date"]).days
        for index in range(1, len(parsed))
    ]
    irregular_gaps = [value for value in gaps if not 5 <= value <= 9]
    start, end = PHASES[manifest["phase"]]
    query_start = start - timedelta(days=QUERY_WARMUP_DAYS)
    boundary_covered = bool(parsed) and (
        0 <= (parsed[0]["report_date"] - query_start).days <= 9
        and 0 <= (end - parsed[-1]["report_date"]).days <= 9
    )
    quality = {
        "api_rows": len(rows),
        "weekly_page_entries": len(page_entries),
        "parsed_rows": len(parsed),
        "invalid_numeric_rows": invalid_numeric,
        "invalid_or_missing_pages": invalid_pages,
        "api_page_value_mismatches": api_page_value_mismatches,
        "updated_before_report_rows": updated_before_report,
        "duplicate_report_dates": duplicate_reports,
        "irregular_report_gaps": irregular_gaps,
        "maximum_report_gap_days": max(gaps) if gaps else None,
        "query_boundaries_covered": boundary_covered,
        "all_pages_parsed": (
            invalid_pages == 0
            and api_page_value_mismatches == 0
            and updated_before_report == 0
            and len(page_entries) == len(rows)
        ),
        "first_report_date": parsed[0]["report_date"].isoformat() if parsed else None,
        "last_report_date": parsed[-1]["report_date"].isoformat() if parsed else None,
    }
    return parsed, quality


def normalize_epoch(value: int) -> int:
    return value // 1000 if value > 100_000_000_000_000 else value


def read_kline_archive(path: Path) -> tuple[list[tuple[date, float]], int]:
    rows: list[tuple[date, float]] = []
    malformed = 0
    with zipfile.ZipFile(path) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if len(names) != 1:
            raise RuntimeError(f"expected one CSV member in {path}, found {names}")
        with archive.open(names[0]) as handle:
            for line_number, raw_line in enumerate(handle, start=1):
                row = next(csv.reader([raw_line.decode("utf-8")]))
                if not row:
                    malformed += 1
                    continue
                try:
                    timestamp = normalize_epoch(int(row[0]))
                    open_price = float(row[1])
                except (ValueError, IndexError):
                    if line_number == 1 and row[0].strip().lower().replace(" ", "_") == "open_time":
                        continue
                    malformed += 1
                    continue
                when = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
                if when.time() != datetime.min.time() or not math.isfinite(open_price) or open_price <= 0:
                    malformed += 1
                    continue
                rows.append((when.date(), open_price))
    return rows, malformed


def read_kline_rest(path: Path) -> tuple[list[tuple[date, float]], int]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise RuntimeError(f"unexpected Binance REST payload: {path}")
    rows: list[tuple[date, float]] = []
    malformed = 0
    for row in payload:
        try:
            timestamp = normalize_epoch(int(row[0]))
            open_price = float(row[1])
            when = datetime.fromtimestamp(timestamp / 1000, tz=timezone.utc)
        except (TypeError, ValueError, IndexError, OSError):
            malformed += 1
            continue
        if when.time() != datetime.min.time() or not math.isfinite(open_price) or open_price <= 0:
            malformed += 1
            continue
        rows.append((when.date(), open_price))
    return rows, malformed


def load_prices(manifest: dict[str, Any]) -> tuple[dict[date, float], dict[str, Any]]:
    entries = [
        item for item in manifest["entries"]
        if item["source"] in {"binance_public_archive", "binance_public_rest"}
    ]
    prices: dict[date, float] = {}
    malformed = 0
    conflicting_duplicates = 0
    for item in entries:
        path = DATA_ROOT / item["relative_path"]
        rows, bad = (
            read_kline_archive(path)
            if item["source"] == "binance_public_archive"
            else read_kline_rest(path)
        )
        malformed += bad
        for when, value in rows:
            if when in prices and prices[when] != value:
                conflicting_duplicates += 1
            else:
                prices[when] = value
    phase = manifest["phase"]
    start, end = PHASES[phase]
    required_start = start - timedelta(days=PRICE_WARMUP_DAYS)
    required_dates: list[date] = []
    cursor = required_start
    while cursor <= end:
        required_dates.append(cursor)
        cursor += timedelta(days=1)
    missing = [item for item in required_dates if item not in prices]
    quality = {
        "archives": len(entries),
        "unique_daily_opens": len(prices),
        "malformed_rows": malformed,
        "conflicting_duplicates": conflicting_duplicates,
        "required_daily_opens": len(required_dates),
        "missing_required_daily_opens": len(missing),
        "first_missing_required_open": missing[0].isoformat() if missing else None,
        "first_loaded_open": min(prices).isoformat() if prices else None,
        "last_loaded_open": max(prices).isoformat() if prices else None,
    }
    return prices, quality


def preflight_quality(phase: str) -> tuple[dict[str, Any], list[dict[str, Any]], dict[date, float], dict[str, Any]]:
    manifest = verify_manifest(phase)
    reports, cftc_quality = load_cftc(manifest)
    prices, price_quality = load_prices(manifest)
    status = "PASS" if (
        cftc_quality["all_pages_parsed"]
        and cftc_quality["invalid_numeric_rows"] == 0
        and cftc_quality["duplicate_report_dates"] == 0
        and not cftc_quality["irregular_report_gaps"]
        and cftc_quality["query_boundaries_covered"]
        and price_quality["malformed_rows"] == 0
        and price_quality["conflicting_duplicates"] == 0
        and price_quality["missing_required_daily_opens"] == 0
    ) else "FAIL"
    quality = {
        "status": status,
        "phase": phase,
        "cftc": cftc_quality,
        "binance": price_quality,
        "official_availability_page_coverage": (
            cftc_quality["weekly_page_entries"] / cftc_quality["api_rows"]
            if cftc_quality["api_rows"] else 0.0
        ),
    }
    return quality, reports, prices, manifest


def command_preflight(args: argparse.Namespace) -> None:
    if any((HERE / name).exists() for name in (
        f"pre_result_lock_{args.phase}.json", f"{args.phase}.json", f"{args.phase}_gate.json"
    )):
        raise RuntimeError("phase is already locked or scored; refusing preflight overwrite")
    assert_checkpoint()
    prior_bundle(args.phase)
    quality, _reports, _prices, manifest = preflight_quality(args.phase)
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": assert_checkpoint()["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{args.phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "quality": quality,
        "contains_target_return_summary": False,
    }
    write_json(HERE / f"preflight_{args.phase}.json", payload)
    print(json.dumps(quality))
    if quality["status"] != "PASS":
        raise RuntimeError("preflight data quality failed")


def command_lock(args: argparse.Namespace) -> None:
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    lock_output = HERE / f"pre_result_lock_{args.phase}.json"
    if lock_output.exists() or (HERE / f"{args.phase}.json").exists() or (HERE / f"{args.phase}_gate.json").exists():
        raise RuntimeError("phase lock/result/gate already exists; refusing evidence overwrite")
    manifest_path = HERE / f"source_manifest_{args.phase}.json"
    manifest = verify_manifest(args.phase)
    preflight_path = HERE / f"preflight_{args.phase}.json"
    preflight = read_json(preflight_path)
    verify_self_digest(preflight, f"{args.phase} preflight")
    if preflight.get("quality", {}).get("status") != "PASS":
        raise RuntimeError("cannot lock a phase with failed preflight")
    expected = {
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(manifest_path),
        "manifest_content_digest": manifest["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
    }
    for key, value in expected.items():
        if preflight.get(key) != value:
            raise RuntimeError(f"preflight identity mismatch for {key}")
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        **expected,
        "preflight_sha256": sha256_path(preflight_path),
        "preflight_content_digest": preflight["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "prior_phase_bundle": prior,
        "rule_state": "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION",
    }
    write_json(lock_output, payload)
    print(json.dumps({"phase": args.phase, "content_digest": read_json(lock_output)["content_digest"]}))


def validate_lock(phase: str, manifest: dict[str, Any]) -> dict[str, Any]:
    lock_path = HERE / f"pre_result_lock_{phase}.json"
    lock = read_json(lock_path)
    verify_self_digest(lock, f"{phase} lock")
    expected = {
        "phase": phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": assert_checkpoint()["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "source_identity_digest": manifest["source_identity_digest"],
        "prior_phase_bundle": prior_bundle(phase),
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock mismatch for {key}")
    preflight_path = HERE / f"preflight_{phase}.json"
    if not preflight_path.exists():
        raise RuntimeError("locked preflight file is missing")
    preflight = read_json(preflight_path)
    verify_self_digest(preflight, f"{phase} preflight")
    if lock.get("preflight_sha256") != sha256_path(preflight_path):
        raise RuntimeError("pre-result lock does not bind current preflight file")
    if lock.get("preflight_content_digest") != preflight.get("content_digest"):
        raise RuntimeError("pre-result lock/preflight content mismatch")
    if lock.get("rule_state") != "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION":
        raise RuntimeError("pre-result lock rule state is invalid")
    return lock


def report_availability(
    report_date: date,
    updated_date: date,
) -> tuple[datetime, str]:
    known = KNOWN_PUBLISH_DATES.get(report_date.isoformat()) == updated_date.isoformat()
    timely_friday = updated_date.weekday() == 4 and (updated_date - report_date).days <= 4
    if timely_friday and not known:
        value = datetime.combine(updated_date, datetime.min.time(), tzinfo=EASTERN).replace(
            hour=15, minute=30
        )
        return value.astimezone(timezone.utc), "NORMAL_FRIDAY_15_30_ET"
    # Archived backlog and holiday pages generally expose a date but not a
    # verified intraday timestamp. Treat the value as unavailable until that
    # entire Eastern calendar date has elapsed.
    value = datetime.combine(updated_date + timedelta(days=1), datetime.min.time(), tzinfo=EASTERN)
    return value.astimezone(timezone.utc), "CONSERVATIVE_AFTER_FULL_UPDATED_ET_DATE"


def action_date_for_reports(
    current_report: date,
    current_updated: date,
    previous_report: date,
    previous_updated: date,
) -> tuple[date, str, str]:
    current_available, current_rule = report_availability(current_report, current_updated)
    previous_available, previous_rule = report_availability(previous_report, previous_updated)
    available_at = max(current_available, previous_available)
    candidate = available_at.date()
    candidate_open = datetime.combine(candidate, datetime.min.time(), tzinfo=timezone.utc)
    action = candidate if candidate_open > available_at else candidate + timedelta(days=1)
    action_open = datetime.combine(action, datetime.min.time(), tzinfo=timezone.utc)
    if action_open <= available_at:
        raise RuntimeError("action open is not strictly after official availability")
    return action, current_rule, previous_rule


def build_observations(
    phase: str,
    reports: list[dict[str, Any]],
    prices: dict[date, float],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    start, end = PHASES[phase]
    by_action: dict[date, dict[str, Any]] = {}
    zero_signals_before_phase_filter = 0
    replaced_backlog_reports = 0
    for index in range(1, len(reports)):
        previous = reports[index - 1]
        current = reports[index]
        delta = current["net_position_share"] - previous["net_position_share"]
        signal = 1 if delta > 0 else -1 if delta < 0 else 0
        action, current_availability_rule, previous_availability_rule = action_date_for_reports(
            current["report_date"], current["updated_date"],
            previous["report_date"], previous["updated_date"],
        )
        if not (start <= action < end and action + timedelta(days=OUTCOME_DAYS) <= end):
            continue
        if signal == 0:
            zero_signals_before_phase_filter += 1
        candidate = {
            "report_date": current["report_date"],
            "previous_report_date": previous["report_date"],
            "updated_date": current["updated_date"],
            "previous_updated_date": previous["updated_date"],
            "action_date": action,
            "signal": signal,
            "net_position_share": current["net_position_share"],
            "previous_net_position_share": previous["net_position_share"],
            "delta_net_position_share": delta,
            "availability_lag_days": (max(current["updated_date"], previous["updated_date"]) - current["report_date"]).days,
            "current_availability_rule": current_availability_rule,
            "previous_availability_rule": previous_availability_rule,
        }
        existing = by_action.get(action)
        if existing is not None:
            replaced_backlog_reports += 1
            if existing["report_date"] >= candidate["report_date"]:
                continue
        by_action[action] = candidate

    eligible = [by_action[key] for key in sorted(by_action)]
    observations: list[dict[str, Any]] = []
    missing_prices: list[str] = []
    for item in eligible:
        action = item["action_date"]
        prior = action - timedelta(days=OUTCOME_DAYS)
        future = action + timedelta(days=OUTCOME_DAYS)
        if any(when not in prices for when in (prior, action, future)):
            missing_prices.append(action.isoformat())
            continue
        if item["signal"] == 0:
            continue
        action_open = prices[action]
        lag_return = action_open / prices[prior] - 1.0
        future_return = prices[future] / action_open - 1.0
        momentum_signal = 1 if lag_return > 0 else -1 if lag_return < 0 else 0
        signal = item["signal"]
        observations.append({
            "report_date": item["report_date"].isoformat(),
            "previous_report_date": item["previous_report_date"].isoformat(),
            "updated_date": item["updated_date"].isoformat(),
            "previous_updated_date": item["previous_updated_date"].isoformat(),
            "action_date": action.isoformat(),
            "availability_lag_days": item["availability_lag_days"],
            "current_availability_rule": item["current_availability_rule"],
            "previous_availability_rule": item["previous_availability_rule"],
            "net_position_share": item["net_position_share"],
            "delta_net_position_share": item["delta_net_position_share"],
            "signal": signal,
            "action_open": action_open,
            "lag7_return": lag_return,
            "future7_return": future_return,
            "signed_payoff": signal * future_return,
            "momentum_signal": momentum_signal,
            "momentum_payoff": momentum_signal * future_return,
            "always_long_payoff": future_return,
            "direction_correct": (signal > 0 and future_return > 0) or (signal < 0 and future_return < 0),
        })
    diagnostics = {
        "eligible_action_dates_after_backlog_consolidation": len(eligible),
        "zero_signal_action_dates": sum(1 for item in eligible if item["signal"] == 0),
        "nonzero_signal_coverage": (
            len(observations) / len(eligible) if eligible and not missing_prices else
            (len(observations) / len(eligible) if eligible else 0.0)
        ),
        "same_action_backlog_reports_replaced": replaced_backlog_reports,
        "missing_price_action_dates": missing_prices,
        "scored_observations": len(observations),
        "first_action_date": observations[0]["action_date"] if observations else None,
        "last_action_date": observations[-1]["action_date"] if observations else None,
        "zero_signals_encountered": zero_signals_before_phase_filter,
    }
    return observations, diagnostics


def mean(values: list[float]) -> float:
    if not values:
        raise ValueError("mean requires observations")
    return float(sum(values) / len(values))


def paired_block_bootstrap(observations: list[dict[str, Any]], phase: str) -> dict[str, Any]:
    n = len(observations)
    if n < BOOTSTRAP_BLOCK:
        raise RuntimeError("too few observations for bootstrap")
    candidate = [float(item["signed_payoff"]) for item in observations]
    momentum = [float(item["momentum_payoff"]) for item in observations]
    always_long = [float(item["always_long_payoff"]) for item in observations]
    rng = random.Random(BOOTSTRAP_SEED + PHASE_SEED_OFFSET[phase])
    positive = 0
    vs_momentum = 0
    vs_long = 0
    sample_means: list[float] = []
    for _ in range(BOOTSTRAP_DRAWS):
        indices: list[int] = []
        while len(indices) < n:
            start = rng.randrange(n)
            indices.extend((start + offset) % n for offset in range(BOOTSTRAP_BLOCK))
        indices = indices[:n]
        candidate_mean = sum(candidate[index] for index in indices) / n
        momentum_mean = sum(momentum[index] for index in indices) / n
        long_mean = sum(always_long[index] for index in indices) / n
        sample_means.append(candidate_mean)
        positive += candidate_mean > 0
        vs_momentum += candidate_mean > momentum_mean
        vs_long += candidate_mean > long_mean
    ordered = sorted(sample_means)
    lower_index = int(math.floor(0.025 * (BOOTSTRAP_DRAWS - 1)))
    upper_index = int(math.ceil(0.975 * (BOOTSTRAP_DRAWS - 1)))
    return {
        "method": "paired_circular_moving_block",
        "block_observations": BOOTSTRAP_BLOCK,
        "draws": BOOTSTRAP_DRAWS,
        "seed": BOOTSTRAP_SEED + PHASE_SEED_OFFSET[phase],
        "probability_mean_signed_gt_zero": positive / BOOTSTRAP_DRAWS,
        "probability_mean_signed_gt_momentum": vs_momentum / BOOTSTRAP_DRAWS,
        "probability_mean_signed_gt_always_long": vs_long / BOOTSTRAP_DRAWS,
        "mean_signed_bootstrap_95_interval": [ordered[lower_index], ordered[upper_index]],
    }


def hac_regression(observations: list[dict[str, Any]]) -> dict[str, Any]:
    y = np.asarray([item["future7_return"] for item in observations], dtype=float)
    x = np.asarray([[item["lag7_return"], item["signal"]] for item in observations], dtype=float)
    design = sm.add_constant(x, has_constant="add")
    fit = sm.OLS(y, design).fit(cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS})
    return {
        "formula": "future7_return ~ const + lag7_return + signal",
        "covariance": "Newey-West HAC",
        "maxlags": HAC_LAGS,
        "nobs": int(fit.nobs),
        "r_squared": float(fit.rsquared),
        "coefficients": {
            "const": float(fit.params[0]),
            "lag7_return": float(fit.params[1]),
            "signal": float(fit.params[2]),
        },
        "t_statistics": {
            "const": float(fit.tvalues[0]),
            "lag7_return": float(fit.tvalues[1]),
            "signal": float(fit.tvalues[2]),
        },
        "p_values": {
            "const": float(fit.pvalues[0]),
            "lag7_return": float(fit.pvalues[1]),
            "signal": float(fit.pvalues[2]),
        },
    }


def calculate_metrics(observations: list[dict[str, Any]], phase: str) -> dict[str, Any]:
    if not observations:
        raise RuntimeError("no scoreable observations")
    signed = [float(item["signed_payoff"]) for item in observations]
    momentum = [float(item["momentum_payoff"]) for item in observations]
    always_long = [float(item["always_long_payoff"]) for item in observations]
    future = [float(item["future7_return"]) for item in observations]
    positive_signals = sum(item["signal"] > 0 for item in observations)
    negative_signals = sum(item["signal"] < 0 for item in observations)
    trim_count = max(1, math.ceil(0.05 * len(observations)))
    keep_indices = sorted(range(len(observations)), key=lambda index: abs(future[index]))[:-trim_count]
    trimmed_signed = [signed[index] for index in keep_indices]
    annual: dict[str, dict[str, Any]] = {}
    for year in sorted({item["action_date"][:4] for item in observations}):
        rows = [item for item in observations if item["action_date"].startswith(year)]
        annual[year] = {
            "observations": len(rows),
            "mean_signed_payoff": mean([float(item["signed_payoff"]) for item in rows]),
            "directional_accuracy": mean([1.0 if item["direction_correct"] else 0.0 for item in rows]),
            "mean_always_long_payoff": mean([float(item["always_long_payoff"]) for item in rows]),
        }
    top_contributions = sorted(signed, reverse=True)[: min(10, len(signed))]
    positive_total = sum(value for value in signed if value > 0)
    metrics = {
        "scored_observations": len(observations),
        "positive_signals": positive_signals,
        "negative_signals": negative_signals,
        "minority_signal_share": min(positive_signals, negative_signals) / len(observations),
        "mean_signed_payoff": mean(signed),
        "directional_accuracy": mean([1.0 if item["direction_correct"] else 0.0 for item in observations]),
        "mean_momentum_payoff": mean(momentum),
        "mean_always_long_payoff": mean(always_long),
        "mean_signed_advantage_vs_momentum": mean(signed) - mean(momentum),
        "mean_signed_advantage_vs_always_long": mean(signed) - mean(always_long),
        "tail_trim": {
            "removed_observations": trim_count,
            "rule": "largest absolute future7_return",
            "mean_signed_payoff": mean(trimmed_signed),
        },
        "top_10_positive_contribution_share": (
            sum(value for value in top_contributions if value > 0) / positive_total
            if positive_total > 0 else None
        ),
        "positive_calendar_years": sum(item["mean_signed_payoff"] > 0 for item in annual.values()),
        "annual": annual,
        "hac_regression": hac_regression(observations),
        "bootstrap": paired_block_bootstrap(observations, phase),
    }
    return metrics


def command_analyze(args: argparse.Namespace) -> None:
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    quality, reports, prices, manifest = preflight_quality(args.phase)
    lock = validate_lock(args.phase, manifest)
    observations, observation_diagnostics = build_observations(args.phase, reports, prices)
    metrics = calculate_metrics(observations, args.phase)
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "phase": args.phase,
        "predictor_id": checkpoint["predictor_id"],
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{args.phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "pre_result_lock_sha256": sha256_path(HERE / f"pre_result_lock_{args.phase}.json"),
        "pre_result_lock_content_digest": lock["content_digest"],
        "prior_phase_bundle": prior,
        "data_quality": quality,
        "observation_diagnostics": observation_diagnostics,
        "metrics": metrics,
        "observations_digest": canonical_digest(observations),
        "observations": observations,
        "interpretation_scope": "predictive gross directional payoffs; not an account or strategy backtest",
        "product_effects": "NONE",
    }
    allowed_outputs = {f"{args.phase}.json", f"{args.phase}_replay.json"}
    if args.output not in allowed_outputs:
        raise RuntimeError(f"output must be one of {sorted(allowed_outputs)}")
    output = HERE / args.output
    if output.exists() or (HERE / f"{args.phase}_gate.json").exists():
        raise RuntimeError("result or gate already exists; refusing evidence overwrite")
    write_json(output, payload)
    result = read_json(output)
    print(json.dumps({
        "phase": args.phase,
        "scored": metrics["scored_observations"],
        "mean_signed": metrics["mean_signed_payoff"],
        "accuracy": metrics["directional_accuracy"],
        "hac_signal_t": metrics["hac_regression"]["t_statistics"]["signal"],
        "content_digest": result["content_digest"],
    }))


def command_qualify(args: argparse.Namespace) -> None:
    assert_checkpoint()
    prior = prior_bundle(args.phase)
    gate_path = HERE / f"{args.phase}_gate.json"
    if gate_path.exists():
        raise RuntimeError("phase gate already exists; refusing evidence overwrite")
    result_path = HERE / f"{args.phase}.json"
    replay_path = HERE / f"{args.phase}_replay.json"
    result = read_json(result_path)
    replay = read_json(replay_path)
    verify_self_digest(result, f"{args.phase} result")
    verify_self_digest(replay, f"{args.phase} replay")
    if result.get("content_digest") != replay.get("content_digest"):
        raise RuntimeError("main/replay content digests differ")
    if result.get("observations_digest") != replay.get("observations_digest"):
        raise RuntimeError("main/replay observation digests differ")
    manifest = verify_manifest(args.phase)
    lock = validate_lock(args.phase, manifest)
    expected_identity = {
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": assert_checkpoint()["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{args.phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "pre_result_lock_sha256": sha256_path(HERE / f"pre_result_lock_{args.phase}.json"),
        "pre_result_lock_content_digest": lock["content_digest"],
        "prior_phase_bundle": prior,
    }
    for label, value in (("result", result), ("replay", replay)):
        for key, expected in expected_identity.items():
            if value.get(key) != expected:
                raise RuntimeError(f"{label} identity mismatch for {key}")

    metrics = result["metrics"]
    bootstrap = metrics["bootstrap"]
    regression = metrics["hac_regression"]
    threshold = GATES[args.phase]
    checks = {
        "data_quality": result["data_quality"]["status"] == "PASS",
        "official_availability_page_coverage": result["data_quality"]["official_availability_page_coverage"] == 1.0,
        "minimum_scored": metrics["scored_observations"] >= threshold["minimum_scored"],
        "nonzero_signal_coverage": (
            result["observation_diagnostics"]["nonzero_signal_coverage"] >= threshold["minimum_nonzero_coverage"]
        ),
        "minority_signal_share": metrics["minority_signal_share"] >= threshold["minimum_minority_signal_share"],
        "mean_signed_payoff": metrics["mean_signed_payoff"] >= threshold["minimum_mean_signed"],
        "directional_accuracy": metrics["directional_accuracy"] >= threshold["minimum_accuracy"],
        "hac_signal_coefficient": regression["coefficients"]["signal"] > 0,
        "hac_signal_t": regression["t_statistics"]["signal"] >= threshold["minimum_hac_t"],
        "bootstrap_positive": (
            bootstrap["probability_mean_signed_gt_zero"] >= threshold["minimum_bootstrap_positive"]
        ),
        "strictly_better_than_momentum_mean": metrics["mean_signed_advantage_vs_momentum"] > 0,
        "bootstrap_better_than_momentum": (
            bootstrap["probability_mean_signed_gt_momentum"] >= threshold["minimum_bootstrap_vs_momentum"]
        ),
        "strictly_better_than_always_long_mean": metrics["mean_signed_advantage_vs_always_long"] > 0,
        "bootstrap_better_than_always_long": (
            bootstrap["probability_mean_signed_gt_always_long"] >= threshold["minimum_bootstrap_vs_long"]
        ),
        "tail_trimmed_positive": metrics["tail_trim"]["mean_signed_payoff"] > 0,
        "positive_calendar_years": metrics["positive_calendar_years"] >= threshold["minimum_positive_years"],
    }
    passed = all(checks.values())
    if result["data_quality"]["status"] != "PASS":
        status = "INSUFFICIENT_EVIDENCE_STOP"
    else:
        status = "PASS" if passed else "DOES_NOT_SUPPORT_STOP"
    gate = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "phase": args.phase,
        "status": status,
        "qualification_status": (
            "SUPPORTS_PREDICTIVE_CANDIDATE" if passed and args.phase == "confirmation"
            else f"PASSED_{args.phase.upper()}_GATE" if passed
            else status
        ),
        "holdout_authorized": passed and args.phase != "confirmation",
        "thresholds": threshold,
        "checks": checks,
        "failed_checks": [name for name, passed_check in checks.items() if not passed_check],
        "input_sha256": sha256_path(result_path),
        "input_content_digest": result["content_digest"],
        "replay_sha256": sha256_path(replay_path),
        "replay_content_digest": replay["content_digest"],
        "observations_digest": result["observations_digest"],
        **expected_identity,
        "product_effects": "NONE",
    }
    write_json(gate_path, gate)
    written = read_json(gate_path)
    print(json.dumps({
        "phase": args.phase,
        "status": status,
        "failed_checks": gate["failed_checks"],
        "content_digest": written["content_digest"],
    }))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    checkpoint = subparsers.add_parser("checkpoint")
    checkpoint.set_defaults(func=command_checkpoint)
    for name, func in (
        ("fetch", command_fetch),
        ("preflight", command_preflight),
        ("lock", command_lock),
        ("qualify", command_qualify),
    ):
        command = subparsers.add_parser(name)
        command.add_argument("--phase", choices=sorted(PHASES), required=True)
        command.set_defaults(func=func)
    analyze = subparsers.add_parser("analyze")
    analyze.add_argument("--phase", choices=sorted(PHASES), required=True)
    analyze.add_argument("--output", required=True)
    analyze.set_defaults(func=command_analyze)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
