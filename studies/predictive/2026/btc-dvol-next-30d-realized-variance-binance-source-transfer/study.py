from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import importlib.util
import io
import json
import math
import os
import platform
import shutil
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any, Callable

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
PARENT_DIR = HERE.parent / "btc-dvol-next-30d-realized-variance"
PARENT_STUDY = PARENT_DIR / "study.py"
PARENT_CHECKPOINT = PARENT_DIR / "checkpoint.json"
PARENT_MANIFEST = PARENT_DIR / "source_manifest.json"
PARENT_PREFLIGHT = PARENT_DIR / "preflight.json"

CHECKPOINT_PATH = HERE / "checkpoint.json"
SEAL_PATH = HERE / "seal.json"
EVIDENCE_DIR = HERE / "evidence"
MANIFEST_PATH = EVIDENCE_DIR / "source_manifest.json"
PREFLIGHT_PATH = EVIDENCE_DIR / "preflight.json"
LOCK_PATH = EVIDENCE_DIR / "pre_result_lock.json"
RESULT_PATH = EVIDENCE_DIR / "development.json"
REPLAY_PATH = EVIDENCE_DIR / "development_replay.json"
GATE_PATH = EVIDENCE_DIR / "development_gate.json"
RESULT_NOTE_PATH = HERE / "result.md"

DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-dvol-next-30d-realized-variance-binance-source-transfer/2026-07-24-v1"
EXTERNAL_MANIFEST_PATH = DATA_ROOT / "source_manifest.json"
BINANCE_BASE = "https://data.binance.vision/data"
PRICE_FIRST = pd.Timestamp("2021-03-31T23:00:00Z")
DVOL_FIRST = pd.Timestamp("2021-04-01T00:00:00Z")
LAST_HOUR = pd.Timestamp("2026-07-21T23:00:00Z")
QUESTION_ID = "BTC_DVOL_INCREMENTAL_NEXT_30D_REALIZED_VARIANCE_BINANCE_TRANSFER_V1"
EXPECTED_ARCHIVE_COUNT = 85
SEMANTIC_FILES = ("README.md", "sources.md", "checkpoint.json", "study.py")

PARENT_SHA = {
    "study.py": "4269fc7cb26341ca43bef65946585c782550eb9208da50a153b3e4965e1f6ac1",
    "checkpoint.json": "8b2d07be64b544c0c8aaded8440f1fbbe304fddc11dfd59bd523f7d571028c9b",
    "source_manifest.json": "6e06c07b04150db5ad1583e07400071d115ab9b286335d3ac3d09a4ffbb602ab",
    "preflight.json": "65281dba1f4d908405afebfb62dfaabf72c6adaa46c89d7282c5d83ca40c01bb",
}
PARENT_CANONICAL = {
    "checkpoint.json": "1650d19a5bdd723ae27757b0d52e1839bedde753373c9203c40b2d1fa65724e6",
    "source_manifest.json": "46e9de2dc16d9434bf9d8729b59060ef4ad7274df15903fbf5e4c5196aff35db",
    "preflight.json": "219381bfbee7a42a1fec81c673f37ff3966ff5cc7803c9f8e684a2521763ca5e",
}


class SourceContractError(RuntimeError):
    pass


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def iso_z(value: pd.Timestamp) -> str:
    return value.tz_convert("UTC").isoformat().replace("+00:00", "Z")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_digest(value: object) -> str:
    raw = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return sha256_bytes(raw)


def digest_payload(value: dict[str, Any]) -> dict[str, Any]:
    return {
        key: item
        for key, item in value.items()
        if key not in {"canonical_digest", "generated_at_utc"}
    }


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_new(path: Path, value: dict[str, Any]) -> dict[str, Any]:
    if path.exists():
        raise RuntimeError(f"refusing evidence overwrite: {path}")
    payload = dict(value)
    payload["canonical_digest"] = canonical_digest(digest_payload(payload))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return payload


def verify_self_digest(value: dict[str, Any], label: str) -> None:
    expected = canonical_digest(digest_payload(value))
    if value.get("canonical_digest") != expected:
        raise RuntimeError(f"{label} canonical digest mismatch")


def semantic_hashes() -> dict[str, str]:
    return {name: sha256_path(HERE / name) for name in SEMANTIC_FILES}


def environment_identity(parent: ModuleType) -> dict[str, str]:
    return {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "parent_numpy": parent.np.__version__,
        "parent_pandas": parent.pd.__version__,
    }


