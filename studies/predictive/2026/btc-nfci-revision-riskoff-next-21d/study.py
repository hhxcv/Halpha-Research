from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import platform
import random
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, time as datetime_time, timedelta, timezone
from html.parser import HTMLParser
import os
from pathlib import Path
from typing import Any, Iterable, Sequence
from zoneinfo import ZoneInfo

import numpy as np
import requests
import scipy
import statsmodels
import statsmodels.api as sm


HERE = Path(__file__).resolve().parent
BASELINE_COMMIT = "60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92"
DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-nfci-revision-riskoff-next-21d/2026-07-23-v1"
ALFRED_DOWNLOAD_URL = "https://alfred.stlouisfed.org/series/downloaddata?seid=NFCI"
FRED_VIX_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS"
COINBASE_CANDLES_URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
EASTERN = ZoneInfo("America/New_York")
HAC_LAGS = 3
BOOTSTRAP_DRAWS = 5_000
BOOTSTRAP_BLOCK = 4
FEATURES = ["x", "current_level", "log_vix", "vix_delta5", "btc_mom21"]
REQUIREMENTS_PATH = HERE.parents[3] / "requirements.txt"
TECHNICAL_CHANGE_VINTAGES = {
    date(2021, 12, 22), date(2022, 8, 3), date(2023, 2, 15),
    date(2023, 3, 22), date(2023, 8, 16), date(2023, 9, 27),
    date(2023, 12, 28), date(2024, 5, 8), date(2025, 6, 4),
}


@dataclass(frozen=True)
class Phase:
    name: str
    action_start: date
    target_end: date
    vintage_start: date
    vintage_end: date
    observation_start: date
    observation_end: date
    eras: tuple[tuple[str, date, date], ...]
    audits: tuple[date, ...]
    minimum_rows: int
    seed: int


PHASES = {
    "development_replay": Phase(
        "development_replay", date(2021, 1, 1), date(2024, 1, 11),
        date(2020, 12, 30), date(2023, 12, 20),
        date(2020, 11, 1), date(2023, 12, 15),
        (("2021", date(2021, 1, 1), date(2022, 1, 1)),
         ("2022_to_etf", date(2022, 1, 1), date(2024, 1, 11))),
        (date(2020, 12, 30), date(2021, 12, 22), date(2022, 8, 3), date(2023, 12, 20)),
        140, 20260723,
    ),
    "post_etf_replay": Phase(
        "post_etf_replay", date(2024, 1, 11), date(2026, 7, 22),
        date(2024, 1, 4), date(2026, 6, 24),
        date(2023, 12, 1), date(2026, 6, 19),
        (("2024_etf", date(2024, 1, 11), date(2025, 1, 1)),
         ("2025_to_cutoff", date(2025, 1, 1), date(2026, 7, 23))),
        (date(2024, 1, 4), date(2024, 5, 8), date(2025, 6, 4), date(2026, 6, 24)),
        100, 20261723,
    ),
}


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


def semantic_source_entry(entry: dict[str, Any]) -> dict[str, Any]:
    ignored = {"relative_path"}
    source = str(entry.get("source", ""))
    if source.startswith("alfred_nfci_type2"):
        ignored.update({"transport_sha256", "bytes"})
    elif source == "alfred_nfci_vintage_listing":
        ignored.update({"sha256", "bytes"})
    return {key: value for key, value in entry.items() if key not in ignored}


def source_identity_payload(entries: Sequence[dict[str, Any]], alfred_merged_table_sha256: str) -> dict[str, Any]:
    return {
        "entries": [semantic_source_entry(entry) for entry in entries],
        "alfred_merged_table_sha256": alfred_merged_table_sha256,
    }


def write_json(path: Path, value: dict[str, Any]) -> None:
    payload = dict(value)
    payload["content_digest"] = canonical_digest(stable_payload(payload))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_self_digest(value: dict[str, Any], label: str) -> None:
    if value.get("content_digest") != canonical_digest(stable_payload(value)):
        raise RuntimeError(f"{label} content digest mismatch")


def phase_for(name: str) -> Phase:
    return PHASES[name]


def parse_date(value: str) -> date:
    return date.fromisoformat(value[:10])


def daterange(start: date, end_inclusive: date) -> Iterable[date]:
    cursor = start
    while cursor <= end_inclusive:
        yield cursor
        cursor += timedelta(days=1)


def http_get(url: str, *, timeout: int = 60, attempts: int = 4) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Halpha-research/1.0"})
    error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            error = exc
            if attempt + 1 < attempts:
                time.sleep(0.75 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}: {error}")


def http_post(url: str, parameters: Sequence[tuple[str, str]], *, timeout: int = 120) -> bytes:
    try:
        response = requests.post(
            url,
            data=list(parameters),
            timeout=timeout,
        )
    except requests.Timeout as exc:
        raise TimeoutError(f"POST timed out: {url}") from exc
    except requests.ConnectionError as exc:
        raise urllib.error.URLError(f"POST connection failed: {url}: {exc}") from exc
    except requests.RequestException as exc:
        raise urllib.error.URLError(f"POST transport failed: {url}: {exc}") from exc
    if response.status_code >= 400:
        raise urllib.error.HTTPError(
            url, response.status_code, response.reason, response.headers, None
        )
    return response.content


def write_bytes_atomic(path: Path, raw: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".partial")
    temporary.write_bytes(raw)
    temporary.replace(path)


def command_checkpoint(_args: argparse.Namespace) -> None:
    output = HERE / "checkpoint.json"
    if output.exists():
        raise RuntimeError("checkpoint already exists; refusing overwrite")
    frozen = ["README.md", "sources.md", "preregistration.md", "study.py"]
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "baseline_commit": BASELINE_COMMIT,
        "research_kind": "PREDICTIVE",
        "predictor_id": "RESEARCH_BTC_NFCI_REALTIME_REVISION_NEXT21D_2026",
        "question": (
            "Does the continuous real-time revision to NFCI T-1 predict lower next-21-day "
            "BTC-USD returns after the next actionable open beyond the frozen controls?"
        ),
        "phases": {name: {
            "action_start": phase.action_start.isoformat(),
            "target_end": phase.target_end.isoformat(),
            "vintage_start": phase.vintage_start.isoformat(),
            "vintage_end": phase.vintage_end.isoformat(),
            "observation_start": phase.observation_start.isoformat(),
            "observation_end": phase.observation_end.isoformat(),
            "eras": [[label, start.isoformat(), end.isoformat()] for label, start, end in phase.eras],
            "minimum_rows": phase.minimum_rows,
            "seed": phase.seed,
        } for name, phase in PHASES.items()},
        "model": "R21_simple ~ const + x + current_level + log_vix + vix_delta5 + btc_mom21",
        "hac_maxlags": HAC_LAGS,
        "bootstrap": {"draws": BOOTSTRAP_DRAWS, "block_rows": BOOTSTRAP_BLOCK, "joint_within_era": True},
        "gates": {
            "beta_x_max": -0.05, "hac_t_max": -1.65, "bootstrap_p95_max_exclusive": 0.0,
            "each_era_beta_max_exclusive": 0.0, "each_loyo_beta_max_exclusive": 0.0,
            "influence_block_beta_max": -0.025, "minimum_robustness_rows": 40,
        },
        "data_root": str(DATA_ROOT),
        "frozen_file_sha256": {name: sha256_path(HERE / name) for name in frozen},
        "attempts_sha256_before_outcomes": sha256_path(HERE / "attempts.md"),
        "requirements_sha256": sha256_path(REQUIREMENTS_PATH),
        "environment": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "requests": requests.__version__,
            "scipy": scipy.__version__,
            "statsmodels": statsmodels.__version__,
        },
        "stage_order": ["development_replay", "post_etf_replay"],
        "stage_open_rule": "post_etf_replay only after development_replay PASS",
        "evidence_design": "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT",
        "product_effects": "NONE",
    }
    write_json(output, payload)
    print(json.dumps({"checkpoint": str(output), "content_digest": read_json(output)["content_digest"]}))