def load_parent_module() -> ModuleType:
    if sha256_path(PARENT_STUDY) != PARENT_SHA["study.py"]:
        raise RuntimeError("bound parent study.py identity changed")
    spec = importlib.util.spec_from_file_location("halpha_bound_dvol_parent", PARENT_STUDY)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load bound parent study")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_parent_artifacts(parent: ModuleType) -> tuple[dict[str, Any], dict[str, Any]]:
    paths = {
        "checkpoint.json": PARENT_CHECKPOINT,
        "source_manifest.json": PARENT_MANIFEST,
        "preflight.json": PARENT_PREFLIGHT,
    }
    values: dict[str, dict[str, Any]] = {}
    for name, path in paths.items():
        if sha256_path(path) != PARENT_SHA[name]:
            raise RuntimeError(f"bound parent {name} SHA changed")
        value = read_json(path)
        parent.verify_self_digest(value, f"bound parent {name}")
        if value.get("canonical_digest") != PARENT_CANONICAL[name]:
            raise RuntimeError(f"bound parent {name} canonical digest changed")
        values[name] = value
    preflight = values["preflight.json"]
    dvol = preflight["dvol_structure"]
    if dvol.get("missing_hour_count") != 0 or dvol.get("rows") != 46512:
        raise RuntimeError("bound parent DVOL structure is not complete")
    forbidden = set(preflight.get("forbidden_computations_confirmed_absent", []))
    expected_forbidden = {
        "hourly_log_returns",
        "daily_realized_variance",
        "future_variance_target",
        "model_forecast",
        "forecast_loss",
    }
    if forbidden != expected_forbidden:
        raise RuntimeError("parent outcome-free boundary changed")
    return values["source_manifest.json"], preflight


def next_month(value: date) -> date:
    if value.month == 12:
        return date(value.year + 1, 1, 1)
    return date(value.year, value.month + 1, 1)


def archive_spec(kind: str, label: str) -> dict[str, str]:
    filename = f"BTCUSDT-1h-{label}.zip"
    relative = f"spot/{kind}/klines/BTCUSDT/1h/{filename}"
    return {
        "key": relative,
        "kind": kind,
        "label": label,
        "url": f"{BINANCE_BASE}/{relative}",
        "checksum_url": f"{BINANCE_BASE}/{relative}.CHECKSUM",
        "raw_relative_path": f"raw/{relative}",
        "checksum_relative_path": f"raw/{relative}.CHECKSUM",
    }


def expected_specs() -> list[dict[str, str]]:
    specs: list[dict[str, str]] = []
    cursor = date(2021, 3, 1)
    final_month = date(2026, 6, 1)
    while cursor <= final_month:
        specs.append(archive_spec("monthly", cursor.strftime("%Y-%m")))
        cursor = next_month(cursor)
    for day in range(1, 22):
        specs.append(archive_spec("daily", f"2026-07-{day:02d}"))
    if len(specs) != EXPECTED_ARCHIVE_COUNT:
        raise AssertionError("frozen archive count drift")
    return specs


def expected_key_digest() -> str:
    return canonical_digest([item["key"] for item in expected_specs()])


def command_seal() -> None:
    if SEAL_PATH.exists():
        raise RuntimeError("seal already exists")
    if any(path.exists() for path in (MANIFEST_PATH, PREFLIGHT_PATH, LOCK_PATH, RESULT_PATH, REPLAY_PATH, GATE_PATH)):
        raise RuntimeError("evidence exists before seal")
    parent = load_parent_module()
    verify_parent_artifacts(parent)
    checkpoint = read_json(CHECKPOINT_PATH)
    if checkpoint.get("question_id") != QUESTION_ID:
        raise RuntimeError("checkpoint question identity mismatch")
    if checkpoint["data"]["expected_archive_count"] != EXPECTED_ARCHIVE_COUNT:
        raise RuntimeError("checkpoint archive count mismatch")
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "question_id": QUESTION_ID,
        "semantic_file_sha256": semantic_hashes(),
        "expected_archive_key_digest": expected_key_digest(),
        "bound_parent_sha256": PARENT_SHA,
        "bound_parent_canonical_digest": PARENT_CANONICAL,
        "state": "SEALED_BEFORE_BINANCE_PRICE_BYTES",
    }
    written = write_json_new(SEAL_PATH, payload)
    print(json.dumps({"status": "SEALED", "canonical_digest": written["canonical_digest"]}))


def verify_seal() -> dict[str, Any]:
    seal = read_json(SEAL_PATH)
    verify_self_digest(seal, "seal")
    expected = {
        "question_id": QUESTION_ID,
        "semantic_file_sha256": semantic_hashes(),
        "expected_archive_key_digest": expected_key_digest(),
        "bound_parent_sha256": PARENT_SHA,
        "bound_parent_canonical_digest": PARENT_CANONICAL,
        "state": "SEALED_BEFORE_BINANCE_PRICE_BYTES",
    }
    for key, value in expected.items():
        if seal.get(key) != value:
            raise RuntimeError(f"seal drift for {key}")
    return seal


def http_get(url: str, attempts: int = 5) -> tuple[bytes, int, dict[str, str]]:
    request = urllib.request.Request(url, headers={"User-Agent": "Halpha-research/1.0"})
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                headers = {
                    key.lower(): value
                    for key, value in response.headers.items()
                    if key.lower() in {"content-type", "etag", "last-modified", "date"}
                }
                return response.read(), int(response.status), headers
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500 and exc.code != 429:
                raise
            last_error = exc
        except (
            urllib.error.URLError,
            TimeoutError,
            http.client.IncompleteRead,
            ConnectionError,
        ) as exc:
            last_error = exc
        if attempt + 1 < attempts:
            time.sleep(float(2**attempt))
    raise RuntimeError(f"download failed after {attempts} attempts: {url}: {last_error}")


def parse_checksum(raw: bytes, filename: str) -> str:
    text = raw.decode("utf-8").strip()
    parts = text.split()
    if not parts or len(parts[0]) != 64:
        raise SourceContractError(f"invalid checksum for {filename}")
    digest = parts[0].lower()
    if any(character not in "0123456789abcdef" for character in digest):
        raise SourceContractError(f"non-hex checksum for {filename}")
    if len(parts) > 1 and parts[-1].lstrip("*") != filename:
        raise SourceContractError(f"checksum filename mismatch for {filename}")
    return digest


def source_identity_payload(
    archives: list[dict[str, Any]],
    parent_manifest: dict[str, Any],
) -> dict[str, Any]:
    return {
        "question_id": QUESTION_ID,
        "price_archives": [
            {
                "key": item["key"],
                "archive_sha256": item["archive_sha256"],
                "checksum_sha256": item["checksum_sha256"],
                "official_sha256": item["official_sha256"],
                "archive_bytes": item["archive_bytes"],
            }
            for item in archives
        ],
        "dvol_parent_manifest_sha256": PARENT_SHA["source_manifest.json"],
        "dvol_parent_manifest_canonical_digest": PARENT_CANONICAL["source_manifest.json"],
        "dvol_pages": [
            {
                "page_index": item["page_index"],
                "raw_sha256": item["raw_sha256"],
                "raw_bytes": item["raw_bytes"],
                "acquisition_sidecar_sha256": item["acquisition_sidecar_sha256"],
            }
            for item in parent_manifest["deribit_pages"]
        ],
    }


def command_fetch() -> None:
    seal = verify_seal()
    parent = load_parent_module()
    parent_manifest, _parent_preflight = verify_parent_artifacts(parent)
    if DATA_ROOT.exists():
        raise RuntimeError(f"external data root already exists: {DATA_ROOT}")
    if MANIFEST_PATH.exists():
        raise RuntimeError("source manifest already exists")
    DATA_ROOT.parent.mkdir(parents=True, exist_ok=True)
    partial = Path(
        tempfile.mkdtemp(
            prefix=f"{DATA_ROOT.name}.partial-",
            dir=str(DATA_ROOT.parent),
        )
    )
    archives: list[dict[str, Any]] = []
    try:
        for index, spec in enumerate(expected_specs(), start=1):
            checksum_raw, checksum_status, checksum_headers = http_get(spec["checksum_url"])
            expected_sha = parse_checksum(checksum_raw, Path(spec["raw_relative_path"]).name)
            archive_raw, archive_status, archive_headers = http_get(spec["url"])
            actual_sha = sha256_bytes(archive_raw)
            if actual_sha != expected_sha:
                raise SourceContractError(
                    f"archive/checksum mismatch at frozen key {spec['key']}: "
                    f"{actual_sha} != {expected_sha}"
                )
            archive_path = partial / spec["raw_relative_path"]
            checksum_path = partial / spec["checksum_relative_path"]
            archive_path.parent.mkdir(parents=True, exist_ok=True)
            archive_path.write_bytes(archive_raw)
            checksum_path.write_bytes(checksum_raw)
            archives.append({
                **spec,
                "archive_sha256": actual_sha,
                "archive_bytes": len(archive_raw),
                "checksum_sha256": sha256_bytes(checksum_raw),
                "checksum_bytes": len(checksum_raw),
                "official_sha256": expected_sha,
                "archive_http_status": archive_status,
                "checksum_http_status": checksum_status,
                "archive_response_headers": archive_headers,
                "checksum_response_headers": checksum_headers,
                "acquired_at_utc": utc_now(),
            })
            print(json.dumps({"archive": index, "total": EXPECTED_ARCHIVE_COUNT, "key": spec["key"]}))
            time.sleep(0.05)
        payload = {
            "schema_version": 1,
            "generated_at_utc": utc_now(),
            "question_id": QUESTION_ID,
            "seal_sha256": sha256_path(SEAL_PATH),
            "seal_canonical_digest": seal["canonical_digest"],
            "external_data_root": DATA_ROOT.as_posix(),
            "archives": archives,
            "parent_manifest_sha256": PARENT_SHA["source_manifest.json"],
            "parent_manifest_canonical_digest": PARENT_CANONICAL["source_manifest.json"],
            "source_identity_digest": canonical_digest(
                source_identity_payload(archives, parent_manifest)
            ),
            "vintage_semantics": "CURRENT_VINTAGE_SEQUENTIAL_SOURCE_TRANSFER",
            "product_effects": "NONE",
        }
        external_payload = dict(payload)
        external_payload["canonical_digest"] = canonical_digest(digest_payload(external_payload))
        (partial / "source_manifest.json").write_text(
            json.dumps(
                external_payload,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )
            + "\n",
            encoding="utf-8",
        )
        os.replace(partial, DATA_ROOT)
        written = write_json_new(MANIFEST_PATH, payload)
        if written["canonical_digest"] != external_payload["canonical_digest"]:
            raise RuntimeError("repository and external manifest identities differ")
    except Exception:
        if partial.exists():
            resolved_partial = partial.resolve()
            resolved_parent = DATA_ROOT.parent.resolve()
            if (
                resolved_partial.parent == resolved_parent
                and resolved_partial.name.startswith(f"{DATA_ROOT.name}.partial-")
            ):
                shutil.rmtree(resolved_partial)
        raise
    print(json.dumps({
        "status": "FETCHED",
        "archives": len(archives),
        "canonical_digest": written["canonical_digest"],
    }))