def assert_checkpoint() -> dict[str, Any]:
    path = HERE / "checkpoint.json"
    checkpoint = read_json(path)
    verify_self_digest(checkpoint, "checkpoint")
    if checkpoint.get("baseline_commit") != BASELINE_COMMIT:
        raise RuntimeError("baseline commit mismatch")
    checks = {name: sha256_path(HERE / name) == expected for name, expected in checkpoint["frozen_file_sha256"].items()}
    if not all(checks.values()):
        raise RuntimeError(f"frozen file identity mismatch: {checks}")
    if checkpoint.get("data_root") != str(DATA_ROOT):
        raise RuntimeError("cache-root identity mismatch")
    if checkpoint.get("requirements_sha256") != sha256_path(REQUIREMENTS_PATH):
        raise RuntimeError("research dependency lock mismatch")
    environment = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "requests": requests.__version__,
        "scipy": scipy.__version__,
        "statsmodels": statsmodels.__version__,
    }
    if checkpoint.get("environment") != environment:
        raise RuntimeError("research runtime version mismatch")
    return checkpoint


def prior_phase_bundle(phase: str) -> dict[str, str] | None:
    if phase == "development_replay":
        return None
    gate_path = HERE / "development_replay_gate.json"
    result_path = HERE / "development_replay.json"
    replay_path = HERE / "development_replay_replay.json"
    for path in (gate_path, result_path, replay_path):
        if not path.exists():
            raise RuntimeError("post_etf_replay remains sealed: development evidence bundle is incomplete")
    gate, result, replay = map(read_json, (gate_path, result_path, replay_path))
    for label, payload in (("gate", gate), ("result", result), ("replay", replay)):
        verify_self_digest(payload, f"development {label}")
    if gate.get("status") != "PASS" or gate.get("next_phase_authorized") is not True:
        raise RuntimeError("post_etf_replay remains sealed: development did not pass")
    if result.get("content_digest") != replay.get("content_digest"):
        raise RuntimeError("development main/replay mismatch")
    if gate.get("input_sha256") != sha256_path(result_path) or gate.get("replay_sha256") != sha256_path(replay_path):
        raise RuntimeError("development gate evidence binding mismatch")
    return {
        "gate_sha256": sha256_path(gate_path),
        "gate_content_digest": gate["content_digest"],
        "result_sha256": sha256_path(result_path),
        "result_content_digest": result["content_digest"],
    }


def alfred_parameters(phase: Phase, vintages: Sequence[date]) -> list[tuple[str, str]]:
    parameters = [
        ("form[units]", "lin"),
        ("form[obs_start_date]", phase.observation_start.isoformat()),
        ("form[obs_end_date]", phase.observation_end.isoformat()),
    ]
    parameters.extend(("form[selected_vintage_dates][]", item.isoformat()) for item in vintages)
    parameters.extend([
        ("form[entered_vintage_dates]", ""),
        ("form[file_type]", "2"),
        ("form[file_format]", "csv"),
        ("form[download_data]", "Download data"),
    ])
    return parameters


class AlfredVintageSelectParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_target = False
        self.values: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "select" and attributes.get("name") == "form[selected_vintage_dates][]":
            self.in_target = True
        elif tag == "option" and self.in_target and attributes.get("value"):
            self.values.append(str(attributes["value"]))

    def handle_endtag(self, tag: str) -> None:
        if tag == "select" and self.in_target:
            self.in_target = False


def fetch_alfred_vintage_listing(phase: Phase, phase_cache: Path) -> tuple[list[date], dict[str, Any]]:
    raw = http_get(ALFRED_DOWNLOAD_URL)
    parser = AlfredVintageSelectParser()
    parser.feed(raw.decode("utf-8", errors="replace"))
    parsed: list[date] = []
    for value in parser.values:
        try:
            parsed.append(parse_date(value))
        except ValueError:
            continue
    listed = sorted({item for item in parsed if phase.vintage_start <= item <= phase.vintage_end})
    if not listed or listed[0] != phase.vintage_start or listed[-1] != phase.vintage_end:
        raise RuntimeError("ALFRED listing does not cover the frozen phase vintage endpoints")
    if any(item.weekday() not in {2, 3} for item in listed):
        raise RuntimeError("ALFRED listing contains a non-Wednesday/Thursday phase vintage")
    relative = Path("alfred") / "download_page.html"
    write_bytes_atomic(phase_cache / relative, raw)
    entry = {
        "source": "alfred_nfci_vintage_listing", "url": ALFRED_DOWNLOAD_URL,
        "request_method": "GET", "normalized_parameters": [["seid", "NFCI"]],
        "relative_path": relative.as_posix(), "sha256": sha256_bytes(raw), "bytes": len(raw),
        "phase_vintage_dates": [item.isoformat() for item in listed],
        "phase_vintage_dates_digest": canonical_digest([item.isoformat() for item in listed]),
    }
    return listed, entry


def parse_alfred_column(value: str) -> date | None:
    cleaned = value.strip().replace("NFCI_", "").replace("NFCI", "").strip(" _")
    for candidate in (cleaned, cleaned.replace("_", "-")):
        try:
            return date.fromisoformat(candidate)
        except ValueError:
            pass
    digits = "".join(character for character in cleaned if character.isdigit())
    if len(digits) == 8:
        return date(int(digits[:4]), int(digits[4:6]), int(digits[6:]))
    return None