def verify_manifest(parent: ModuleType) -> tuple[dict[str, Any], dict[str, Any]]:
    seal = verify_seal()
    parent_manifest, parent_preflight = verify_parent_artifacts(parent)
    manifest = read_json(MANIFEST_PATH)
    verify_self_digest(manifest, "source manifest")
    external_manifest = read_json(EXTERNAL_MANIFEST_PATH)
    verify_self_digest(external_manifest, "external source manifest")
    if manifest != external_manifest:
        raise RuntimeError("repository and external source manifests differ")
    if manifest.get("seal_sha256") != sha256_path(SEAL_PATH):
        raise RuntimeError("manifest seal SHA mismatch")
    if manifest.get("seal_canonical_digest") != seal["canonical_digest"]:
        raise RuntimeError("manifest seal digest mismatch")
    specs = expected_specs()
    archives = manifest.get("archives", [])
    if len(archives) != EXPECTED_ARCHIVE_COUNT:
        raise RuntimeError("manifest archive count mismatch")
    if [item["key"] for item in archives] != [item["key"] for item in specs]:
        raise RuntimeError("manifest archive key order mismatch")
    for item in archives:
        archive_path = DATA_ROOT / item["raw_relative_path"]
        checksum_path = DATA_ROOT / item["checksum_relative_path"]
        if sha256_path(archive_path) != item["archive_sha256"]:
            raise RuntimeError(f"archive identity mismatch: {archive_path}")
        if sha256_path(checksum_path) != item["checksum_sha256"]:
            raise RuntimeError(f"checksum identity mismatch: {checksum_path}")
        expected = parse_checksum(
            checksum_path.read_bytes(),
            Path(item["raw_relative_path"]).name,
        )
        if expected != item["official_sha256"] or expected != item["archive_sha256"]:
            raise RuntimeError(f"official checksum binding mismatch: {item['key']}")
    expected_source = canonical_digest(source_identity_payload(archives, parent_manifest))
    if manifest.get("source_identity_digest") != expected_source:
        raise RuntimeError("source identity digest mismatch")
    return manifest, parent_preflight


def normalize_open_time(value: int) -> int:
    if value > 100_000_000_000_000:
        if value % 1000 != 0:
            raise SourceContractError("microsecond timestamp has non-millisecond remainder")
        value //= 1000
    if value < 100_000_000_000 or value > 100_000_000_000_000:
        raise SourceContractError("timestamp unit is neither milliseconds nor microseconds")
    if value % 3_600_000 != 0:
        raise SourceContractError("timestamp is not aligned to a UTC hour")
    return value


def validate_binance_values(row: list[str] | tuple[Any, ...]) -> tuple[float, float, float, float, float]:
    if len(row) != 12:
        raise SourceContractError("Binance kline row does not have 12 fields")
    try:
        open_ = float(row[1])
        high = float(row[2])
        low = float(row[3])
        close = float(row[4])
        volume = float(row[5])
    except (TypeError, ValueError) as exc:
        raise SourceContractError("Binance kline numeric parsing failed") from exc
    if any(not math.isfinite(value) or value <= 0.0 for value in (open_, high, low, close)):
        raise SourceContractError("Binance kline has invalid positive OHLC")
    if not math.isfinite(volume) or volume < 0.0:
        raise SourceContractError("Binance kline has invalid volume")
    if low > high or not (low <= open_ <= high and low <= close <= high):
        raise SourceContractError("Binance kline OHLC ordering is invalid")
    return low, high, open_, close, volume


def zip_csv_bytes(path: Path) -> bytes:
    with zipfile.ZipFile(path) as archive:
        bad_member = archive.testzip()
        if bad_member is not None:
            raise SourceContractError(f"ZIP CRC failure: {path}:{bad_member}")
        members = [
            member
            for member in archive.namelist()
            if not member.endswith("/") and member.lower().endswith(".csv")
        ]
        if len(members) != 1:
            raise SourceContractError(f"ZIP must contain one CSV: {path}")
        return archive.read(members[0])


def finish_price_frame(
    by_timestamp: dict[int, tuple[float, float, float, float, float]],
    duplicate_identical: int,
    excluded_outside: int,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not by_timestamp:
        raise SourceContractError("Binance source contains no in-range rows")
    records = [
        (pd.Timestamp(timestamp, unit="ms", tz="UTC"), *values)
        for timestamp, values in sorted(by_timestamp.items())
    ]
    frame = pd.DataFrame(
        records,
        columns=["timestamp", "low", "high", "open", "close", "volume"],
    )
    actual = pd.DatetimeIndex(frame["timestamp"])
    expected = pd.date_range(PRICE_FIRST, LAST_HOUR, freq="h", tz="UTC")
    missing = expected.difference(actual)
    extra = actual.difference(expected)
    metadata = {
        "rows": len(frame),
        "expected_rows": len(expected),
        "first_hour": iso_z(actual[0]),
        "last_hour": iso_z(actual[-1]),
        "missing_hour_count": len(missing),
        "extra_hour_count": len(extra),
        "duplicate_identical_count": duplicate_identical,
        "excluded_outside_fixed_range_count": excluded_outside,
        "all_ohlc_positive_finite_volume_nonnegative_and_ordered": True,
        "timestamp_digest": canonical_digest([iso_z(value) for value in actual]),
        "close_digest": canonical_digest([float(value) for value in frame["close"]]),
    }
    return frame, metadata


def parse_binance_primary(manifest: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    by_timestamp: dict[int, tuple[float, float, float, float, float]] = {}
    duplicate_identical = 0
    excluded_outside = 0
    for item in manifest["archives"]:
        raw = zip_csv_bytes(DATA_ROOT / item["raw_relative_path"])
        text = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", newline="")
        for row in csv.reader(text):
            if len(row) != 12:
                raise SourceContractError("Binance CSV primary parser found non-12-column row")
            try:
                timestamp = normalize_open_time(int(row[0]))
            except ValueError as exc:
                raise SourceContractError("Binance timestamp is not an integer") from exc
            values = validate_binance_values(row)
            point = pd.Timestamp(timestamp, unit="ms", tz="UTC")
            if point < PRICE_FIRST or point > LAST_HOUR:
                excluded_outside += 1
                continue
            prior = by_timestamp.get(timestamp)
            if prior is not None:
                if prior != values:
                    raise SourceContractError("conflicting duplicate Binance kline")
                duplicate_identical += 1
            else:
                by_timestamp[timestamp] = values
    return finish_price_frame(by_timestamp, duplicate_identical, excluded_outside)


def parse_binance_replay(manifest: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    by_timestamp: dict[int, tuple[float, float, float, float, float]] = {}
    duplicate_identical = 0
    excluded_outside = 0
    for item in manifest["archives"]:
        raw = zip_csv_bytes(DATA_ROOT / item["raw_relative_path"])
        table = pd.read_csv(
            io.BytesIO(raw),
            header=None,
            dtype=str,
            keep_default_na=False,
        )
        if table.shape[1] != 12:
            raise SourceContractError("Binance CSV replay parser found non-12-column table")
        for row in table.itertuples(index=False, name=None):
            try:
                timestamp = normalize_open_time(int(row[0]))
            except ValueError as exc:
                raise SourceContractError("replay timestamp is not an integer") from exc
            values = validate_binance_values(row)
            point = pd.Timestamp(timestamp, unit="ms", tz="UTC")
            if point < PRICE_FIRST or point > LAST_HOUR:
                excluded_outside += 1
                continue
            prior = by_timestamp.get(timestamp)
            if prior is not None:
                if prior != values:
                    raise SourceContractError("replay found conflicting duplicate Binance kline")
                duplicate_identical += 1
            else:
                by_timestamp[timestamp] = values
    return finish_price_frame(by_timestamp, duplicate_identical, excluded_outside)


def load_dvol(
    parent: ModuleType,
    parent_manifest: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any]]:
    return parent.parse_deribit_pages(parent_manifest["deribit_pages"])


def command_preflight() -> None:
    if PREFLIGHT_PATH.exists():
        raise RuntimeError("preflight already exists")
    parent = load_parent_module()
    parent_manifest, parent_preflight = verify_parent_artifacts(parent)
    manifest, _verified_parent_preflight = verify_manifest(parent)
    dvol, dvol_metadata = load_dvol(parent, parent_manifest)
    _price, price_metadata = parse_binance_primary(manifest)
    structure = parent.origin_structure_from_dates()
    checks = {
        "dvol_structure_matches_bound_parent": dvol_metadata == parent_preflight["dvol_structure"],
        "dvol_exact_hour_grid": (
            dvol_metadata["missing_hour_count"] == 0
            and dvol_metadata["extra_hour_count"] == 0
            and dvol_metadata["rows"] == 46512
        ),
        "binance_exact_hour_grid": (
            price_metadata["missing_hour_count"] == 0
            and price_metadata["extra_hour_count"] == 0
            and price_metadata["rows"] == 46513
        ),
        "enough_weekly_origins_by_dates_only": structure["eligible_weekly_origin_count"] >= 150,
        "enough_origins_in_each_third_by_dates_only": all(
            item["origins"] >= 45 for item in structure["chronological_thirds"].values()
        ),
        "enough_complete_delete_years_by_dates_only": len(structure["complete_calendar_years"]) >= 2,
    }
    quality = "PASS" if all(checks.values()) else "INSUFFICIENT_EVIDENCE_STOP"
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "question_id": QUESTION_ID,
        "quality_status": quality,
        "checks": checks,
        "dvol_structure": dvol_metadata,
        "price_structure": price_metadata,
        "origin_structure": structure,
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "forbidden_computations_confirmed_absent": [
            "hourly_log_returns",
            "daily_realized_variance",
            "future_variance_target",
            "model_forecast",
            "forecast_loss",
        ],
        "product_effects": "NONE",
    }
    written = write_json_new(PREFLIGHT_PATH, payload)
    print(json.dumps({
        "quality_status": quality,
        "dvol_rows": len(dvol),
        "price_rows": price_metadata["rows"],
        "canonical_digest": written["canonical_digest"],
    }))


def command_lock() -> None:
    if LOCK_PATH.exists():
        raise RuntimeError("pre-result lock already exists")
    if any(path.exists() for path in (RESULT_PATH, REPLAY_PATH, GATE_PATH, RESULT_NOTE_PATH)):
        raise RuntimeError("outcome artifact exists before lock")
    parent = load_parent_module()
    manifest, _parent_preflight = verify_manifest(parent)
    preflight = read_json(PREFLIGHT_PATH)
    verify_self_digest(preflight, "preflight")
    if preflight.get("quality_status") != "PASS":
        raise RuntimeError("preflight did not pass")
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "question_id": QUESTION_ID,
        "state": "LOCKED_BEFORE_FIRST_NUMERIC_OUTCOME",
        "semantic_file_sha256": semantic_hashes(),
        "seal_sha256": sha256_path(SEAL_PATH),
        "seal_canonical_digest": verify_seal()["canonical_digest"],
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "environment": environment_identity(parent),
        "bound_parent_sha256": PARENT_SHA,
        "bound_parent_canonical_digest": PARENT_CANONICAL,
    }
    written = write_json_new(LOCK_PATH, payload)
    print(json.dumps({"status": "LOCKED", "canonical_digest": written["canonical_digest"]}))