def parse_alfred_zip(raw: bytes) -> tuple[dict[date, dict[date, float]], list[dict[str, Any]]]:
    snapshots: dict[date, dict[date, float]] = {}
    members: list[dict[str, Any]] = []
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        csv_names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        if not csv_names:
            raise RuntimeError("ALFRED ZIP contains no CSV member")
        for name in sorted(archive.namelist()):
            member_raw = archive.read(name)
            members.append({"name": name, "bytes": len(member_raw), "sha256": sha256_bytes(member_raw)})
            if name not in csv_names:
                continue
            text = member_raw.decode("utf-8-sig")
            reader = csv.reader(io.StringIO(text))
            try:
                header = next(reader)
            except StopIteration as exc:
                raise RuntimeError(f"empty ALFRED CSV member: {name}") from exc
            if len(header) < 2:
                raise RuntimeError(f"ALFRED CSV lacks vintage columns: {name}")
            columns = [parse_alfred_column(item) for item in header[1:]]
            if any(item is None for item in columns):
                raise RuntimeError(f"unrecognized ALFRED vintage header: {header[1:]}")
            if len(set(columns)) != len(columns):
                raise RuntimeError("duplicate ALFRED vintage columns in one member")
            for vintage in columns:
                assert vintage is not None
                snapshots.setdefault(vintage, {})
            for row in reader:
                if not row or not row[0].strip():
                    continue
                observation = parse_date(row[0].strip())
                padded = row[1:] + [""] * max(0, len(columns) - len(row[1:]))
                for vintage, raw_value in zip(columns, padded, strict=True):
                    assert vintage is not None
                    value = raw_value.strip()
                    if value in {"", ".", "NA", "NaN"}:
                        continue
                    number = float(value)
                    if not math.isfinite(number):
                        raise RuntimeError("non-finite ALFRED value")
                    if observation in snapshots[vintage]:
                        raise RuntimeError(f"duplicate ALFRED observation for vintage {vintage}: {observation}")
                    snapshots[vintage][observation] = number
    if not snapshots:
        raise RuntimeError("ALFRED ZIP produced no vintage snapshots")
    return snapshots, members


def merge_snapshots(target: dict[date, dict[date, float]], incoming: dict[date, dict[date, float]]) -> None:
    for vintage, values in incoming.items():
        if vintage in target and target[vintage] != values:
            raise RuntimeError(f"conflicting duplicate ALFRED vintage {vintage}")
        target[vintage] = values


def canonical_snapshot_digest(snapshots: dict[date, dict[date, float]]) -> str:
    rows = [
        [vintage.isoformat(), observation.isoformat(), format(value, ".17g")]
        for vintage in sorted(snapshots)
        for observation, value in sorted(snapshots[vintage].items())
    ]
    return canonical_digest(rows)


def fetch_alfred_range(
    phase: Phase, vintages: Sequence[date], phase_cache: Path, entries: list[dict[str, Any]], depth: int = 0,
) -> dict[date, dict[date, float]]:
    if not vintages:
        raise RuntimeError("empty ALFRED vintage request")
    start, end = vintages[0], vintages[-1]
    parameters = alfred_parameters(phase, vintages)
    try:
        raw = http_post(ALFRED_DOWNLOAD_URL, parameters)
        snapshots, members = parse_alfred_zip(raw)
    except urllib.error.HTTPError as exc:
        if 400 <= exc.code < 500 and exc.code != 429:
            raise RuntimeError(f"ALFRED rejected request {start}/{end}: HTTP {exc.code}") from exc
        if len(vintages) <= 1 or depth >= 12:
            raise RuntimeError(f"ALFRED range failed at irreducible span {start}/{end}: {exc}") from exc
        midpoint = len(vintages) // 2
        left = fetch_alfred_range(phase, vintages[:midpoint], phase_cache, entries, depth + 1)
        right = fetch_alfred_range(phase, vintages[midpoint:], phase_cache, entries, depth + 1)
        merge_snapshots(left, right)
        return left
    except (urllib.error.URLError, TimeoutError) as exc:
        if len(vintages) <= 1 or depth >= 12:
            raise RuntimeError(f"ALFRED range failed at irreducible span {start}/{end}: {exc}") from exc
        midpoint = len(vintages) // 2
        left = fetch_alfred_range(phase, vintages[:midpoint], phase_cache, entries, depth + 1)
        right = fetch_alfred_range(phase, vintages[midpoint:], phase_cache, entries, depth + 1)
        merge_snapshots(left, right)
        return left
    except (zipfile.BadZipFile, RuntimeError, UnicodeDecodeError, ValueError) as exc:
        raise RuntimeError(f"ALFRED returned invalid content for {start}/{end}: {exc}") from exc
    if set(snapshots) != set(vintages):
        missing = sorted(set(vintages) - set(snapshots))
        unexpected = sorted(set(snapshots) - set(vintages))
        raise RuntimeError(f"ALFRED columns differ from exact request; missing={missing[:3]}, unexpected={unexpected[:3]}")
    relative = Path("alfred") / f"NFCI_type2_{start}_{end}.zip"
    path = phase_cache / relative
    write_bytes_atomic(path, raw)
    entries.append({
        "source": "alfred_nfci_type2_chunk",
        "url": ALFRED_DOWNLOAD_URL,
        "request_method": "POST",
        "normalized_parameters": parameters,
        "relative_path": relative.as_posix(),
        "transport_sha256": sha256_bytes(raw),
        "bytes": len(raw),
        "members": members,
        "vintage_dates": [item.isoformat() for item in sorted(snapshots)],
        "normalized_table_sha256": canonical_snapshot_digest(snapshots),
    })
    return snapshots


def fetch_alfred(phase: Phase, phase_cache: Path) -> tuple[dict[date, dict[date, float]], list[dict[str, Any]], list[dict[str, Any]]]:
    vintages, listing_entry = fetch_alfred_vintage_listing(phase, phase_cache)
    entries: list[dict[str, Any]] = [listing_entry]
    merged: dict[date, dict[date, float]] = {}
    for offset in range(0, len(vintages), 32):
        merge_snapshots(merged, fetch_alfred_range(phase, vintages[offset:offset + 32], phase_cache, entries))
    audits: list[dict[str, Any]] = []
    for vintage in phase.audits:
        audit_entries: list[dict[str, Any]] = []
        audit = fetch_alfred_range(phase, [vintage], phase_cache, audit_entries)
        if set(audit) != {vintage}:
            raise RuntimeError(f"audit request did not return exactly {vintage}")
        if vintage not in merged or audit[vintage] != merged[vintage]:
            raise RuntimeError(f"ALFRED duplicate full-vintage audit mismatch: {vintage}")
        entry = audit_entries[0]
        entry["source"] = "alfred_nfci_type2_audit"
        entry["audit_vintage"] = vintage.isoformat()
        entries.append(entry)
        audits.append({
            "vintage": vintage.isoformat(), "exact_match": True,
            "snapshot_sha256": canonical_snapshot_digest({vintage: audit[vintage]}),
        })
    returned = sorted(merged)
    if returned != vintages:
        raise RuntimeError("merged ALFRED vintages do not exactly match the bound listing")
    return merged, entries, audits


def parse_fred_vix(raw: bytes) -> dict[date, float]:
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if not reader.fieldnames:
        raise RuntimeError("FRED VIX response lacks a header")
    date_columns = [item for item in reader.fieldnames if item.lower() in {"date", "observation_date"}]
    if len(date_columns) != 1:
        raise RuntimeError("FRED VIX response lacks one unambiguous date column")
    date_column = date_columns[0]
    value_columns = [item for item in reader.fieldnames if item != date_column]
    if len(value_columns) != 1:
        raise RuntimeError("FRED VIX response has ambiguous value column")
    values: dict[date, float] = {}
    for row in reader:
        when = parse_date(row[date_column])
        raw_value = row[value_columns[0]].strip()
        if raw_value in {"", "."}:
            continue
        value = float(raw_value)
        if not math.isfinite(value) or value <= 0:
            raise RuntimeError("FRED VIX contains invalid value")
        if when in values:
            raise RuntimeError("FRED VIX contains duplicate valid observation")
        values[when] = value
    if not values:
        raise RuntimeError("FRED VIX contains no valid observations")
    return values