def verify_lock(
    parent: ModuleType,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    manifest, parent_preflight = verify_manifest(parent)
    preflight = read_json(PREFLIGHT_PATH)
    lock = read_json(LOCK_PATH)
    verify_self_digest(preflight, "preflight")
    verify_self_digest(lock, "pre-result lock")
    expected = {
        "question_id": QUESTION_ID,
        "state": "LOCKED_BEFORE_FIRST_NUMERIC_OUTCOME",
        "semantic_file_sha256": semantic_hashes(),
        "seal_sha256": sha256_path(SEAL_PATH),
        "seal_canonical_digest": verify_seal()["canonical_digest"],
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "environment": environment_identity(parent),
        "bound_parent_sha256": PARENT_SHA,
        "bound_parent_canonical_digest": PARENT_CANONICAL,
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"pre-result lock drift for {key}")
    return lock, manifest, preflight, parent_preflight


def result_identity(
    lock: dict[str, Any],
    manifest: dict[str, Any],
    preflight: dict[str, Any],
) -> dict[str, Any]:
    return {
        "semantic_file_sha256": semantic_hashes(),
        "seal_sha256": sha256_path(SEAL_PATH),
        "seal_canonical_digest": verify_seal()["canonical_digest"],
        "manifest_sha256": sha256_path(MANIFEST_PATH),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "preflight_sha256": sha256_path(PREFLIGHT_PATH),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "pre_result_lock_sha256": sha256_path(LOCK_PATH),
        "pre_result_lock_canonical_digest": lock["canonical_digest"],
        "bound_parent_sha256": PARENT_SHA,
        "bound_parent_canonical_digest": PARENT_CANONICAL,
    }


def calculate_result(
    parser: Callable[[dict[str, Any]], tuple[pd.DataFrame, dict[str, Any]]],
    parser_name: str,
) -> dict[str, Any]:
    parent = load_parent_module()
    parent_manifest, parent_preflight = verify_parent_artifacts(parent)
    lock, manifest, preflight, _verified_parent_preflight = verify_lock(parent)
    dvol, dvol_metadata = load_dvol(parent, parent_manifest)
    price, price_metadata = parser(manifest)
    if dvol_metadata != parent_preflight["dvol_structure"]:
        raise RuntimeError("DVOL structure changed after lock")
    if price_metadata != preflight["price_structure"]:
        raise RuntimeError("Binance price structure changed after lock")
    frame = parent.build_daily_frame(dvol, price)
    forecasts = parent.forecast_origins(frame, preflight)
    metrics = parent.calculate_metrics(forecasts, preflight)
    core = {
        "origin_structure": preflight["origin_structure"],
        "forecast_digest": canonical_digest(forecasts),
        "forecasts": forecasts,
        "metrics": metrics,
    }
    return {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "research_kind": "PREDICTIVE",
        "question_id": QUESTION_ID,
        **result_identity(lock, manifest, preflight),
        "source_parser": parser_name,
        "configuration": {
            "price_source": "BINANCE_SPOT_BTCUSDT_1H_OFFICIAL_ARCHIVES",
            "dvol_source": "BOUND_PARENT_DERIBIT_RAW_PAGES",
            "decision_time": "MONDAY_00_05_UTC",
            "training_rows": 730,
            "target_days": 30,
            "model_implementation": "BOUND_PARENT_NUMPY_LINALG_LSTSQ",
            "hyperparameter_search_count": 0,
        },
        "core_digest": canonical_digest(core),
        **core,
        "interpretation_scope": "incremental next-30-day BTC realized-variance prediction only",
        "product_effects": "NONE",
    }


def command_analyze() -> None:
    if RESULT_PATH.exists():
        raise RuntimeError("development result already exists")
    payload = calculate_result(parse_binance_primary, "CSV_STDLIB_PRIMARY")
    written = write_json_new(RESULT_PATH, payload)
    print(json.dumps({
        "paired_origins": written["metrics"]["paired_origins"],
        "primary_qlike_skill": written["metrics"]["primary_qlike_skill_vs_har_rv"],
        "core_digest": written["core_digest"],
    }))


def command_replay() -> None:
    if not RESULT_PATH.exists():
        raise RuntimeError("main result must exist before replay")
    if REPLAY_PATH.exists():
        raise RuntimeError("replay result already exists")
    payload = calculate_result(parse_binance_replay, "PANDAS_REPLAY")
    written = write_json_new(REPLAY_PATH, payload)
    print(json.dumps({
        "paired_origins": written["metrics"]["paired_origins"],
        "primary_qlike_skill": written["metrics"]["primary_qlike_skill_vs_har_rv"],
        "core_digest": written["core_digest"],
    }))


def write_result_note(status: str, gate: dict[str, Any]) -> None:
    if RESULT_NOTE_PATH.exists():
        raise RuntimeError("result note already exists")
    metrics = gate["primary_metrics"]
    failed = gate["failed_checks"]
    failure_lines = "\n".join(f"- `{item}`" for item in failed) if failed else "- 无"
    text = f"""# 结果：{status}

## 结论

`{status}`

本研究只评价 Deribit BTC DVOL 对 Binance Spot BTCUSDT 未来 30 日实现方差的增量预测。
它不评价涨跌方向、价值区间或交易利润，也不授权 Demo、产品、资金或订单。

## 冻结主结果

- 配对周 origin：`{metrics["paired_origins"]}`
- HAR+DVOL 相对 HAR 的总体 QLIKE skill：
  `{metrics["primary_qlike_skill_vs_har_rv"]:.6%}`
- log-MSE skill：`{metrics["auxiliary_log_mse_skill_vs_har_rv"]:.6%}`
- 相对 DVOL-only 的 QLIKE skill：
  `{metrics["candidate_qlike_skill_vs_dvol_only"]:.6%}`
- 相对历史均值的 QLIKE skill：
  `{metrics["candidate_qlike_skill_vs_log_history"]:.6%}`
- 最差删完整年份 skill：`{metrics["worst_delete_year_skill"]:.6%}`

## 未通过门

{failure_lines}

main/replay 核心 digest 是否一致：`{gate["checks"]["main_replay_core_digest_equal"]}`。

即使全部预测门通过，也只能另行提出一个成本化波动策略研究问题；不得把预测技能直接计为
可交易 Alpha 或合格策略。
"""
    RESULT_NOTE_PATH.write_text(text, encoding="utf-8")


def command_qualify() -> None:
    if GATE_PATH.exists():
        raise RuntimeError("gate already exists")
    parent = load_parent_module()
    lock, manifest, preflight, _parent_preflight = verify_lock(parent)
    result = read_json(RESULT_PATH)
    replay = read_json(REPLAY_PATH)
    verify_self_digest(result, "development result")
    verify_self_digest(replay, "development replay")
    if result.get("source_parser") != "CSV_STDLIB_PRIMARY":
        raise RuntimeError("main result does not identify the frozen primary parser")
    if replay.get("source_parser") != "PANDAS_REPLAY":
        raise RuntimeError("replay result does not identify the frozen replay parser")
    expected_identity = result_identity(lock, manifest, preflight)
    for label, artifact in (("result", result), ("replay", replay)):
        for key, value in expected_identity.items():
            if artifact.get(key) != value:
                raise RuntimeError(f"{label} identity mismatch for {key}")
    metrics = result["metrics"]
    gate_config = read_json(CHECKPOINT_PATH)["gate"]
    third_values = list(metrics["chronological_thirds"].values())
    bootstrap_q05 = [
        metrics["bootstrap"][str(block)]["skill_q05"] for block in (8, 13)
    ]
    checks = {
        "identity_and_structural_quality": preflight["quality_status"] == "PASS",
        "main_replay_core_digest_equal": (
            result["core_digest"] == replay["core_digest"]
            and result["forecast_digest"] == replay["forecast_digest"]
            and result["metrics"] == replay["metrics"]
        ),
        "minimum_paired_origins": metrics["paired_origins"] >= gate_config["min_paired_origins"],
        "minimum_origins_per_chronological_third": all(
            item["origins"] >= gate_config["min_origins_per_chronological_third"]
            for item in third_values
        ),
        "minimum_primary_qlike_skill": (
            metrics["primary_qlike_skill_vs_har_rv"] >= gate_config["min_primary_qlike_skill"]
        ),
        "log_mse_skill_strictly_positive": metrics["auxiliary_log_mse_skill_vs_har_rv"] > 0.0,
        "candidate_beats_dvol_only_qlike": metrics["candidate_qlike_skill_vs_dvol_only"] > 0.0,
        "candidate_beats_log_history_qlike": metrics["candidate_qlike_skill_vs_log_history"] > 0.0,
        "all_chronological_third_skills_strictly_positive": all(
            item["qlike_skill_vs_har_rv"] > 0.0 for item in third_values
        ),
        "all_bootstrap_skill_q05_strictly_positive": all(value > 0.0 for value in bootstrap_q05),
        "minimum_complete_delete_years": (
            len(metrics["complete_calendar_years"]) >= gate_config["min_complete_delete_years"]
        ),
        "minimum_delete_year_skill": (
            metrics["worst_delete_year_skill"] is not None
            and metrics["worst_delete_year_skill"] >= gate_config["min_delete_year_skill"]
        ),
    }
    passed = all(checks.values())
    status = (
        "SUPPORTS_WITHIN_SCOPE_FOR_NEXT_30D_VARIANCE_PREDICTION"
        if passed
        else "DOES_NOT_SUPPORT_STOP"
    )
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "question_id": QUESTION_ID,
        "status": status,
        "checks": checks,
        "failed_checks": [name for name, value in checks.items() if not value],
        "thresholds": gate_config,
        "primary_metrics": {
            "paired_origins": metrics["paired_origins"],
            "primary_qlike_skill_vs_har_rv": metrics["primary_qlike_skill_vs_har_rv"],
            "auxiliary_log_mse_skill_vs_har_rv": metrics["auxiliary_log_mse_skill_vs_har_rv"],
            "candidate_qlike_skill_vs_dvol_only": metrics["candidate_qlike_skill_vs_dvol_only"],
            "candidate_qlike_skill_vs_log_history": metrics["candidate_qlike_skill_vs_log_history"],
            "chronological_thirds": metrics["chronological_thirds"],
            "bootstrap_skill_q05": {
                str(block): metrics["bootstrap"][str(block)]["skill_q05"]
                for block in (8, 13)
            },
            "complete_calendar_years": metrics["complete_calendar_years"],
            "worst_delete_year_skill": metrics["worst_delete_year_skill"],
        },
        "result_sha256": sha256_path(RESULT_PATH),
        "result_canonical_digest": result["canonical_digest"],
        "result_core_digest": result["core_digest"],
        "replay_sha256": sha256_path(REPLAY_PATH),
        "replay_canonical_digest": replay["canonical_digest"],
        "replay_core_digest": replay["core_digest"],
        **expected_identity,
        "separate_strategy_research_may_be_proposed": passed,
        "demo_or_live_authorized": False,
        "product_effects": "NONE",
    }
    written = write_json_new(GATE_PATH, payload)
    write_result_note(status, written)
    print(json.dumps({
        "status": status,
        "failed_checks": written["failed_checks"],
        "canonical_digest": written["canonical_digest"],
    }))


def command_self_check() -> None:
    parent = load_parent_module()
    verify_parent_artifacts(parent)
    specs = expected_specs()
    if len(specs) != EXPECTED_ARCHIVE_COUNT or len({item["key"] for item in specs}) != len(specs):
        raise RuntimeError("archive contract self-check failed")
    checksum = ("a" * 64 + "  BTCUSDT-1h-2021-03.zip\n").encode()
    if parse_checksum(checksum, "BTCUSDT-1h-2021-03.zip") != "a" * 64:
        raise RuntimeError("checksum parser self-check failed")
    if normalize_open_time(1_617_235_200_000) != 1_617_235_200_000:
        raise RuntimeError("millisecond timestamp self-check failed")
    if normalize_open_time(1_767_225_600_000_000) != 1_767_225_600_000:
        raise RuntimeError("microsecond timestamp self-check failed")
    parent.command_self_check()
    print(json.dumps({
        "status": "PASS",
        "archive_count": len(specs),
        "expected_key_digest": expected_key_digest(),
        "parent_identity": "PASS",
    }))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=(
            "self-check",
            "seal",
            "fetch",
            "preflight",
            "lock",
            "analyze",
            "replay",
            "qualify",
        ),
    )
    args = parser.parse_args()
    commands = {
        "self-check": command_self_check,
        "seal": command_seal,
        "fetch": command_fetch,
        "preflight": command_preflight,
        "lock": command_lock,
        "analyze": command_analyze,
        "replay": command_replay,
        "qualify": command_qualify,
    }
    commands[args.command]()


if __name__ == "__main__":
    main()