def fetch_vix(phase: Phase, phase_cache: Path) -> tuple[dict[date, float], dict[str, Any]]:
    start = phase.action_start - timedelta(days=21)
    end = phase.vintage_end
    parameters = {"id": "VIXCLS", "cosd": start.isoformat(), "coed": end.isoformat()}
    url = FRED_VIX_URL + "&" + urllib.parse.urlencode({"cosd": parameters["cosd"], "coed": parameters["coed"]})
    raw = http_get(url)
    values = parse_fred_vix(raw)
    relative = Path("fred") / f"VIXCLS_{start}_{end}.csv"
    path = phase_cache / relative
    write_bytes_atomic(path, raw)
    entry = {
        "source": "fred_vixcls", "url": url, "request_method": "GET",
        "normalized_parameters": sorted(parameters.items()), "relative_path": relative.as_posix(),
        "sha256": sha256_bytes(raw), "bytes": len(raw), "valid_rows": len(values),
        "normalized_table_sha256": canonical_digest([[key.isoformat(), format(value, ".17g")] for key, value in sorted(values.items())]),
    }
    return values, entry


def coinbase_chunks(start: date, end_inclusive: date) -> Iterable[tuple[date, date]]:
    cursor = start
    final_exclusive = end_inclusive + timedelta(days=1)
    while cursor < final_exclusive:
        end = min(cursor + timedelta(days=250), final_exclusive)
        yield cursor, end
        cursor = end


def parse_coinbase_candles(raw: bytes, start: date, end: date) -> dict[date, float]:
    payload = json.loads(raw)
    if not isinstance(payload, list):
        raise RuntimeError("Coinbase candles response is not a list")
    values: dict[date, float] = {}
    for row in payload:
        if not isinstance(row, list) or len(row) < 4:
            raise RuntimeError("malformed Coinbase candle")
        timestamp = int(row[0])
        when = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        if when.time() != datetime_time.min:
            raise RuntimeError("Coinbase daily candle is not aligned to UTC 00:00")
        if not start <= when.date() < end:
            continue
        value = float(row[3])
        if not math.isfinite(value) or value <= 0:
            raise RuntimeError("Coinbase candle has invalid open")
        if when.date() in values:
            raise RuntimeError("duplicate Coinbase candle")
        values[when.date()] = value
    return values


def fetch_coinbase(phase: Phase, phase_cache: Path) -> tuple[dict[date, float], list[dict[str, Any]]]:
    start = phase.action_start - timedelta(days=21)
    end_inclusive = phase.target_end
    merged: dict[date, float] = {}
    entries: list[dict[str, Any]] = []
    for chunk_start, chunk_end in coinbase_chunks(start, end_inclusive):
        parameters = {
            "granularity": "86400",
            "start": datetime.combine(chunk_start, datetime_time.min, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
            "end": datetime.combine(chunk_end, datetime_time.min, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        url = COINBASE_CANDLES_URL + "?" + urllib.parse.urlencode(parameters)
        raw = http_get(url)
        values = parse_coinbase_candles(raw, chunk_start, chunk_end)
        for when, value in values.items():
            if when in merged and merged[when] != value:
                raise RuntimeError("conflicting Coinbase value across chunks")
            merged[when] = value
        relative = Path("coinbase") / f"BTC-USD_1d_{chunk_start}_{chunk_end}-exclusive.json"
        path = phase_cache / relative
        write_bytes_atomic(path, raw)
        entries.append({
            "source": "coinbase_exchange_btcusd_candles", "url": url, "request_method": "GET",
            "normalized_parameters": sorted(parameters.items()), "relative_path": relative.as_posix(),
            "sha256": sha256_bytes(raw), "bytes": len(raw), "retained_rows": len(values),
            "normalized_table_sha256": canonical_digest([[key.isoformat(), format(value, ".17g")] for key, value in sorted(values.items())]),
        })
    required = list(daterange(start, end_inclusive))
    missing = [item for item in required if item not in merged]
    if missing:
        raise RuntimeError(f"Coinbase daily-open coverage has gaps: {missing[:5]}")
    return merged, entries


def command_fetch(args: argparse.Namespace) -> None:
    checkpoint = assert_checkpoint()
    prior = prior_phase_bundle(args.phase)
    output = HERE / f"source_manifest_{args.phase}.json"
    if output.exists() or any((HERE / name).exists() for name in (
        f"preflight_{args.phase}.json", f"pre_result_lock_{args.phase}.json", f"{args.phase}.json", f"{args.phase}_gate.json",
    )):
        raise RuntimeError("phase source or later evidence already exists; refusing overwrite")
    phase = phase_for(args.phase)
    phase_cache = DATA_ROOT / args.phase
    snapshots, alfred_entries, audits = fetch_alfred(phase, phase_cache)
    _vix, vix_entry = fetch_vix(phase, phase_cache)
    _prices, coinbase_entries = fetch_coinbase(phase, phase_cache)
    entries = [*alfred_entries, vix_entry, *coinbase_entries]
    merged_table_sha256 = canonical_snapshot_digest(snapshots)
    source_identity = source_identity_payload(entries, merged_table_sha256)
    payload = {
        "schema_version": 1, "generated_at_utc": utc_now(), "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": sha256_path(Path(__file__)), "prior_phase_bundle": prior,
        "data_root": str(DATA_ROOT), "entries": entries, "alfred_audits": audits,
        "alfred_vintage_dates": [item.isoformat() for item in sorted(snapshots)],
        "alfred_merged_table_sha256": merged_table_sha256,
        "source_identity_digest": canonical_digest(source_identity),
        "product_effects": "NONE",
    }
    write_json(output, payload)
    print(json.dumps({"phase": args.phase, "vintages": len(snapshots), "entries": len(entries), "content_digest": read_json(output)["content_digest"]}))


def verify_manifest(phase_name: str) -> dict[str, Any]:
    path = HERE / f"source_manifest_{phase_name}.json"
    manifest = read_json(path)
    verify_self_digest(manifest, f"{phase_name} manifest")
    checkpoint = assert_checkpoint()
    expected = {
        "phase": phase_name,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior_phase_bundle(phase_name),
        "data_root": str(DATA_ROOT),
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise RuntimeError(f"manifest identity mismatch for {key}")
    cache = DATA_ROOT / phase_name
    for entry in manifest.get("entries", []):
        file_path = cache / entry["relative_path"]
        if not file_path.exists():
            raise RuntimeError(f"missing bound source file: {file_path}")
        actual = sha256_path(file_path)
        expected_sha = entry.get("transport_sha256", entry.get("sha256"))
        if actual != expected_sha:
            raise RuntimeError(f"bound source hash mismatch: {file_path}")
        if entry["source"].startswith("alfred_nfci_type2"):
            snapshots, members = parse_alfred_zip(file_path.read_bytes())
            if members != entry["members"] or canonical_snapshot_digest(snapshots) != entry["normalized_table_sha256"]:
                raise RuntimeError(f"ALFRED member/table identity mismatch: {file_path}")
            if [item.isoformat() for item in sorted(snapshots)] != entry["vintage_dates"]:
                raise RuntimeError(f"ALFRED vintage identity mismatch: {file_path}")
        elif entry["source"] == "fred_vixcls":
            values = parse_fred_vix(file_path.read_bytes())
            digest = canonical_digest([[key.isoformat(), format(value, ".17g")] for key, value in sorted(values.items())])
            if digest != entry["normalized_table_sha256"]:
                raise RuntimeError("VIX normalized-table identity mismatch")
        elif entry["source"] == "coinbase_exchange_btcusd_candles":
            parameters = dict(entry["normalized_parameters"])
            start = parse_date(parameters["start"])
            end = parse_date(parameters["end"])
            values = parse_coinbase_candles(file_path.read_bytes(), start, end)
            digest = canonical_digest([[key.isoformat(), format(value, ".17g")] for key, value in sorted(values.items())])
            if digest != entry["normalized_table_sha256"]:
                raise RuntimeError("Coinbase normalized-table identity mismatch")
    source_identity = source_identity_payload(
        manifest.get("entries", []), str(manifest.get("alfred_merged_table_sha256", ""))
    )
    if manifest.get("source_identity_digest") != canonical_digest(source_identity):
        raise RuntimeError("source identity digest mismatch")
    return manifest


def load_sources(manifest: dict[str, Any]) -> tuple[dict[date, dict[date, float]], dict[date, float], dict[date, float]]:
    cache = DATA_ROOT / manifest["phase"]
    snapshots: dict[date, dict[date, float]] = {}
    vix: dict[date, float] = {}
    prices: dict[date, float] = {}
    for entry in manifest["entries"]:
        path = cache / entry["relative_path"]
        source = entry["source"]
        if source == "alfred_nfci_type2_chunk":
            incoming, _members = parse_alfred_zip(path.read_bytes())
            merge_snapshots(snapshots, incoming)
        elif source == "fred_vixcls":
            if vix:
                raise RuntimeError("manifest contains multiple VIX sources")
            vix = parse_fred_vix(path.read_bytes())
        elif source == "coinbase_exchange_btcusd_candles":
            parameters = dict(entry["normalized_parameters"])
            incoming = parse_coinbase_candles(path.read_bytes(), parse_date(parameters["start"]), parse_date(parameters["end"]))
            for when, value in incoming.items():
                if when in prices and prices[when] != value:
                    raise RuntimeError("conflicting cached Coinbase chunks")
                prices[when] = value
    if [item.isoformat() for item in sorted(snapshots)] != manifest["alfred_vintage_dates"]:
        raise RuntimeError("loaded ALFRED sequence differs from manifest")
    if canonical_snapshot_digest(snapshots) != manifest["alfred_merged_table_sha256"]:
        raise RuntimeError("loaded ALFRED table differs from manifest")
    if not vix or not prices:
        raise RuntimeError("manifest does not yield all three data sources")
    return snapshots, vix, prices


def era_for_action(phase: Phase, action: date) -> tuple[str, date] | None:
    for label, start, end in phase.eras:
        if start <= action < end:
            return label, end
    return None


def expected_observation_friday(release: date) -> date:
    return release - timedelta(days=(release.weekday() - 4) % 7)


def build_predictor_rows(
    phase: Phase,
    snapshots: dict[date, dict[date, float]],
    vix: dict[date, float],
    prices: dict[date, float],
    *,
    include_outcome: bool,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    vintages = sorted(snapshots)
    vix_dates = sorted(vix)
    rows: list[dict[str, Any]] = []
    exclusions: dict[str, int] = {
        "baseline": 0, "technical_change": 0, "invalid_release_weekday": 0,
        "invalid_T": 0, "listed_vintage_gap": 0, "missing_adjacent_revision": 0,
        "vix_unavailable": 0,
        "phase_or_era_boundary": 0, "missing_btc_control": 0,
    }
    for index, release in enumerate(vintages):
        if release.weekday() not in {2, 3}:
            exclusions["invalid_release_weekday"] += 1
            continue
        current = snapshots[release]
        if not current:
            exclusions["invalid_T"] += 1
            continue
        T = max(current)
        expected_T = expected_observation_friday(release)
        if T != expected_T or T.weekday() != 4:
            exclusions["invalid_T"] += 1
            continue
        if index == 0:
            exclusions["baseline"] += 1
            continue
        previous_release = vintages[index - 1]
        previous = snapshots[previous_release]
        if release in TECHNICAL_CHANGE_VINTAGES:
            exclusions["technical_change"] += 1
            continue
        T_minus_1 = T - timedelta(days=7)
        if T_minus_1 not in current:
            exclusions["missing_adjacent_revision"] += 1
            continue
        if T_minus_1 not in previous:
            # An actual gap in ALFRED's public vintage listing can make T-1
            # newer than the previous as-of snapshot. Preserve that gap and
            # mechanically exclude the row; never synthesize a release. A
            # missing adjacent value across a normal weekly cadence remains a
            # source/timing failure.
            if (release - previous_release).days > 8:
                exclusions["listed_vintage_gap"] += 1
            else:
                exclusions["missing_adjacent_revision"] += 1
            continue
        release_at = datetime.combine(release, datetime_time(8, 30), tzinfo=EASTERN)
        action = release_at.astimezone(timezone.utc).date() + timedelta(days=1)
        target_end = action + timedelta(days=21)
        era = era_for_action(phase, action)
        if (
            era is None or action < phase.action_start or target_end > phase.target_end
            or target_end > era[1]
        ):
            exclusions["phase_or_era_boundary"] += 1
            continue
        eligible_vix_dates = [item for item in vix_dates if item < release]
        if len(eligible_vix_dates) < 6:
            exclusions["vix_unavailable"] += 1
            continue
        vix_date = eligible_vix_dates[-1]
        vix_lag5_date = eligible_vix_dates[-6]
        if (release - vix_date).days > 7:
            exclusions["vix_unavailable"] += 1
            continue
        momentum_start = action - timedelta(days=21)
        if action not in prices or momentum_start not in prices or (include_outcome and target_end not in prices):
            exclusions["missing_btc_control"] += 1
            continue
        revision = current[T_minus_1] - previous[T_minus_1]
        row: dict[str, Any] = {
            "release": release, "previous_release": previous_release, "T": T, "T_minus_1": T_minus_1,
            "action": action, "target_end": target_end, "era": era[0], "action_year": action.year,
            "revision": revision, "x": revision / 0.05, "current_level": current[T],
            "vix_date": vix_date, "log_vix": math.log(vix[vix_date]),
            "vix_delta5": math.log(vix[vix_date] / vix[vix_lag5_date]),
            "btc_mom21": math.log(prices[action] / prices[momentum_start]),
        }
        if include_outcome:
            row["R21"] = prices[target_end] / prices[action] - 1.0
            row["log_R21"] = math.log(prices[target_end] / prices[action])
        rows.append(row)
    return rows, exclusions


def matrix_diagnostics(rows: list[dict[str, Any]]) -> dict[str, float]:
    matrix = np.asarray([[float(row[name]) for name in FEATURES] for row in rows], dtype=float)
    means = matrix.mean(axis=0)
    standard_deviations = matrix.std(axis=0, ddof=1)
    if np.any(~np.isfinite(standard_deviations)) or np.any(standard_deviations <= 0):
        return {"condition_number": math.inf, "revision_vif": math.inf}
    z = (matrix - means) / standard_deviations
    condition = float(np.linalg.cond(z))
    x = z[:, 0]
    controls = sm.add_constant(z[:, 1:], has_constant="add")
    fit = sm.OLS(x, controls).fit()
    vif = math.inf if fit.rsquared >= 1.0 else float(1.0 / (1.0 - fit.rsquared))
    return {"condition_number": condition, "revision_vif": vif}


def predictor_preflight(phase: Phase, manifest: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    snapshots, vix, prices = load_sources(manifest)
    rows, exclusions = build_predictor_rows(phase, snapshots, vix, prices, include_outcome=False)
    revisions = np.asarray([row["revision"] for row in rows], dtype=float)
    era_counts = {label: sum(row["era"] == label for row in rows) for label, _start, _end in phase.eras}
    required_prices = list(daterange(phase.action_start - timedelta(days=21), phase.target_end))
    missing_prices = [item for item in required_prices if item not in prices]
    audit_matches = manifest.get("alfred_audits", [])
    diagnostics = matrix_diagnostics(rows) if rows else {"condition_number": math.inf, "revision_vif": math.inf}
    positive_share = float(np.mean(revisions > 0)) if len(revisions) else 0.0
    negative_share = float(np.mean(revisions < 0)) if len(revisions) else 0.0
    iqr = float(np.percentile(revisions, 75) - np.percentile(revisions, 25)) if len(revisions) else 0.0
    checks = {
        "source_identity_bound": bool(manifest.get("source_identity_digest")),
        "audit_count_and_exact_match": len(audit_matches) == len(phase.audits) and all(item.get("exact_match") for item in audit_matches),
        "all_listed_vintages_exactly_once": len(snapshots) == len(set(snapshots)) == len(manifest["alfred_vintage_dates"]),
        "release_weekdays_valid": all(item.weekday() in {2, 3} for item in snapshots),
        "no_invalid_T": exclusions["invalid_T"] == 0,
        "no_missing_adjacent_revision": exclusions["missing_adjacent_revision"] == 0,
        "no_missing_vix_controls": exclusions["vix_unavailable"] == 0,
        "no_missing_btc_controls": exclusions["missing_btc_control"] == 0,
        "complete_btc_endpoint_coverage": not missing_prices,
        "minimum_phase_rows": len(rows) >= phase.minimum_rows,
        "minimum_each_era_rows": all(value >= 40 for value in era_counts.values()),
        "positive_revision_share": positive_share >= 0.20,
        "negative_revision_share": negative_share >= 0.20,
        "positive_revision_iqr": iqr > 0.0,
        "condition_number": diagnostics["condition_number"] <= 30.0,
        "revision_vif": diagnostics["revision_vif"] <= 5.0,
    }
    quality = {
        "status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks, "failed_checks": [name for name, passed in checks.items() if not passed],
        "eligible_rows": len(rows), "era_counts": era_counts, "exclusions": exclusions,
        "positive_revision_share": positive_share, "negative_revision_share": negative_share,
        "revision_iqr": iqr, "revision_gt_0_05_count": int(np.sum(revisions > 0.05)),
        "revision_lt_minus_0_05_count": int(np.sum(revisions < -0.05)),
        **diagnostics,
        "contains_target_return_summary": False,
        "predictor_rows_digest": canonical_digest([{key: (value.isoformat() if isinstance(value, date) else value) for key, value in row.items()} for row in rows]),
    }
    return quality, rows


def command_preflight(args: argparse.Namespace) -> None:
    output = HERE / f"preflight_{args.phase}.json"
    if output.exists() or any((HERE / name).exists() for name in (
        f"pre_result_lock_{args.phase}.json", f"{args.phase}.json", f"{args.phase}_gate.json",
    )):
        raise RuntimeError("phase preflight or later evidence already exists; refusing overwrite")
    checkpoint = assert_checkpoint()
    prior_phase_bundle(args.phase)
    manifest = verify_manifest(args.phase)
    quality, _rows = predictor_preflight(phase_for(args.phase), manifest)
    payload = {
        "schema_version": 1, "generated_at_utc": utc_now(), "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{args.phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)), "quality": quality,
        "product_effects": "NONE",
    }
    write_json(output, payload)
    print(json.dumps({"phase": args.phase, **quality}))
    if quality["status"] != "PASS":
        raise RuntimeError("predictor-only preflight failed; outcomes remain sealed")


def verify_preflight(phase_name: str, manifest: dict[str, Any]) -> dict[str, Any]:
    path = HERE / f"preflight_{phase_name}.json"
    preflight = read_json(path)
    verify_self_digest(preflight, f"{phase_name} preflight")
    checkpoint = assert_checkpoint()
    expected = {
        "phase": phase_name,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{phase_name}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
    }
    for key, value in expected.items():
        if preflight.get(key) != value:
            raise RuntimeError(f"preflight identity mismatch for {key}")
    if preflight.get("quality", {}).get("status") != "PASS":
        raise RuntimeError("preflight did not pass")
    if preflight["quality"].get("contains_target_return_summary") is not False:
        raise RuntimeError("preflight outcome-sealing marker mismatch")
    return preflight


def command_lock(args: argparse.Namespace) -> None:
    output = HERE / f"pre_result_lock_{args.phase}.json"
    if output.exists() or any((HERE / name).exists() for name in (f"{args.phase}.json", f"{args.phase}_gate.json")):
        raise RuntimeError("phase lock or result already exists; refusing overwrite")
    checkpoint = assert_checkpoint()
    prior = prior_phase_bundle(args.phase)
    manifest = verify_manifest(args.phase)
    preflight = verify_preflight(args.phase, manifest)
    preflight_path = HERE / f"preflight_{args.phase}.json"
    payload = {
        "schema_version": 1, "generated_at_utc": utc_now(), "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{args.phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(preflight_path),
        "preflight_content_digest": preflight["content_digest"],
        "study_sha256": sha256_path(Path(__file__)), "prior_phase_bundle": prior,
        "rule_state": "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION",
        "allowed_fixes": "source-access or implementation defects only; no question, model, phase, horizon, control, exclusion, or gate changes",
        "product_effects": "NONE",
    }
    write_json(output, payload)
    print(json.dumps({"phase": args.phase, "content_digest": read_json(output)["content_digest"]}))


def validate_lock(phase_name: str, manifest: dict[str, Any], preflight: dict[str, Any]) -> dict[str, Any]:
    path = HERE / f"pre_result_lock_{phase_name}.json"
    lock = read_json(path)
    verify_self_digest(lock, f"{phase_name} lock")
    expected = {
        "phase": phase_name,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": assert_checkpoint()["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{phase_name}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(HERE / f"preflight_{phase_name}.json"),
        "preflight_content_digest": preflight["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior_phase_bundle(phase_name),
        "rule_state": "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION",
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock mismatch for {key}")
    return lock


def era_equal_weights(rows: Sequence[dict[str, Any]]) -> np.ndarray:
    labels = sorted({str(row["era"]) for row in rows})
    counts = {label: sum(str(row["era"]) == label for row in rows) for label in labels}
    n = len(rows)
    k = len(labels)
    return np.asarray([n / (k * counts[str(row["era"])]) for row in rows], dtype=float)


def design(rows: Sequence[dict[str, Any]], outcome: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    X = sm.add_constant(np.asarray([[float(row[name]) for name in FEATURES] for row in rows], dtype=float), has_constant="add")
    y = np.asarray([float(row[outcome]) for row in rows], dtype=float)
    weights = era_equal_weights(rows)
    return X, y, weights


def fit_model(rows: Sequence[dict[str, Any]], outcome: str, *, hac: bool) -> Any:
    if len(rows) < 1:
        raise RuntimeError("cannot fit empty sample")
    X, y, weights = design(rows, outcome)
    if np.linalg.matrix_rank(X) != X.shape[1]:
        raise RuntimeError("rank-deficient design")
    model = sm.WLS(y, X, weights=weights)
    if hac:
        return model.fit(cov_type="HAC", cov_kwds={"maxlags": HAC_LAGS, "use_correction": True})
    return model.fit()


def fit_summary(rows: Sequence[dict[str, Any]], outcome: str = "R21") -> dict[str, Any]:
    fit = fit_model(rows, outcome, hac=True)
    names = ["const", *FEATURES]
    return {
        "nobs": len(rows), "rank": int(fit.model.rank), "outcome": outcome,
        "coefficients": {name: float(value) for name, value in zip(names, fit.params, strict=True)},
        "standard_errors_hac3": {name: float(value) for name, value in zip(names, fit.bse, strict=True)},
        "t_hac3": {name: float(value) for name, value in zip(names, fit.tvalues, strict=True)},
        "pvalues_hac3": {name: float(value) for name, value in zip(names, fit.pvalues, strict=True)},
        "rsquared": float(fit.rsquared),
    }


def circular_block_indices(length: int, block: int, rng: random.Random) -> list[int]:
    indices: list[int] = []
    while len(indices) < length:
        start = rng.randrange(length)
        indices.extend((start + offset) % length for offset in range(block))
    return indices[:length]


def bootstrap_beta_x(rows: list[dict[str, Any]], seed: int) -> dict[str, Any]:
    grouped = {label: [row for row in rows if row["era"] == label] for label in sorted({row["era"] for row in rows})}
    rng = random.Random(seed)
    betas: list[float] = []
    for _draw in range(BOOTSTRAP_DRAWS):
        sampled: list[dict[str, Any]] = []
        for label in sorted(grouped):
            era_rows = grouped[label]
            sampled.extend(era_rows[index] for index in circular_block_indices(len(era_rows), BOOTSTRAP_BLOCK, rng))
        fit = fit_model(sampled, "R21", hac=False)
        betas.append(float(fit.params[1]))
    values = np.asarray(betas, dtype=float)
    return {
        "method": "joint circular moving-block bootstrap of complete rows separately within fixed eras",
        "draws": BOOTSTRAP_DRAWS, "block_rows": BOOTSTRAP_BLOCK, "seed": seed,
        "mean": float(values.mean()), "standard_deviation": float(values.std(ddof=1)),
        "percentile_5": float(np.percentile(values, 5)),
        "percentile_50": float(np.percentile(values, 50)),
        "percentile_95": float(np.percentile(values, 95)),
        "minimum": float(values.min()), "maximum": float(values.max()),
        "distribution_digest": canonical_digest([format(item, ".17g") for item in betas]),
    }


def safe_robustness_fit(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if len(rows) < 40:
        return {"status": "FAIL", "reason": "fewer_than_40_rows", "nobs": len(rows), "beta_x": None}
    try:
        fit = fit_model(rows, "R21", hac=True)
    except RuntimeError as exc:
        return {"status": "FAIL", "reason": str(exc), "nobs": len(rows), "beta_x": None}
    return {"status": "COMPLETE", "reason": None, "nobs": len(rows), "beta_x": float(fit.params[1])}


def robustness_evidence(rows: list[dict[str, Any]], phase: Phase) -> dict[str, Any]:
    by_era = {
        label: safe_robustness_fit([row for row in rows if row["era"] == label])
        for label, _start, _end in phase.eras
    }
    leave_year_out = {
        str(year): safe_robustness_fit([row for row in rows if row["action_year"] != year])
        for year in sorted({int(row["action_year"]) for row in rows})
    }
    max_abs = max(abs(float(row["revision"])) for row in rows)
    pivotal = next(row for row in rows if abs(float(row["revision"])) == max_abs)
    retained = [
        row for row in rows
        if not (row["action"] < pivotal["target_end"] and pivotal["action"] < row["target_end"])
    ]
    influence = safe_robustness_fit(retained)
    influence.update({
        "pivotal_action": pivotal["action"].isoformat(),
        "pivotal_release": pivotal["release"].isoformat(),
        "removed_rows": len(rows) - len(retained),
        "selection_rule": "earliest row tied for maximum absolute raw revision; remove overlapping half-open target intervals",
    })
    return {"each_fixed_era": by_era, "leave_one_action_year_out": leave_year_out, "max_abs_revision_dependency_block": influence}


def expected_result_identity(
    phase_name: str, checkpoint: dict[str, Any], manifest: dict[str, Any], preflight: dict[str, Any], lock: dict[str, Any], prior: dict[str, str] | None,
) -> dict[str, Any]:
    return {
        "phase": phase_name,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{phase_name}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "preflight_sha256": sha256_path(HERE / f"preflight_{phase_name}.json"),
        "preflight_content_digest": preflight["content_digest"],
        "pre_result_lock_sha256": sha256_path(HERE / f"pre_result_lock_{phase_name}.json"),
        "pre_result_lock_content_digest": lock["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior,
    }


def calculate_result(phase_name: str) -> dict[str, Any]:
    checkpoint = assert_checkpoint()
    prior = prior_phase_bundle(phase_name)
    manifest = verify_manifest(phase_name)
    preflight = verify_preflight(phase_name, manifest)
    lock = validate_lock(phase_name, manifest, preflight)
    snapshots, vix, prices = load_sources(manifest)
    rows, exclusions = build_predictor_rows(phase_for(phase_name), snapshots, vix, prices, include_outcome=True)
    if len(rows) != preflight["quality"]["eligible_rows"]:
        raise RuntimeError("outcome construction changed the predictor-only eligible sample")
    predictor_digest = canonical_digest([
        {key: (value.isoformat() if isinstance(value, date) else value) for key, value in row.items() if key not in {"R21", "log_R21"}}
        for row in rows
    ])
    if predictor_digest != preflight["quality"]["predictor_rows_digest"]:
        raise RuntimeError("predictor rows differ from sealed preflight")
    primary = fit_summary(rows, "R21")
    diagnostic = fit_summary(rows, "log_R21")
    bootstrap = bootstrap_beta_x(rows, phase_for(phase_name).seed)
    robustness = robustness_evidence(rows, phase_for(phase_name))
    observations = [
        {
            "release": row["release"].isoformat(), "action": row["action"].isoformat(),
            "target_end": row["target_end"].isoformat(), "era": row["era"],
            "x": row["x"], "current_level": row["current_level"], "log_vix": row["log_vix"],
            "vix_delta5": row["vix_delta5"], "btc_mom21": row["btc_mom21"],
            "R21": row["R21"], "log_R21": row["log_R21"],
        }
        for row in rows
    ]
    return {
        "schema_version": 1, "generated_at_utc": utc_now(), "research_kind": "PREDICTIVE",
        "predictor_id": checkpoint["predictor_id"],
        **expected_result_identity(phase_name, checkpoint, manifest, preflight, lock, prior),
        "evidence_design": "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT",
        "sample": {
            "eligible_rows": len(rows), "era_counts": {label: sum(row["era"] == label for row in rows) for label, _start, _end in phase_for(phase_name).eras},
            "exclusions": exclusions, "first_action": rows[0]["action"].isoformat(), "last_action": rows[-1]["action"].isoformat(),
        },
        "primary_simple_return_model": primary,
        "diagnostic_log_return_model_non_decision": diagnostic,
        "bootstrap_beta_x": bootstrap, "robustness": robustness,
        "observations_digest": canonical_digest(observations),
        "claim_scope": "historical predictive association screen; not causal, executable PnL, Demo, or live authorization",
        "product_effects": "NONE",
    }


def write_result(phase_name: str, *, replay: bool) -> None:
    output = HERE / (f"{phase_name}_replay.json" if replay else f"{phase_name}.json")
    main_path = HERE / f"{phase_name}.json"
    gate_path = HERE / f"{phase_name}_gate.json"
    if output.exists() or gate_path.exists():
        raise RuntimeError("result or gate already exists; refusing overwrite")
    if replay and not main_path.exists():
        raise RuntimeError("main analysis must exist before replay")
    if not replay and (HERE / f"{phase_name}_replay.json").exists():
        raise RuntimeError("orphan replay exists; refusing main analysis")
    payload = calculate_result(phase_name)
    write_json(output, payload)
    written = read_json(output)
    if replay:
        main = read_json(main_path)
        verify_self_digest(main, f"{phase_name} main result")
        if main["content_digest"] != written["content_digest"]:
            raise RuntimeError("deterministic replay semantic digest differs from main analysis")
    print(json.dumps({"phase": phase_name, "output": output.name, "content_digest": written["content_digest"]}))


def command_analyze(args: argparse.Namespace) -> None:
    write_result(args.phase, replay=False)


def command_replay(args: argparse.Namespace) -> None:
    write_result(args.phase, replay=True)


def result_identity_matches(label: str, result: dict[str, Any], expected: dict[str, Any]) -> None:
    for key, value in expected.items():
        if result.get(key) != value:
            raise RuntimeError(f"{label} identity mismatch for {key}")


def command_qualify(args: argparse.Namespace) -> None:
    gate_path = HERE / f"{args.phase}_gate.json"
    if gate_path.exists():
        raise RuntimeError("phase gate already exists; refusing overwrite")
    checkpoint = assert_checkpoint()
    prior = prior_phase_bundle(args.phase)
    manifest = verify_manifest(args.phase)
    preflight = verify_preflight(args.phase, manifest)
    lock = validate_lock(args.phase, manifest, preflight)
    result_path = HERE / f"{args.phase}.json"
    replay_path = HERE / f"{args.phase}_replay.json"
    result = read_json(result_path)
    replay = read_json(replay_path)
    verify_self_digest(result, f"{args.phase} result")
    verify_self_digest(replay, f"{args.phase} replay")
    if result["content_digest"] != replay["content_digest"]:
        raise RuntimeError("main and replay semantic digests differ")
    expected = expected_result_identity(args.phase, checkpoint, manifest, preflight, lock, prior)
    result_identity_matches("result", result, expected)
    result_identity_matches("replay", replay, expected)
    if result.get("observations_digest") != replay.get("observations_digest"):
        raise RuntimeError("main and replay observation digests differ")
    if result.get("evidence_design") != "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT":
        raise RuntimeError("result evidence-design mismatch")
    primary = result["primary_simple_return_model"]
    bootstrap = result["bootstrap_beta_x"]
    robustness = result["robustness"]
    by_era = robustness["each_fixed_era"]
    leave_year = robustness["leave_one_action_year_out"]
    influence = robustness["max_abs_revision_dependency_block"]
    checks = {
        "beta_x_at_most_minus_0_05": primary["coefficients"]["x"] <= -0.05,
        "hac_t_at_most_minus_1_65": primary["t_hac3"]["x"] <= -1.65,
        "bootstrap_95th_percentile_below_zero": bootstrap["percentile_95"] < 0.0,
        "beta_x_negative_in_each_fixed_era": all(item["status"] == "COMPLETE" and item["beta_x"] < 0.0 for item in by_era.values()),
        "beta_x_negative_in_every_leave_year_out_refit": all(item["status"] == "COMPLETE" and item["beta_x"] < 0.0 for item in leave_year.values()),
        "dependency_block_beta_x_at_most_minus_0_025": influence["status"] == "COMPLETE" and influence["beta_x"] <= -0.025,
    }
    status = "PASS" if all(checks.values()) else "DOES_NOT_SUPPORT_STOP"
    if status == "PASS" and args.phase == "post_etf_replay":
        qualification_status = "SUPPORTS_HISTORICAL_SEQUENTIAL_SCREEN_REQUIRES_FUTURE_CONFIRMATION"
    elif status == "PASS":
        qualification_status = "PASSED_DEVELOPMENT_REPLAY_GATE"
    else:
        qualification_status = "DOES_NOT_SUPPORT_STOP"
    payload = {
        "schema_version": 1, "generated_at_utc": utc_now(), **expected,
        "status": status, "qualification_status": qualification_status,
        "checks": checks, "failed_checks": [name for name, passed in checks.items() if not passed],
        "next_phase_authorized": status == "PASS" and args.phase == "development_replay",
        "input_sha256": sha256_path(result_path), "input_content_digest": result["content_digest"],
        "replay_sha256": sha256_path(replay_path), "replay_content_digest": replay["content_digest"],
        "observations_digest": result["observations_digest"],
        "historical_screen_only": True, "future_untouched_confirmation_required": True,
        "live_candidate": False,
        "claim_limit": (
            "No status establishes stable predictability, executable profitability, Demo readiness, "
            "product selection, capital authority, or real-account trading authority."
        ),
        "product_effects": "NONE",
    }
    write_json(gate_path, payload)
    print(json.dumps({
        "phase": args.phase, "status": status, "qualification_status": qualification_status,
        "failed_checks": payload["failed_checks"], "content_digest": read_json(gate_path)["content_digest"],
    }))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Frozen point-in-time NFCI revision/BTC predictive replay")
    subparsers = parser.add_subparsers(dest="command", required=True)
    checkpoint = subparsers.add_parser("checkpoint")
    checkpoint.set_defaults(func=command_checkpoint)
    for name in ("fetch", "preflight", "lock", "analyze", "replay", "qualify"):
        command = subparsers.add_parser(name)
        command.add_argument("--phase", choices=tuple(PHASES), required=True)
        command.set_defaults(func=globals()[f"command_{name}"])
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
