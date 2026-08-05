from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import io
import json
import os
import platform
import random
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, getcontext
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


getcontext().prec = 80

HERE = Path(__file__).resolve().parent
CHECKPOINT_PATH = HERE / "checkpoint.json"
SEAL_PATH = HERE / "seal.json"
RESULT_NOTE_PATH = HERE / "result.md"
EVIDENCE_ROOT = HERE / "evidence"
SEMANTIC_FILES = ("README.md", "sources.md", "preregistration.md", "study.py")
PHASES = ("development", "evaluation")
EXPECTED_SEMANTIC_DIGEST = (
    "e4bb3a8f54b93531125351b0f69a490d414e8a3da2c2413e0404088d7e6805f7"
)
UTC = timezone.utc
EASTERN = ZoneInfo("America/New_York")
HOUR = timedelta(hours=1)
USER_AGENT = "Halpha-research/1.0"


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_digest(value: object) -> str:
    return sha256_bytes(canonical_json(value))


def without_digest(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if key != "canonical_digest"}


def checkpoint_semantics(value: dict[str, Any]) -> dict[str, Any]:
    return {
        key: item
        for key, item in value.items()
        if key not in {"status", "sealed_at_utc", "canonical_digest"}
    }


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise RuntimeError(f"JSON_OBJECT_REQUIRED:{path}")
    return value


def atomic_write_bytes(path: Path, raw: bytes, *, replace: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not replace:
        raise RuntimeError(f"IMMUTABLE_ARTIFACT_EXISTS:{path}")
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        if path.exists() and not replace:
            raise RuntimeError(f"IMMUTABLE_ARTIFACT_EXISTS:{path}")
        temporary.replace(path)
    finally:
        if temporary.exists():
            temporary.unlink()


def atomic_write_json(
    path: Path,
    value: dict[str, Any],
    *,
    replace: bool = False,
) -> dict[str, Any]:
    payload = dict(value)
    payload["canonical_digest"] = canonical_digest(without_digest(payload))
    raw = (
        json.dumps(
            payload,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")
    atomic_write_bytes(path, raw, replace=replace)
    return payload


def verify_artifact(value: dict[str, Any], label: str) -> None:
    expected = canonical_digest(without_digest(value))
    if value.get("canonical_digest") != expected:
        raise RuntimeError(f"CANONICAL_DIGEST_MISMATCH:{label}")


def environment_identity() -> dict[str, str]:
    return {
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "python_executable_name": Path(sys.executable).name,
        "platform": platform.platform(),
        "decimal_precision": str(getcontext().prec),
        "random_generator": "random.Random_MT19937_getrandbits",
    }


def parse_utc(value: str) -> datetime:
    if not value.endswith("Z"):
        raise RuntimeError(f"UTC_Z_REQUIRED:{value}")
    parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise RuntimeError(f"UTC_OFFSET_REQUIRED:{value}")
    return parsed.astimezone(UTC)


def iso_z(value: datetime) -> str:
    if value.tzinfo is None:
        raise RuntimeError("AWARE_DATETIME_REQUIRED")
    return value.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def month_key(value: datetime) -> str:
    value = value.astimezone(UTC)
    return f"{value.year:04d}-{value.month:02d}"


def month_sequence(first: str, last: str) -> list[str]:
    year, month = (int(part) for part in first.split("-"))
    end_year, end_month = (int(part) for part in last.split("-"))
    output: list[str] = []
    while (year, month) <= (end_year, end_month):
        output.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year += 1
            month = 1
    return output


def phase_paths(phase: str) -> dict[str, Path]:
    if phase not in PHASES:
        raise RuntimeError(f"UNKNOWN_PHASE:{phase}")
    root = EVIDENCE_ROOT / phase
    return {
        "root": root,
        "raw": root / "raw",
        "manifest": root / "source_manifest.json",
        "preflight": root / "preflight.json",
        "lock": root / "pre_result_lock.json",
        "result": root / "result.json",
        "replay": root / "replay.json",
        "gate": root / "gate_decision.json",
        "diagnostics": root / "diagnostics.json",
    }


def window_timestamps(anchor: datetime) -> list[datetime]:
    return [anchor - offset * HOUR for offset in range(25, 0, -1)]


def validate_checkpoint_structure(
    checkpoint: dict[str, Any],
    *,
    require_sealed: bool,
) -> None:
    semantic = canonical_digest(checkpoint_semantics(checkpoint))
    if semantic != EXPECTED_SEMANTIC_DIGEST:
        raise RuntimeError(
            f"CHECKPOINT_SEMANTIC_DRIFT:{semantic}:{EXPECTED_SEMANTIC_DIGEST}"
        )

    if checkpoint.get("schema_version") != 2:
        raise RuntimeError("CHECKPOINT_SCHEMA_VERSION_DRIFT")
    if checkpoint.get("research_type") != "STRATEGY_CANDIDATE":
        raise RuntimeError("CHECKPOINT_RESEARCH_TYPE_DRIFT")
    if checkpoint.get("candidate_family_id") != (
        "RESEARCH_BTCUSDT_PRE_FOMC_T_MINUS_25_TO_1_LONG_USDT_2026"
    ):
        raise RuntimeError("CHECKPOINT_CANDIDATE_ID_DRIFT")

    events = checkpoint.get("events")
    if not isinstance(events, list) or len(events) != 44:
        raise RuntimeError("CHECKPOINT_EVENT_COUNT_DRIFT")
    expected_counts = {"development": 24, "evaluation": 20}
    actual_counts = {
        phase: sum(event.get("phase") == phase for event in events)
        for phase in PHASES
    }
    if actual_counts != expected_counts:
        raise RuntimeError(f"CHECKPOINT_PHASE_COUNTS_DRIFT:{actual_counts}")

    event_ids: set[str] = set()
    anchors: list[tuple[datetime, str, str]] = []
    all_required_hours: set[datetime] = set()
    required_hours_by_phase: dict[str, set[datetime]] = {
        phase: set() for phase in PHASES
    }
    expected_periods = {
        "development": {"2021", "2022", "2023"},
        "evaluation": {"2024", "2025", "2026H1"},
    }
    for event in events:
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or event_id in event_ids:
            raise RuntimeError(f"EVENT_ID_INVALID_OR_DUPLICATE:{event_id}")
        event_ids.add(event_id)
        phase = event.get("phase")
        if phase not in PHASES:
            raise RuntimeError(f"EVENT_PHASE_INVALID:{event_id}")
        if event.get("period_label") not in expected_periods[phase]:
            raise RuntimeError(f"EVENT_PERIOD_INVALID:{event_id}")
        if event.get("scheduled") is not True:
            raise RuntimeError(f"UNSCHEDULED_EVENT_FORBIDDEN:{event_id}")
        if event.get("statement_timezone") != "America/New_York":
            raise RuntimeError(f"EVENT_TIMEZONE_DRIFT:{event_id}")

        local = datetime.fromisoformat(event["statement_local_at"])
        if local.tzinfo is not None or (local.hour, local.minute, local.second) != (14, 0, 0):
            raise RuntimeError(f"EVENT_LOCAL_TIME_INVALID:{event_id}")
        eastern = local.replace(tzinfo=EASTERN)
        declared_offset = event.get("statement_utc_offset")
        if eastern.strftime("%z") != declared_offset.replace(":", ""):
            raise RuntimeError(f"EVENT_DST_OFFSET_INVALID:{event_id}")
        anchor = parse_utc(event["statement_utc"])
        if eastern.astimezone(UTC) != anchor:
            raise RuntimeError(f"EVENT_UTC_MAPPING_INVALID:{event_id}")
        date_token = local.strftime("%Y%m%d")
        expected_url = (
            "https://www.federalreserve.gov/newsevents/pressreleases/"
            f"monetary{date_token}a.htm"
        )
        if event.get("official_statement_url") != expected_url:
            raise RuntimeError(f"EVENT_OFFICIAL_URL_INVALID:{event_id}")
        anchors.append((anchor, f"{event_id}:event", phase))

        controls = event.get("controls")
        if not isinstance(controls, list) or len(controls) != 2:
            raise RuntimeError(f"EVENT_CONTROL_COUNT_INVALID:{event_id}")
        expected_controls = (
            ("minus_7_local_calendar_days", -7),
            ("plus_7_local_calendar_days", 7),
        )
        for control, (kind, delta_days) in zip(controls, expected_controls):
            if control.get("kind") != kind:
                raise RuntimeError(f"CONTROL_KIND_INVALID:{event_id}:{kind}")
            if control.get("timezone") != "America/New_York":
                raise RuntimeError(f"CONTROL_TIMEZONE_INVALID:{event_id}:{kind}")
            control_local = datetime.fromisoformat(control["local_at"])
            if control_local != local + timedelta(days=delta_days):
                raise RuntimeError(f"CONTROL_LOCAL_CALENDAR_INVALID:{event_id}:{kind}")
            control_eastern = control_local.replace(tzinfo=EASTERN)
            if control_eastern.strftime("%z") != control["utc_offset"].replace(":", ""):
                raise RuntimeError(f"CONTROL_DST_OFFSET_INVALID:{event_id}:{kind}")
            control_anchor = parse_utc(control["utc"])
            if control_eastern.astimezone(UTC) != control_anchor:
                raise RuntimeError(f"CONTROL_UTC_MAPPING_INVALID:{event_id}:{kind}")
            anchors.append((control_anchor, f"{event_id}:{kind}", phase))

    if events != sorted(events, key=lambda item: item["statement_utc"]):
        raise RuntimeError("EVENTS_NOT_STRICTLY_CHRONOLOGICAL")
    if len({anchor for anchor, _, _ in anchors}) != 132:
        raise RuntimeError("ANCHOR_DUPLICATION")
    for anchor, label, phase in anchors:
        hours = window_timestamps(anchor)
        if len(hours) != 25 or hours[-1] != anchor - HOUR:
            raise RuntimeError(f"WINDOW_DEFINITION_INVALID:{label}")
        overlap = all_required_hours.intersection(hours)
        if overlap:
            raise RuntimeError(f"REQUIRED_WINDOWS_OVERLAP:{label}")
        all_required_hours.update(hours)
        required_hours_by_phase[phase].update(hours)
    if len(all_required_hours) != 132 * 25:
        raise RuntimeError("REQUIRED_WINDOW_HOUR_COUNT_INVALID")

    data = checkpoint.get("data_contract", {})
    if data.get("development_months") != month_sequence("2021-01", "2023-12"):
        raise RuntimeError("DEVELOPMENT_MONTHS_DRIFT")
    if data.get("evaluation_months") != month_sequence("2024-01", "2026-06"):
        raise RuntimeError("EVALUATION_MONTHS_DRIFT")
    if set(data["development_months"]).intersection(data["evaluation_months"]):
        raise RuntimeError("PHASE_MONTHS_OVERLAP")
    if data.get("required_windows_per_event") != 3:
        raise RuntimeError("WINDOWS_PER_EVENT_DRIFT")
    if data.get("required_bars_per_window_inclusive") != 25:
        raise RuntimeError("BARS_PER_WINDOW_DRIFT")
    for phase in PHASES:
        declared_months = set(data[f"{phase}_months"])
        required_months = {
            month_key(value) for value in required_hours_by_phase[phase]
        }
        if not required_months.issubset(declared_months):
            raise RuntimeError(
                f"REQUIRED_WINDOWS_OUTSIDE_DECLARED_MONTHS:"
                f"{phase}:{sorted(required_months - declared_months)}"
            )

    gates = checkpoint.get("gates", {})
    for phase, count in expected_counts.items():
        if gates.get(phase, {}).get("required_events") != count:
            raise RuntimeError(f"GATE_EVENT_COUNT_DRIFT:{phase}")
        if gates.get(phase, {}).get("required_windows") != count * 3:
            raise RuntimeError(f"GATE_WINDOW_COUNT_DRIFT:{phase}")
    if gates.get("combined_consistency", {}).get("required_events") != 44:
        raise RuntimeError("COMBINED_GATE_EVENT_COUNT_DRIFT")
    if gates.get("combined_consistency", {}).get("required_windows") != 132:
        raise RuntimeError("COMBINED_GATE_WINDOW_COUNT_DRIFT")

    if require_sealed:
        if checkpoint.get("status") != "SEALED_BEFORE_OUTCOME_READ":
            raise RuntimeError("CHECKPOINT_NOT_SEALED")
        if not checkpoint.get("sealed_at_utc"):
            raise RuntimeError("CHECKPOINT_SEALED_AT_MISSING")
        expected = canonical_digest(without_digest(checkpoint))
        if checkpoint.get("canonical_digest") != expected:
            raise RuntimeError("CHECKPOINT_CANONICAL_DIGEST_MISMATCH")
    else:
        if checkpoint.get("status") != "DRAFT_UNSEALED_NO_OUTCOME_READ":
            raise RuntimeError("CHECKPOINT_DRAFT_STATUS_DRIFT")
        if checkpoint.get("sealed_at_utc") is not None:
            raise RuntimeError("DRAFT_SEALED_AT_MUST_BE_NULL")
        if checkpoint.get("canonical_digest") != "PENDING":
            raise RuntimeError("DRAFT_CANONICAL_DIGEST_MUST_BE_PENDING")


def verify_seal() -> tuple[dict[str, Any], dict[str, Any]]:
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint_structure(checkpoint, require_sealed=True)
    if not SEAL_PATH.exists():
        raise RuntimeError("SEAL_SIDECAR_MISSING")
    seal = read_json(SEAL_PATH)
    verify_artifact(seal, "seal")
    if seal.get("artifact_kind") != "PRE_OUTCOME_SEAL":
        raise RuntimeError("SEAL_KIND_INVALID")
    if seal.get("sealed_at_utc") != checkpoint["sealed_at_utc"]:
        raise RuntimeError("SEAL_TIMESTAMP_MISMATCH")
    if seal.get("checkpoint_sha256") != sha256_path(CHECKPOINT_PATH):
        raise RuntimeError("SEALED_CHECKPOINT_SHA256_MISMATCH")
    if seal.get("checkpoint_canonical_digest") != checkpoint["canonical_digest"]:
        raise RuntimeError("SEALED_CHECKPOINT_DIGEST_MISMATCH")
    if seal.get("checkpoint_semantic_digest") != EXPECTED_SEMANTIC_DIGEST:
        raise RuntimeError("SEALED_CHECKPOINT_SEMANTIC_DIGEST_MISMATCH")
    expected_hashes = {name: sha256_path(HERE / name) for name in SEMANTIC_FILES}
    if seal.get("semantic_file_sha256") != expected_hashes:
        raise RuntimeError("SEALED_SEMANTIC_FILE_SHA256_MISMATCH")
    if seal.get("study_sha256") != expected_hashes["study.py"]:
        raise RuntimeError("SEALED_STUDY_SHA256_MISMATCH")
    return checkpoint, seal


def command_seal(_args: argparse.Namespace) -> None:
    if SEAL_PATH.exists():
        raise RuntimeError("SEAL_ALREADY_EXISTS")
    if EVIDENCE_ROOT.exists() or RESULT_NOTE_PATH.exists():
        raise RuntimeError("PRE_OUTCOME_SEAL_REJECTS_EXISTING_EVIDENCE_OR_RESULT")
    checkpoint = read_json(CHECKPOINT_PATH)
    validate_checkpoint_structure(checkpoint, require_sealed=False)
    missing = [name for name in SEMANTIC_FILES if not (HERE / name).is_file()]
    if missing:
        raise RuntimeError(f"SEMANTIC_FILES_MISSING:{missing}")

    sealed_at = utc_now()
    sealed_checkpoint = dict(checkpoint)
    sealed_checkpoint["status"] = "SEALED_BEFORE_OUTCOME_READ"
    sealed_checkpoint["sealed_at_utc"] = sealed_at
    sealed_checkpoint["canonical_digest"] = canonical_digest(
        without_digest(sealed_checkpoint)
    )
    atomic_write_bytes(
        CHECKPOINT_PATH,
        (
            json.dumps(
                sealed_checkpoint,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
                allow_nan=False,
            )
            + "\n"
        ).encode("utf-8"),
        replace=True,
    )
    validate_checkpoint_structure(sealed_checkpoint, require_sealed=True)

    file_hashes = {name: sha256_path(HERE / name) for name in SEMANTIC_FILES}
    seal = atomic_write_json(
        SEAL_PATH,
        {
            "artifact_kind": "PRE_OUTCOME_SEAL",
            "sealed_at_utc": sealed_at,
            "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
            "checkpoint_canonical_digest": sealed_checkpoint["canonical_digest"],
            "checkpoint_semantic_digest": EXPECTED_SEMANTIC_DIGEST,
            "semantic_file_sha256": file_hashes,
            "study_sha256": file_hashes["study.py"],
            "environment": environment_identity(),
            "statement": (
                "Checkpoint, design, code, event calendar, controls, costs, "
                "statistics and gates were sealed before any market GET."
            ),
        },
    )
    verify_seal()
    print(json.dumps({"status": "SEALED", "seal_digest": seal["canonical_digest"]}))


def phase_events(checkpoint: dict[str, Any], phase: str) -> list[dict[str, Any]]:
    return [event for event in checkpoint["events"] if event["phase"] == phase]


def phase_months(checkpoint: dict[str, Any], phase: str) -> list[str]:
    return list(checkpoint["data_contract"][f"{phase}_months"])


def source_bindings(
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
) -> dict[str, str]:
    return {
        "checkpoint_sha256": sha256_path(CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "checkpoint_semantic_digest": EXPECTED_SEMANTIC_DIGEST,
        "seal_sha256": sha256_path(SEAL_PATH),
        "seal_canonical_digest": seal["canonical_digest"],
        "study_sha256": sha256_path(Path(__file__).resolve()),
    }


def verify_bound_identity(
    artifact: dict[str, Any],
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
    label: str,
) -> None:
    verify_artifact(artifact, label)
    if artifact.get("source_bindings") != source_bindings(checkpoint, seal):
        raise RuntimeError(f"SOURCE_BINDINGS_MISMATCH:{label}")


def verify_development_authorization() -> dict[str, Any]:
    checkpoint, seal = verify_seal()
    paths = phase_paths("development")
    if not paths["gate"].exists():
        raise RuntimeError("EVALUATION_FORBIDDEN_WITHOUT_DEVELOPMENT_GATE")
    gate = read_json(paths["gate"])
    verify_bound_identity(gate, checkpoint, seal, "development_gate")
    if gate.get("conclusion") != "DEVELOPMENT_AUTHORIZES_EVALUATION":
        raise RuntimeError("EVALUATION_FORBIDDEN_BY_DEVELOPMENT_CONCLUSION")
    if gate.get("evaluation_authorized") is not True:
        raise RuntimeError("EVALUATION_AUTHORIZATION_FLAG_NOT_TRUE")
    if gate.get("identity_closed") is not True:
        raise RuntimeError("EVALUATION_FORBIDDEN_WITH_UNCLOSED_DEVELOPMENT_IDENTITY")
    if gate.get("economic_gates_pass") is not True:
        raise RuntimeError("EVALUATION_FORBIDDEN_WITH_FAILED_DEVELOPMENT_GATES")
    comparisons = gate.get("exact_comparisons")
    if not isinstance(comparisons, dict) or not comparisons or not all(
        value is True for value in comparisons.values()
    ):
        raise RuntimeError("EVALUATION_FORBIDDEN_WITH_FAILED_EXACT_COMPARISON")
    for label in ("result", "replay"):
        path = paths[label]
        if not path.exists():
            raise RuntimeError(f"DEVELOPMENT_{label.upper()}_MISSING")
        artifact = read_json(path)
        verify_bound_identity(
            artifact,
            checkpoint,
            seal,
            f"development_{label}",
        )
        expected_key = f"{label}_canonical_digest"
        if gate.get(expected_key) != artifact["canonical_digest"]:
            raise RuntimeError(f"DEVELOPMENT_GATE_{label.upper()}_BINDING_MISMATCH")
        if gate.get(f"{label}_sha256") != sha256_path(path):
            raise RuntimeError(
                f"DEVELOPMENT_GATE_{label.upper()}_SHA256_BINDING_MISMATCH"
            )
    return gate


def http_get(url: str, attempts: int = 5) -> tuple[bytes, int, dict[str, str]]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return (
                    response.read(),
                    int(response.status),
                    {key.lower(): value for key, value in response.headers.items()},
                )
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
            time.sleep(0.75 * (attempt + 1))
    raise RuntimeError(f"DOWNLOAD_FAILED:{url}:{last_error}")


def parse_official_checksum(raw: bytes, expected_name: str) -> str:
    try:
        text = raw.decode("ascii").strip()
    except UnicodeDecodeError as exc:
        raise RuntimeError("CHECKSUM_NOT_ASCII") from exc
    match = re.fullmatch(r"([0-9a-fA-F]{64})(?:\s+\*?(\S+))?", text)
    if match is None:
        raise RuntimeError(f"CHECKSUM_FORMAT_INVALID:{text!r}")
    if match.group(2) is not None and Path(match.group(2)).name != expected_name:
        raise RuntimeError(f"CHECKSUM_FILENAME_MISMATCH:{match.group(2)}")
    return match.group(1).lower()


def validate_zip_member(raw: bytes, expected_member: str) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
            if bundle.namelist() != [expected_member]:
                raise RuntimeError(
                    f"ZIP_MEMBER_SET_INVALID:{bundle.namelist()}:{expected_member}"
                )
            info = bundle.getinfo(expected_member)
            if info.is_dir() or info.file_size <= 0:
                raise RuntimeError(f"ZIP_MEMBER_EMPTY_OR_DIRECTORY:{expected_member}")
            if bundle.testzip() is not None:
                raise RuntimeError(f"ZIP_CRC_FAILURE:{expected_member}")
    except zipfile.BadZipFile as exc:
        raise RuntimeError(f"BAD_ZIP:{expected_member}") from exc


def acquisition_sidecar_path(raw_dir: Path, archive_name: str) -> Path:
    return raw_dir / f"{archive_name}.acquisition.json"


def validate_acquisition_item(
    raw_dir: Path,
    item: dict[str, Any],
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
    expected_development_gate_digest: str | None = None,
) -> None:
    archive = raw_dir / item["archive_name"]
    checksum = raw_dir / item["checksum_name"]
    sidecar_path = raw_dir / item["acquisition_sidecar_name"]
    for path in (archive, checksum, sidecar_path):
        if not path.is_file():
            raise RuntimeError(f"ACQUISITION_FILE_MISSING:{path}")
    if sha256_path(archive) != item["archive_sha256"]:
        raise RuntimeError(f"ARCHIVE_SHA256_MISMATCH:{archive.name}")
    if sha256_path(checksum) != item["checksum_file_sha256"]:
        raise RuntimeError(f"CHECKSUM_FILE_SHA256_MISMATCH:{checksum.name}")
    official = parse_official_checksum(checksum.read_bytes(), archive.name)
    if official != item["official_archive_sha256"]:
        raise RuntimeError(f"OFFICIAL_CHECKSUM_BINDING_MISMATCH:{archive.name}")
    if item["archive_sha256"] != official:
        raise RuntimeError(f"OFFICIAL_ARCHIVE_SHA256_MISMATCH:{archive.name}")
    sidecar = read_json(sidecar_path)
    verify_bound_identity(sidecar, checkpoint, seal, f"acquisition:{archive.name}")
    if sidecar.get("archive_sha256") != item["archive_sha256"]:
        raise RuntimeError(f"ACQUISITION_SIDECAR_ARCHIVE_MISMATCH:{archive.name}")
    if sidecar.get("checksum_file_sha256") != item["checksum_file_sha256"]:
        raise RuntimeError(f"ACQUISITION_SIDECAR_CHECKSUM_MISMATCH:{archive.name}")
    if sidecar.get("canonical_digest") != item["acquisition_sidecar_digest"]:
        raise RuntimeError(f"ACQUISITION_SIDECAR_DIGEST_MISMATCH:{archive.name}")
    if (
        sidecar.get("development_gate_digest")
        != expected_development_gate_digest
    ):
        raise RuntimeError(
            f"ACQUISITION_DEVELOPMENT_GATE_BINDING_MISMATCH:{archive.name}"
        )


def fetch_phase(phase: str) -> None:
    if phase == "development" and phase_paths("evaluation")["root"].exists():
        raise RuntimeError("DEVELOPMENT_REJECTS_PREMATURE_EVALUATION_EVIDENCE")
    if phase == "evaluation":
        development_gate = verify_development_authorization()
    else:
        development_gate = None
    checkpoint, seal = verify_seal()
    paths = phase_paths(phase)
    if paths["manifest"].exists():
        validate_manifest(phase, checkpoint, seal)
        print(json.dumps({"status": "ALREADY_FETCHED", "phase": phase}))
        return
    if any(paths[key].exists() for key in ("preflight", "lock", "result", "replay", "gate", "diagnostics")):
        raise RuntimeError(f"FETCH_SEQUENCE_VIOLATION:{phase}")

    base_url = checkpoint["data_contract"]["base_url"].rstrip("/")
    bindings = source_bindings(checkpoint, seal)
    archives: list[dict[str, Any]] = []
    for month in phase_months(checkpoint, phase):
        archive_name = f"BTCUSDT-1h-{month}.zip"
        checksum_name = f"{archive_name}.CHECKSUM"
        member_name = f"BTCUSDT-1h-{month}.csv"
        archive_url = f"{base_url}/{archive_name}"
        checksum_url = f"{base_url}/{checksum_name}"
        sidecar_path = acquisition_sidecar_path(paths["raw"], archive_name)
        existing = [
            paths["raw"] / archive_name,
            paths["raw"] / checksum_name,
            sidecar_path,
        ]
        if any(path.exists() for path in existing):
            raise RuntimeError(
                f"PARTIAL_OR_UNMANIFESTED_ACQUISITION_REQUIRES_REVIEW:{month}"
            )

        checksum_raw, checksum_status, checksum_headers = http_get(checksum_url)
        official_sha = parse_official_checksum(checksum_raw, archive_name)
        archive_raw, archive_status, archive_headers = http_get(archive_url)
        archive_sha = sha256_bytes(archive_raw)
        if archive_sha != official_sha:
            raise RuntimeError(f"DOWNLOADED_ARCHIVE_CHECKSUM_MISMATCH:{archive_name}")
        validate_zip_member(archive_raw, member_name)
        atomic_write_bytes(paths["raw"] / checksum_name, checksum_raw)
        atomic_write_bytes(paths["raw"] / archive_name, archive_raw)
        sidecar = atomic_write_json(
            sidecar_path,
            {
                "artifact_kind": "RAW_ACQUISITION_SIDECAR",
                "generated_at_utc": utc_now(),
                "phase": phase,
                "month": month,
                "archive_name": archive_name,
                "archive_url": archive_url,
                "archive_http_status": archive_status,
                "archive_response_headers": archive_headers,
                "archive_bytes": len(archive_raw),
                "archive_sha256": archive_sha,
                "checksum_name": checksum_name,
                "checksum_url": checksum_url,
                "checksum_http_status": checksum_status,
                "checksum_response_headers": checksum_headers,
                "checksum_bytes": len(checksum_raw),
                "checksum_file_sha256": sha256_bytes(checksum_raw),
                "official_archive_sha256": official_sha,
                "csv_member": member_name,
                "source_bindings": bindings,
                "development_gate_digest": (
                    development_gate["canonical_digest"]
                    if development_gate is not None
                    else None
                ),
            },
        )
        item = {
            "month": month,
            "archive_name": archive_name,
            "archive_url": archive_url,
            "archive_bytes": len(archive_raw),
            "archive_sha256": archive_sha,
            "checksum_name": checksum_name,
            "checksum_url": checksum_url,
            "checksum_file_sha256": sha256_bytes(checksum_raw),
            "official_archive_sha256": official_sha,
            "csv_member": member_name,
            "acquisition_sidecar_name": sidecar_path.name,
            "acquisition_sidecar_digest": sidecar["canonical_digest"],
        }
        archives.append(item)

    manifest = atomic_write_json(
        paths["manifest"],
        {
            "artifact_kind": "PHASE_SOURCE_MANIFEST",
            "generated_at_utc": utc_now(),
            "phase": phase,
            "months": phase_months(checkpoint, phase),
            "archive_count": len(archives),
            "archives": archives,
            "source_bindings": bindings,
            "development_gate_digest": (
                development_gate["canonical_digest"]
                if development_gate is not None
                else None
            ),
        },
    )
    expected_gate_digest = (
        development_gate["canonical_digest"]
        if development_gate is not None
        else None
    )
    for item in manifest["archives"]:
        validate_acquisition_item(
            paths["raw"],
            item,
            checkpoint,
            seal,
            expected_gate_digest,
        )
    validate_manifest(phase, checkpoint, seal)
    print(
        json.dumps(
            {
                "status": "FETCHED",
                "phase": phase,
                "archives": len(archives),
                "manifest_digest": manifest["canonical_digest"],
            }
        )
    )


def validate_manifest(
    phase: str,
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
) -> dict[str, Any]:
    paths = phase_paths(phase)
    if not paths["manifest"].is_file():
        raise RuntimeError(f"SOURCE_MANIFEST_MISSING:{phase}")
    manifest = read_json(paths["manifest"])
    verify_bound_identity(manifest, checkpoint, seal, f"{phase}_manifest")
    if manifest.get("artifact_kind") != "PHASE_SOURCE_MANIFEST":
        raise RuntimeError(f"MANIFEST_KIND_INVALID:{phase}")
    if manifest.get("phase") != phase:
        raise RuntimeError(f"MANIFEST_PHASE_INVALID:{phase}")
    months = phase_months(checkpoint, phase)
    if manifest.get("months") != months:
        raise RuntimeError(f"MANIFEST_MONTHS_INVALID:{phase}")
    archives = manifest.get("archives")
    if not isinstance(archives, list) or len(archives) != len(months):
        raise RuntimeError(f"MANIFEST_ARCHIVE_COUNT_INVALID:{phase}")
    if manifest.get("archive_count") != len(months):
        raise RuntimeError(f"MANIFEST_RECORDED_COUNT_INVALID:{phase}")
    development_gate_digest: str | None
    if phase == "evaluation":
        development_gate_digest = verify_development_authorization()[
            "canonical_digest"
        ]
    else:
        development_gate_digest = None
    if manifest.get("development_gate_digest") != development_gate_digest:
        raise RuntimeError(f"MANIFEST_DEVELOPMENT_GATE_BINDING_MISMATCH:{phase}")
    for month, item in zip(months, archives):
        expected_archive = f"BTCUSDT-1h-{month}.zip"
        expected_checksum = f"{expected_archive}.CHECKSUM"
        expected_member = f"BTCUSDT-1h-{month}.csv"
        if item.get("month") != month:
            raise RuntimeError(f"MANIFEST_MONTH_ORDER_INVALID:{phase}:{month}")
        if item.get("archive_name") != expected_archive:
            raise RuntimeError(f"MANIFEST_ARCHIVE_NAME_INVALID:{phase}:{month}")
        if item.get("checksum_name") != expected_checksum:
            raise RuntimeError(f"MANIFEST_CHECKSUM_NAME_INVALID:{phase}:{month}")
        if item.get("csv_member") != expected_member:
            raise RuntimeError(f"MANIFEST_MEMBER_NAME_INVALID:{phase}:{month}")
        validate_acquisition_item(
            paths["raw"],
            item,
            checkpoint,
            seal,
            development_gate_digest,
        )
    return manifest


def timestamp_to_milliseconds(value: str) -> int:
    if not re.fullmatch(r"\d+", value):
        raise RuntimeError(f"TIMESTAMP_NOT_UNSIGNED_INTEGER:{value!r}")
    raw = int(value)
    if 1_000_000_000_000 <= raw < 10_000_000_000_000:
        if raw % 3_600_000:
            raise RuntimeError(f"MILLISECOND_TIMESTAMP_NOT_UTC_HOUR:{raw}")
        return raw
    if 1_000_000_000_000_000 <= raw < 10_000_000_000_000_000:
        if raw % 3_600_000_000:
            raise RuntimeError(f"MICROSECOND_TIMESTAMP_NOT_UTC_HOUR:{raw}")
        return raw // 1000
    raise RuntimeError(f"TIMESTAMP_MAGNITUDE_FORBIDDEN:{raw}")


def milliseconds_to_utc(value: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=value)


def parse_positive_decimal(value: str, label: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise RuntimeError(f"DECIMAL_PARSE_FAILURE:{label}:{value!r}") from exc
    if not parsed.is_finite() or parsed <= 0:
        raise RuntimeError(f"POSITIVE_FINITE_DECIMAL_REQUIRED:{label}:{value!r}")
    return parsed


def expected_required_milliseconds(
    checkpoint: dict[str, Any],
    phase: str,
) -> dict[str, list[int]]:
    output: dict[str, list[int]] = {}
    for event in phase_events(checkpoint, phase):
        anchors: list[tuple[str, datetime]] = [
            ("event", parse_utc(event["statement_utc"]))
        ]
        anchors.extend(
            (control["kind"], parse_utc(control["utc"]))
            for control in event["controls"]
        )
        for kind, anchor in anchors:
            label = f"{event['event_id']}:{kind}"
            output[label] = [
                int(value.timestamp()) * 1000 for value in window_timestamps(anchor)
            ]
    return output


def archive_member_bytes(
    archive_path: Path,
    expected_member: str,
) -> bytes:
    try:
        with zipfile.ZipFile(archive_path) as bundle:
            if bundle.namelist() != [expected_member]:
                raise RuntimeError(
                    f"ZIP_MEMBER_SET_INVALID:{archive_path.name}:{bundle.namelist()}"
                )
            if bundle.testzip() is not None:
                raise RuntimeError(f"ZIP_CRC_FAILURE:{archive_path.name}")
            return bundle.read(expected_member)
    except zipfile.BadZipFile as exc:
        raise RuntimeError(f"BAD_ZIP:{archive_path.name}") from exc


def structural_archive_scan(
    archive_path: Path,
    expected_member: str,
    expected_month: str,
) -> tuple[int, int, int, set[int]]:
    raw = archive_member_bytes(archive_path, expected_member)
    handle = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", newline="")
    reader = csv.reader(handle, strict=True)
    prior: int | None = None
    timestamps: set[int] = set()
    milliseconds_rows = 0
    microseconds_rows = 0
    row_count = 0
    for row_number, row in enumerate(reader, start=1):
        if len(row) != 12:
            raise RuntimeError(
                f"CSV_FIELD_COUNT_INVALID:{archive_path.name}:{row_number}:{len(row)}"
            )
        timestamp_text = row[0]
        timestamp_ms = timestamp_to_milliseconds(timestamp_text)
        if len(timestamp_text) == 13:
            milliseconds_rows += 1
        else:
            microseconds_rows += 1
        if prior is not None and timestamp_ms <= prior:
            raise RuntimeError(
                f"CSV_TIMESTAMP_NOT_STRICTLY_INCREASING:"
                f"{archive_path.name}:{row_number}"
            )
        if month_key(milliseconds_to_utc(timestamp_ms)) != expected_month:
            raise RuntimeError(
                f"CSV_TIMESTAMP_OUTSIDE_ARCHIVE_MONTH:"
                f"{archive_path.name}:{row_number}"
            )
        parse_positive_decimal(row[1], f"{archive_path.name}:{row_number}:open")
        prior = timestamp_ms
        timestamps.add(timestamp_ms)
        row_count += 1
    if row_count == 0:
        raise RuntimeError(f"CSV_EMPTY:{archive_path.name}")
    if len(timestamps) != row_count:
        raise RuntimeError(f"CSV_DUPLICATE_TIMESTAMPS:{archive_path.name}")
    return row_count, milliseconds_rows, microseconds_rows, timestamps


def preflight_phase(phase: str) -> None:
    if phase == "evaluation":
        development_gate = verify_development_authorization()
    else:
        development_gate = None
        if phase_paths("evaluation")["root"].exists():
            raise RuntimeError("DEVELOPMENT_REJECTS_PREMATURE_EVALUATION_EVIDENCE")
    checkpoint, seal = verify_seal()
    paths = phase_paths(phase)
    if paths["preflight"].exists():
        preflight = read_json(paths["preflight"])
        verify_bound_identity(preflight, checkpoint, seal, f"{phase}_preflight")
        print(
            json.dumps(
                {
                    "status": "ALREADY_PREFLIGHTED",
                    "phase": phase,
                    "passed": preflight.get("passed"),
                }
            )
        )
        return
    if any(paths[key].exists() for key in ("lock", "result", "replay", "gate", "diagnostics")):
        raise RuntimeError(f"PREFLIGHT_SEQUENCE_VIOLATION:{phase}")
    manifest = validate_manifest(phase, checkpoint, seal)
    required = expected_required_milliseconds(checkpoint, phase)
    try:
        available: set[int] = set()
        archive_summaries: list[dict[str, Any]] = []
        total_rows = 0
        total_ms_rows = 0
        total_us_rows = 0
        for item in manifest["archives"]:
            archive_path = paths["raw"] / item["archive_name"]
            rows, ms_rows, us_rows, timestamps = structural_archive_scan(
                archive_path,
                item["csv_member"],
                item["month"],
            )
            total_rows += rows
            total_ms_rows += ms_rows
            total_us_rows += us_rows
            available.update(timestamps)
            archive_summaries.append(
                {
                    "month": item["month"],
                    "rows": rows,
                    "millisecond_timestamp_rows": ms_rows,
                    "microsecond_timestamp_rows": us_rows,
                    "first_timestamp_utc": iso_z(
                        milliseconds_to_utc(min(timestamps))
                    ),
                    "last_timestamp_utc": iso_z(
                        milliseconds_to_utc(max(timestamps))
                    ),
                }
            )
        window_summaries: list[dict[str, Any]] = []
        for label, timestamps in required.items():
            missing = [value for value in timestamps if value not in available]
            if missing:
                raise RuntimeError(
                    f"REQUIRED_WINDOW_INCOMPLETE:{label}:"
                    f"{[iso_z(milliseconds_to_utc(value)) for value in missing]}"
                )
            window_summaries.append(
                {
                    "window_id": label,
                    "required_bars": len(timestamps),
                    "complete": True,
                    "first_timestamp_utc": iso_z(
                        milliseconds_to_utc(timestamps[0])
                    ),
                    "last_timestamp_utc": iso_z(
                        milliseconds_to_utc(timestamps[-1])
                    ),
                }
            )
        passed = True
        conclusion = "STRUCTURE_AND_REQUIRED_WINDOWS_COMPLETE"
        failure = None
    except Exception as exc:
        archive_summaries = []
        window_summaries = []
        total_rows = 0
        total_ms_rows = 0
        total_us_rows = 0
        passed = False
        conclusion = "CANNOT_DETERMINE"
        failure = f"{type(exc).__name__}:{exc}"

    preflight = atomic_write_json(
        paths["preflight"],
        {
            "artifact_kind": "PHASE_STRUCTURAL_PREFLIGHT",
            "generated_at_utc": utc_now(),
            "phase": phase,
            "passed": passed,
            "conclusion": conclusion,
            "failure": failure,
            "manifest_canonical_digest": manifest["canonical_digest"],
            "manifest_sha256": sha256_path(paths["manifest"]),
            "archive_count": len(manifest["archives"]),
            "archive_summaries": archive_summaries,
            "total_rows": total_rows,
            "millisecond_timestamp_rows": total_ms_rows,
            "microsecond_timestamp_rows": total_us_rows,
            "required_window_count": len(required),
            "required_unique_bar_count": len(
                {value for timestamps in required.values() for value in timestamps}
            ),
            "window_summaries": window_summaries,
            "outcome_statistics_computed": False,
            "selected_prices_persisted": False,
            "source_bindings": source_bindings(checkpoint, seal),
            "development_gate_digest": (
                development_gate["canonical_digest"]
                if development_gate is not None
                else None
            ),
        },
    )
    print(
        json.dumps(
            {
                "status": conclusion,
                "phase": phase,
                "passed": passed,
                "preflight_digest": preflight["canonical_digest"],
            }
        )
    )
    if not passed:
        raise RuntimeError(f"STRUCTURAL_PREFLIGHT_FAILED:{failure}")


def randomization_stream(
    *,
    vector_length: int,
    draws: int,
    seed: int,
    values: list[Decimal] | None = None,
) -> dict[str, Any]:
    if vector_length <= 0 or draws <= 0:
        raise RuntimeError("RANDOMIZATION_DIMENSIONS_MUST_BE_POSITIVE")
    if values is not None and len(values) != vector_length:
        raise RuntimeError("RANDOMIZATION_VECTOR_LENGTH_MISMATCH")
    integers: list[int] | None
    observed_sum: int | None
    if values is None:
        integers = None
        observed_sum = None
    else:
        minimum_exponent = min(value.as_tuple().exponent for value in values)
        multiplier = Decimal(10) ** (-minimum_exponent)
        integers = [int(value * multiplier) for value in values]
        if any(Decimal(integer) / multiplier != value for integer, value in zip(integers, values)):
            raise RuntimeError("DECIMAL_INTEGER_SCALING_NOT_EXACT")
        observed_sum = sum(integers)

    generator = random.Random(seed)
    digest = hashlib.sha256()
    byte_buffer = bytearray()
    current_byte = 0
    bits_in_byte = 0
    exceedances = 0
    for _draw in range(draws):
        randomized_sum = 0
        for index in range(vector_length):
            bit = generator.getrandbits(1)
            current_byte = (current_byte << 1) | bit
            bits_in_byte += 1
            if bits_in_byte == 8:
                byte_buffer.append(current_byte)
                current_byte = 0
                bits_in_byte = 0
                if len(byte_buffer) >= 8192:
                    digest.update(byte_buffer)
                    byte_buffer.clear()
            if integers is not None:
                randomized_sum += integers[index] if bit else -integers[index]
        if observed_sum is not None and randomized_sum >= observed_sum:
            exceedances += 1
    if bits_in_byte:
        byte_buffer.append(current_byte << (8 - bits_in_byte))
    if byte_buffer:
        digest.update(byte_buffer)
    output: dict[str, Any] = {
        "vector_length": vector_length,
        "draws": draws,
        "seed": seed,
        "packing": "draw-major,event-minor,MSB-first,final-byte-zero-padded",
        "sign_bit_stream_sha256": digest.hexdigest(),
    }
    if observed_sum is not None:
        output.update(
            {
                "exceedances_including_ties": exceedances,
                "p_numerator": exceedances + 1,
                "p_denominator": draws + 1,
                "p_value": decimal_string(
                    Decimal(exceedances + 1) / Decimal(draws + 1)
                ),
            }
        )
    return output


def validate_preflight(
    phase: str,
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
    manifest: dict[str, Any],
) -> dict[str, Any]:
    path = phase_paths(phase)["preflight"]
    if not path.is_file():
        raise RuntimeError(f"PREFLIGHT_MISSING:{phase}")
    value = read_json(path)
    verify_bound_identity(value, checkpoint, seal, f"{phase}_preflight")
    if value.get("phase") != phase or value.get("passed") is not True:
        raise RuntimeError(f"PREFLIGHT_NOT_PASSED:{phase}")
    if value.get("manifest_canonical_digest") != manifest["canonical_digest"]:
        raise RuntimeError(f"PREFLIGHT_MANIFEST_DIGEST_MISMATCH:{phase}")
    if value.get("manifest_sha256") != sha256_path(phase_paths(phase)["manifest"]):
        raise RuntimeError(f"PREFLIGHT_MANIFEST_SHA256_MISMATCH:{phase}")
    expected_windows = len(phase_events(checkpoint, phase)) * 3
    if value.get("required_window_count") != expected_windows:
        raise RuntimeError(f"PREFLIGHT_WINDOW_COUNT_MISMATCH:{phase}")
    if value.get("required_unique_bar_count") != expected_windows * 25:
        raise RuntimeError(f"PREFLIGHT_BAR_COUNT_MISMATCH:{phase}")
    if value.get("outcome_statistics_computed") is not False:
        raise RuntimeError(f"PREFLIGHT_OUTCOME_CONTAMINATION:{phase}")
    if value.get("selected_prices_persisted") is not False:
        raise RuntimeError(f"PREFLIGHT_PRICE_CONTAMINATION:{phase}")
    expected_development_gate_digest = (
        verify_development_authorization()["canonical_digest"]
        if phase == "evaluation"
        else None
    )
    if (
        value.get("development_gate_digest")
        != expected_development_gate_digest
    ):
        raise RuntimeError(
            f"PREFLIGHT_DEVELOPMENT_GATE_BINDING_MISMATCH:{phase}"
        )
    return value


def lock_phase(phase: str) -> None:
    if phase == "evaluation":
        development_gate = verify_development_authorization()
    else:
        development_gate = None
        if phase_paths("evaluation")["root"].exists():
            raise RuntimeError("DEVELOPMENT_REJECTS_PREMATURE_EVALUATION_EVIDENCE")
    checkpoint, seal = verify_seal()
    paths = phase_paths(phase)
    if paths["lock"].exists():
        lock = read_json(paths["lock"])
        verify_bound_identity(lock, checkpoint, seal, f"{phase}_lock")
        print(json.dumps({"status": "ALREADY_LOCKED", "phase": phase}))
        return
    if any(paths[key].exists() for key in ("result", "replay", "gate", "diagnostics")):
        raise RuntimeError(f"LOCK_REJECTS_EXISTING_OUTCOME_ARTIFACT:{phase}")
    manifest = validate_manifest(phase, checkpoint, seal)
    preflight = validate_preflight(phase, checkpoint, seal, manifest)
    randomization = checkpoint["randomization"]
    lengths = [len(phase_events(checkpoint, phase))]
    if phase == "evaluation":
        lengths.append(len(checkpoint["events"]))
    streams = {
        str(length): randomization_stream(
            vector_length=length,
            draws=int(randomization["draws"]),
            seed=int(randomization["seed"]),
        )
        for length in lengths
    }
    lock = atomic_write_json(
        paths["lock"],
        {
            "artifact_kind": "PHASE_PRE_RESULT_LOCK",
            "generated_at_utc": utc_now(),
            "phase": phase,
            "manifest_canonical_digest": manifest["canonical_digest"],
            "manifest_sha256": sha256_path(paths["manifest"]),
            "preflight_canonical_digest": preflight["canonical_digest"],
            "preflight_sha256": sha256_path(paths["preflight"]),
            "event_count": len(phase_events(checkpoint, phase)),
            "randomization_streams": streams,
            "environment": environment_identity(),
            "source_bindings": source_bindings(checkpoint, seal),
            "development_gate_digest": (
                development_gate["canonical_digest"]
                if development_gate is not None
                else None
            ),
            "statement": (
                "Source bytes, structural completeness, code identity, Python "
                "identity and sign-bit streams were locked before outcome calculation."
            ),
        },
    )
    print(
        json.dumps(
            {
                "status": "PRE_RESULT_LOCKED",
                "phase": phase,
                "lock_digest": lock["canonical_digest"],
            }
        )
    )


def validate_lock(
    phase: str,
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
    manifest: dict[str, Any],
    preflight: dict[str, Any],
) -> dict[str, Any]:
    path = phase_paths(phase)["lock"]
    if not path.is_file():
        raise RuntimeError(f"PRE_RESULT_LOCK_MISSING:{phase}")
    value = read_json(path)
    verify_bound_identity(value, checkpoint, seal, f"{phase}_lock")
    if value.get("phase") != phase:
        raise RuntimeError(f"LOCK_PHASE_MISMATCH:{phase}")
    if value.get("manifest_canonical_digest") != manifest["canonical_digest"]:
        raise RuntimeError(f"LOCK_MANIFEST_DIGEST_MISMATCH:{phase}")
    if value.get("manifest_sha256") != sha256_path(phase_paths(phase)["manifest"]):
        raise RuntimeError(f"LOCK_MANIFEST_SHA256_MISMATCH:{phase}")
    if value.get("preflight_canonical_digest") != preflight["canonical_digest"]:
        raise RuntimeError(f"LOCK_PREFLIGHT_DIGEST_MISMATCH:{phase}")
    if value.get("preflight_sha256") != sha256_path(phase_paths(phase)["preflight"]):
        raise RuntimeError(f"LOCK_PREFLIGHT_SHA256_MISMATCH:{phase}")
    if value.get("environment") != environment_identity():
        raise RuntimeError(f"LOCK_RUNTIME_ENVIRONMENT_MISMATCH:{phase}")
    expected_development_gate_digest = (
        verify_development_authorization()["canonical_digest"]
        if phase == "evaluation"
        else None
    )
    if (
        value.get("development_gate_digest")
        != expected_development_gate_digest
    ):
        raise RuntimeError(f"LOCK_DEVELOPMENT_GATE_BINDING_MISMATCH:{phase}")
    randomization = checkpoint["randomization"]
    expected_lengths = [len(phase_events(checkpoint, phase))]
    if phase == "evaluation":
        expected_lengths.append(len(checkpoint["events"]))
    for length in expected_lengths:
        expected = randomization_stream(
            vector_length=length,
            draws=int(randomization["draws"]),
            seed=int(randomization["seed"]),
        )
        if value.get("randomization_streams", {}).get(str(length)) != expected:
            raise RuntimeError(f"LOCK_SIGN_STREAM_MISMATCH:{phase}:{length}")
    return value


def decimal_string(value: Decimal) -> str:
    if not value.is_finite():
        raise RuntimeError("NONFINITE_DECIMAL_CANNOT_BE_SERIALIZED")
    if value == 0:
        return "0"
    rendered = format(value, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered


def parse_phase_prices_main(
    phase: str,
    manifest: dict[str, Any],
) -> dict[int, Decimal]:
    paths = phase_paths(phase)
    prices: dict[int, Decimal] = {}
    for item in manifest["archives"]:
        archive_path = paths["raw"] / item["archive_name"]
        raw = archive_member_bytes(archive_path, item["csv_member"])
        text = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", newline="")
        reader = csv.reader(text, strict=True)
        prior: int | None = None
        for row_number, row in enumerate(reader, start=1):
            if len(row) != 12:
                raise RuntimeError(
                    f"MAIN_FIELD_COUNT_INVALID:{archive_path.name}:{row_number}"
                )
            timestamp_ms = timestamp_to_milliseconds(row[0])
            if month_key(milliseconds_to_utc(timestamp_ms)) != item["month"]:
                raise RuntimeError(
                    f"MAIN_TIMESTAMP_MONTH_INVALID:{archive_path.name}:{row_number}"
                )
            if prior is not None and timestamp_ms <= prior:
                raise RuntimeError(
                    f"MAIN_TIMESTAMP_ORDER_INVALID:{archive_path.name}:{row_number}"
                )
            if timestamp_ms in prices:
                raise RuntimeError(f"MAIN_DUPLICATE_TIMESTAMP:{timestamp_ms}")
            prices[timestamp_ms] = parse_positive_decimal(
                row[1],
                f"main:{archive_path.name}:{row_number}:open",
            )
            prior = timestamp_ms
    return prices


def replay_timestamp_to_milliseconds(value: str) -> int:
    if not value or any(character < "0" or character > "9" for character in value):
        raise RuntimeError(f"REPLAY_TIMESTAMP_NOT_INTEGER:{value!r}")
    raw = int(value, 10)
    digits = len(value)
    if digits == 13 and 1_000_000_000_000 <= raw < 10_000_000_000_000:
        divisor = 3_600_000
        normalized = raw
    elif (
        digits == 16
        and 1_000_000_000_000_000 <= raw < 10_000_000_000_000_000
    ):
        divisor = 3_600_000_000
        normalized = raw // 1000
    else:
        raise RuntimeError(f"REPLAY_TIMESTAMP_MAGNITUDE_INVALID:{value}")
    if raw % divisor != 0:
        raise RuntimeError(f"REPLAY_TIMESTAMP_NOT_HOUR_BOUNDARY:{value}")
    return normalized


def parse_phase_prices_replay(
    phase: str,
    manifest: dict[str, Any],
) -> dict[int, Decimal]:
    paths = phase_paths(phase)
    prices: dict[int, Decimal] = {}
    for item in manifest["archives"]:
        archive_path = paths["raw"] / item["archive_name"]
        raw = archive_member_bytes(archive_path, item["csv_member"])
        prior: int | None = None
        for row_number, raw_line in enumerate(raw.splitlines(), start=1):
            try:
                line = raw_line.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise RuntimeError(
                    f"REPLAY_UTF8_FAILURE:{archive_path.name}:{row_number}"
                ) from exc
            fields = line.split(",")
            if len(fields) != 12:
                raise RuntimeError(
                    f"REPLAY_FIELD_COUNT_INVALID:"
                    f"{archive_path.name}:{row_number}:{len(fields)}"
                )
            timestamp_ms = replay_timestamp_to_milliseconds(fields[0])
            stamp = milliseconds_to_utc(timestamp_ms)
            expected_year, expected_month = (
                int(part) for part in item["month"].split("-")
            )
            if (stamp.year, stamp.month) != (expected_year, expected_month):
                raise RuntimeError(
                    f"REPLAY_TIMESTAMP_MONTH_INVALID:"
                    f"{archive_path.name}:{row_number}"
                )
            if prior is not None and not timestamp_ms > prior:
                raise RuntimeError(
                    f"REPLAY_TIMESTAMP_ORDER_INVALID:"
                    f"{archive_path.name}:{row_number}"
                )
            if timestamp_ms in prices:
                raise RuntimeError(f"REPLAY_DUPLICATE_TIMESTAMP:{timestamp_ms}")
            try:
                open_value = Decimal(fields[1])
            except InvalidOperation as exc:
                raise RuntimeError(
                    f"REPLAY_OPEN_PARSE_FAILURE:"
                    f"{archive_path.name}:{row_number}"
                ) from exc
            if not open_value.is_finite() or not open_value > Decimal(0):
                raise RuntimeError(
                    f"REPLAY_OPEN_INVALID:{archive_path.name}:{row_number}"
                )
            prices[timestamp_ms] = open_value
            prior = timestamp_ms
    return prices


def require_window_prices(
    prices: dict[int, Decimal],
    anchor: datetime,
    label: str,
) -> list[Decimal]:
    values: list[Decimal] = []
    for stamp in window_timestamps(anchor):
        timestamp_ms = int(stamp.timestamp()) * 1000
        if timestamp_ms not in prices:
            raise RuntimeError(f"MAIN_REQUIRED_OPEN_MISSING:{label}:{iso_z(stamp)}")
        values.append(prices[timestamp_ms])
    if len(values) != 25:
        raise RuntimeError(f"MAIN_WINDOW_LENGTH_INVALID:{label}")
    return values


def require_window_prices_replay(
    prices: dict[int, Decimal],
    anchor_text: str,
    label: str,
) -> tuple[Decimal, Decimal]:
    anchor = parse_utc(anchor_text)
    first_ms = int((anchor - timedelta(hours=25)).timestamp()) * 1000
    last_ms = int((anchor - timedelta(hours=1)).timestamp()) * 1000
    current = first_ms
    count = 0
    first: Decimal | None = None
    last: Decimal | None = None
    while current <= last_ms:
        if current not in prices:
            raise RuntimeError(
                f"REPLAY_REQUIRED_OPEN_MISSING:"
                f"{label}:{iso_z(milliseconds_to_utc(current))}"
            )
        if first is None:
            first = prices[current]
        last = prices[current]
        count += 1
        current += 3_600_000
    if count != 25 or first is None or last is None:
        raise RuntimeError(f"REPLAY_WINDOW_LENGTH_INVALID:{label}:{count}")
    return first, last


def compute_event_rows_main(
    checkpoint: dict[str, Any],
    phase: str,
    prices: dict[int, Decimal],
) -> list[dict[str, Any]]:
    base_cost = Decimal(checkpoint["costs_round_trip_all_in"]["base"])
    stress_cost = Decimal(checkpoint["costs_round_trip_all_in"]["stress"])
    rows: list[dict[str, Any]] = []
    for event in phase_events(checkpoint, phase):
        event_anchor = parse_utc(event["statement_utc"])
        event_prices = require_window_prices(
            prices,
            event_anchor,
            f"{event['event_id']}:event",
        )
        event_gross = event_prices[-1] / event_prices[0] - Decimal(1)
        control_returns: list[Decimal] = []
        for control in event["controls"]:
            control_prices = require_window_prices(
                prices,
                parse_utc(control["utc"]),
                f"{event['event_id']}:{control['kind']}",
            )
            control_returns.append(
                control_prices[-1] / control_prices[0] - Decimal(1)
            )
        matched_control = sum(control_returns, Decimal(0)) / Decimal(2)
        base_net = event_gross - base_cost
        stress_net = event_gross - stress_cost
        difference = base_net - matched_control
        rows.append(
            {
                "event_id": event["event_id"],
                "phase": phase,
                "period_label": event["period_label"],
                "statement_utc": event["statement_utc"],
                "event_gross": decimal_string(event_gross),
                "base_event_net": decimal_string(base_net),
                "stress_event_net": decimal_string(stress_net),
                "matched_control_gross": decimal_string(matched_control),
                "d_i": decimal_string(difference),
            }
        )
    return rows


def compute_event_rows_replay(
    checkpoint: dict[str, Any],
    phase: str,
    prices: dict[int, Decimal],
) -> list[dict[str, Any]]:
    base_cost = Decimal(str(checkpoint["costs_round_trip_all_in"]["base"]))
    stress_cost = Decimal(str(checkpoint["costs_round_trip_all_in"]["stress"]))
    output: list[dict[str, Any]] = []
    for specification in phase_events(checkpoint, phase):
        event_first, event_last = require_window_prices_replay(
            prices,
            specification["statement_utc"],
            f"{specification['event_id']}:event",
        )
        gross = event_last / event_first - Decimal("1")
        controls: list[Decimal] = []
        for control_specification in specification["controls"]:
            control_first, control_last = require_window_prices_replay(
                prices,
                control_specification["utc"],
                f"{specification['event_id']}:{control_specification['kind']}",
            )
            controls.append(
                control_last / control_first - Decimal("1")
            )
        control_mean = (controls[0] + controls[1]) / Decimal("2")
        net_base = gross - base_cost
        net_stress = gross - stress_cost
        paired = net_base - control_mean
        output.append(
            {
                "event_id": specification["event_id"],
                "phase": phase,
                "period_label": specification["period_label"],
                "statement_utc": specification["statement_utc"],
                "event_gross": decimal_string(gross),
                "base_event_net": decimal_string(net_base),
                "stress_event_net": decimal_string(net_stress),
                "matched_control_gross": decimal_string(control_mean),
                "d_i": decimal_string(paired),
            }
        )
    return output


def main_metric_summary(
    rows: list[dict[str, Any]],
    analysis_key: str,
    checkpoint: dict[str, Any],
    expected_stream: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, bool]]:
    if not rows:
        raise RuntimeError("MAIN_METRICS_REQUIRE_ROWS")
    differences = [Decimal(row["d_i"]) for row in rows]
    base_values = [Decimal(row["base_event_net"]) for row in rows]
    stress_values = [Decimal(row["stress_event_net"]) for row in rows]
    mean_difference = sum(differences, Decimal(0)) / Decimal(len(rows))
    randomization = randomization_stream(
        vector_length=len(rows),
        draws=int(checkpoint["randomization"]["draws"]),
        seed=int(checkpoint["randomization"]["seed"]),
        values=differences,
    )
    if randomization["sign_bit_stream_sha256"] != expected_stream[
        "sign_bit_stream_sha256"
    ]:
        raise RuntimeError(f"MAIN_SIGN_STREAM_MISMATCH:{analysis_key}")

    positive_base_count = sum(value > 0 for value in base_values)
    positive_base_fraction = Decimal(positive_base_count) / Decimal(len(rows))
    equity = Decimal(1)
    high_water = Decimal(1)
    minimum_drawdown = Decimal(0)
    for value in stress_values:
        equity *= Decimal(1) + value
        if equity > high_water:
            high_water = equity
        drawdown = equity / high_water - Decimal(1)
        if drawdown < minimum_drawdown:
            minimum_drawdown = drawdown
    compounded = equity - Decimal(1)

    period_returns: dict[str, str] = {}
    for period in dict.fromkeys(row["period_label"] for row in rows):
        period_equity = Decimal(1)
        for row in rows:
            if row["period_label"] == period:
                period_equity *= Decimal(1) + Decimal(row["stress_event_net"])
        period_returns[period] = decimal_string(period_equity - Decimal(1))

    positive_values = [value for value in stress_values if value > 0]
    concentration: Decimal | None
    if positive_values:
        concentration = max(positive_values) / sum(positive_values, Decimal(0))
    else:
        concentration = None

    metrics = {
        "event_count": len(rows),
        "mean_base_matched_excess": decimal_string(mean_difference),
        "sign_flip_exceedances_including_ties": randomization[
            "exceedances_including_ties"
        ],
        "sign_flip_p_numerator": randomization["p_numerator"],
        "sign_flip_p_denominator": randomization["p_denominator"],
        "sign_flip_p_value": randomization["p_value"],
        "sign_bit_stream_sha256": randomization["sign_bit_stream_sha256"],
        "base_positive_event_count": positive_base_count,
        "base_positive_event_fraction": decimal_string(positive_base_fraction),
        "stress_compounded_return": decimal_string(compounded),
        "stress_exit_equity_mdd": decimal_string(minimum_drawdown),
        "period_stress_returns": period_returns,
        "positive_stress_event_count": len(positive_values),
        "positive_stress_concentration": (
            decimal_string(concentration) if concentration is not None else None
        ),
    }
    gates = evaluate_gates_main(metrics, analysis_key, checkpoint)
    return metrics, gates


def evaluate_gates_main(
    metrics: dict[str, Any],
    analysis_key: str,
    checkpoint: dict[str, Any],
) -> dict[str, bool]:
    specification = checkpoint["gates"][analysis_key]
    if analysis_key == "combined_consistency":
        labels = specification["full_year_labels"]
        required_nonnegative = specification["nonnegative_full_years_min"]
    else:
        labels = specification["period_labels"]
        required_nonnegative = specification["nonnegative_periods_min"]
    period_returns = metrics["period_stress_returns"]
    nonnegative_periods = sum(
        label in period_returns and Decimal(period_returns[label]) >= 0
        for label in labels
    )
    concentration = metrics["positive_stress_concentration"]
    p_pass = (
        Decimal(metrics["sign_flip_p_numerator"])
        <= Decimal(metrics["sign_flip_p_denominator"])
        * Decimal(specification["sign_flip_p_max_inclusive"])
    )
    return {
        "event_and_window_completeness": (
            metrics["event_count"] == specification["required_events"]
        ),
        "mean_base_matched_excess": (
            Decimal(metrics["mean_base_matched_excess"])
            >= Decimal(specification["mean_base_matched_excess_min_inclusive"])
        ),
        "conditional_sign_flip": p_pass,
        "base_positive_event_fraction": (
            Decimal(metrics["base_positive_event_fraction"])
            >= Decimal(specification["base_positive_event_fraction_min_inclusive"])
        ),
        "stress_compound_and_exit_mdd": (
            Decimal(metrics["stress_compounded_return"])
            > Decimal(specification["stress_compounded_return_min_exclusive"])
            and Decimal(metrics["stress_exit_equity_mdd"])
            >= Decimal(specification["stress_exit_equity_mdd_min_inclusive"])
        ),
        "declared_period_breadth": nonnegative_periods >= required_nonnegative,
        "positive_stress_concentration": (
            metrics["positive_stress_event_count"] > 0
            and concentration is not None
            and Decimal(concentration)
            <= Decimal(
                specification[
                    "positive_stress_contribution_max_inclusive"
                ]
            )
        ),
    }


def replay_metric_summary(
    records: list[dict[str, Any]],
    analysis_key: str,
    checkpoint: dict[str, Any],
    expected_stream: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, bool]]:
    count = len(records)
    if count == 0:
        raise RuntimeError("REPLAY_METRICS_REQUIRE_ROWS")
    d_vector = [Decimal(record["d_i"]) for record in records]
    base_vector = [Decimal(record["base_event_net"]) for record in records]
    stress_vector = [Decimal(record["stress_event_net"]) for record in records]
    d_mean = sum(d_vector, Decimal("0")) / Decimal(count)
    randomized = randomization_stream(
        vector_length=count,
        draws=int(checkpoint["randomization"]["draws"]),
        seed=int(checkpoint["randomization"]["seed"]),
        values=d_vector,
    )
    if randomized["sign_bit_stream_sha256"] != expected_stream[
        "sign_bit_stream_sha256"
    ]:
        raise RuntimeError(f"REPLAY_SIGN_STREAM_MISMATCH:{analysis_key}")

    winning_base = len([number for number in base_vector if number > Decimal("0")])
    winning_share = Decimal(winning_base) / Decimal(count)
    running_equity = Decimal("1")
    peak_equity = Decimal("1")
    worst_drawdown = Decimal("0")
    for event_return in stress_vector:
        running_equity = running_equity * (Decimal("1") + event_return)
        peak_equity = max(peak_equity, running_equity)
        candidate_drawdown = running_equity / peak_equity - Decimal("1")
        worst_drawdown = min(worst_drawdown, candidate_drawdown)
    total_return = running_equity - Decimal("1")

    declared_periods: dict[str, str] = {}
    ordered_periods = list(dict.fromkeys(record["period_label"] for record in records))
    for label in ordered_periods:
        accumulator = Decimal("1")
        for record in records:
            if record["period_label"] == label:
                accumulator = accumulator * (
                    Decimal("1") + Decimal(record["stress_event_net"])
                )
        declared_periods[label] = decimal_string(accumulator - Decimal("1"))

    positive_contributions = [
        number for number in stress_vector if number > Decimal("0")
    ]
    if positive_contributions:
        largest_share = max(positive_contributions) / sum(
            positive_contributions,
            Decimal("0"),
        )
        largest_share_text: str | None = decimal_string(largest_share)
    else:
        largest_share_text = None
    metrics = {
        "event_count": count,
        "mean_base_matched_excess": decimal_string(d_mean),
        "sign_flip_exceedances_including_ties": randomized[
            "exceedances_including_ties"
        ],
        "sign_flip_p_numerator": randomized["p_numerator"],
        "sign_flip_p_denominator": randomized["p_denominator"],
        "sign_flip_p_value": randomized["p_value"],
        "sign_bit_stream_sha256": randomized["sign_bit_stream_sha256"],
        "base_positive_event_count": winning_base,
        "base_positive_event_fraction": decimal_string(winning_share),
        "stress_compounded_return": decimal_string(total_return),
        "stress_exit_equity_mdd": decimal_string(worst_drawdown),
        "period_stress_returns": declared_periods,
        "positive_stress_event_count": len(positive_contributions),
        "positive_stress_concentration": largest_share_text,
    }
    specification = checkpoint["gates"][analysis_key]
    if analysis_key == "combined_consistency":
        required_labels = specification["full_year_labels"]
        minimum_nonnegative = specification["nonnegative_full_years_min"]
    else:
        required_labels = specification["period_labels"]
        minimum_nonnegative = specification["nonnegative_periods_min"]
    breadth = sum(
        label in declared_periods and Decimal(declared_periods[label]) >= Decimal("0")
        for label in required_labels
    )
    gates = {
        "event_and_window_completeness": count == specification["required_events"],
        "mean_base_matched_excess": (
            d_mean
            >= Decimal(specification["mean_base_matched_excess_min_inclusive"])
        ),
        "conditional_sign_flip": (
            Decimal(randomized["p_numerator"])
            <= Decimal(randomized["p_denominator"])
            * Decimal(specification["sign_flip_p_max_inclusive"])
        ),
        "base_positive_event_fraction": (
            winning_share
            >= Decimal(
                specification["base_positive_event_fraction_min_inclusive"]
            )
        ),
        "stress_compound_and_exit_mdd": (
            total_return
            > Decimal(specification["stress_compounded_return_min_exclusive"])
            and worst_drawdown
            >= Decimal(specification["stress_exit_equity_mdd_min_inclusive"])
        ),
        "declared_period_breadth": breadth >= minimum_nonnegative,
        "positive_stress_concentration": (
            len(positive_contributions) > 0
            and largest_share_text is not None
            and Decimal(largest_share_text)
            <= Decimal(
                specification[
                    "positive_stress_contribution_max_inclusive"
                ]
            )
        ),
    }
    return metrics, gates


def analysis_record(
    rows: list[dict[str, Any]],
    analysis_key: str,
    checkpoint: dict[str, Any],
    lock: dict[str, Any],
    *,
    replay: bool,
) -> dict[str, Any]:
    stream = lock["randomization_streams"][str(len(rows))]
    if replay:
        metrics, gates = replay_metric_summary(
            rows,
            analysis_key,
            checkpoint,
            stream,
        )
    else:
        metrics, gates = main_metric_summary(
            rows,
            analysis_key,
            checkpoint,
            stream,
        )
    return {
        "analysis_key": analysis_key,
        "metrics": metrics,
        "gates": gates,
        "all_gates_pass": all(gates.values()),
    }


def phase_ready_artifacts(
    phase: str,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
]:
    if phase == "evaluation":
        development_gate = verify_development_authorization()
    else:
        development_gate = {}
        if phase_paths("evaluation")["root"].exists():
            raise RuntimeError("DEVELOPMENT_REJECTS_PREMATURE_EVALUATION_EVIDENCE")
    checkpoint, seal = verify_seal()
    manifest = validate_manifest(phase, checkpoint, seal)
    preflight = validate_preflight(phase, checkpoint, seal, manifest)
    lock = validate_lock(phase, checkpoint, seal, manifest, preflight)
    return checkpoint, seal, manifest, preflight, lock | {
        "_development_gate": development_gate
    }


def result_identity(
    phase: str,
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
    manifest: dict[str, Any],
    preflight: dict[str, Any],
    lock: dict[str, Any],
) -> dict[str, Any]:
    development_gate = lock.get("_development_gate", {})
    return {
        "phase": phase,
        "manifest_canonical_digest": manifest["canonical_digest"],
        "manifest_sha256": sha256_path(phase_paths(phase)["manifest"]),
        "preflight_canonical_digest": preflight["canonical_digest"],
        "preflight_sha256": sha256_path(phase_paths(phase)["preflight"]),
        "lock_canonical_digest": lock["canonical_digest"],
        "lock_sha256": sha256_path(phase_paths(phase)["lock"]),
        "development_gate_canonical_digest": (
            development_gate.get("canonical_digest") if development_gate else None
        ),
        "source_bindings": source_bindings(checkpoint, seal),
    }


def validate_result_identity(
    artifact: dict[str, Any],
    phase: str,
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
    manifest: dict[str, Any],
    preflight: dict[str, Any],
    lock: dict[str, Any],
    label: str,
) -> None:
    verify_bound_identity(artifact, checkpoint, seal, label)
    expected = result_identity(
        phase,
        checkpoint,
        seal,
        manifest,
        preflight,
        lock,
    )
    if artifact.get("identity") != expected:
        raise RuntimeError(f"RESULT_IDENTITY_MISMATCH:{label}")


def analyze_phase(phase: str, *, replay: bool) -> None:
    checkpoint, seal, manifest, preflight, lock = phase_ready_artifacts(phase)
    paths = phase_paths(phase)
    target = paths["replay"] if replay else paths["result"]
    engine = "independent_replay" if replay else "main"
    if target.exists():
        artifact = read_json(target)
        validate_result_identity(
            artifact,
            phase,
            checkpoint,
            seal,
            manifest,
            preflight,
            lock,
            f"{phase}_{engine}",
        )
        print(json.dumps({"status": "ALREADY_ANALYZED", "phase": phase, "engine": engine}))
        return
    if paths["gate"].exists() or paths["diagnostics"].exists():
        raise RuntimeError(f"ANALYSIS_AFTER_GATE_FORBIDDEN:{phase}:{engine}")
    if replay and not paths["result"].is_file():
        raise RuntimeError(f"REPLAY_REQUIRES_MAIN_RESULT:{phase}")
    if not replay and paths["replay"].exists():
        raise RuntimeError(f"MAIN_RESULT_MUST_PRECEDE_REPLAY:{phase}")

    if replay:
        prices = parse_phase_prices_replay(phase, manifest)
        rows = compute_event_rows_replay(checkpoint, phase, prices)
    else:
        prices = parse_phase_prices_main(phase, manifest)
        rows = compute_event_rows_main(checkpoint, phase, prices)
    analysis_key = phase
    analyses = {
        analysis_key: analysis_record(
            rows,
            analysis_key,
            checkpoint,
            lock,
            replay=replay,
        )
    }
    combined_rows: list[dict[str, Any]] | None = None
    if phase == "evaluation":
        development_label = "replay" if replay else "result"
        development_path = phase_paths("development")[development_label]
        development_artifact = read_json(development_path)
        verify_bound_identity(
            development_artifact,
            checkpoint,
            seal,
            f"development_{development_label}_for_combined",
        )
        combined_rows = list(development_artifact["rows"]) + list(rows)
        if combined_rows != sorted(
            combined_rows,
            key=lambda row: row["statement_utc"],
        ):
            raise RuntimeError("COMBINED_ROWS_NOT_CHRONOLOGICAL")
        analyses["combined_consistency"] = analysis_record(
            combined_rows,
            "combined_consistency",
            checkpoint,
            lock,
            replay=replay,
        )
    all_pass = all(item["all_gates_pass"] for item in analyses.values())
    artifact = atomic_write_json(
        target,
        {
            "artifact_kind": "PHASE_OUTCOME_RESULT",
            "generated_at_utc": utc_now(),
            "phase": phase,
            "engine": engine,
            "identity": result_identity(
                phase,
                checkpoint,
                seal,
                manifest,
                preflight,
                lock,
            ),
            "rows": rows,
            "combined_rows": combined_rows,
            "analyses": analyses,
            "all_applicable_gates_pass": all_pass,
            "provisional_status": (
                "PASSES_FROZEN_ECONOMIC_GATES_PENDING_IDENTITY_QUALIFICATION"
                if all_pass
                else "FAILS_FROZEN_ECONOMIC_GATES"
            ),
            "source_bindings": source_bindings(checkpoint, seal),
        },
    )
    print(
        json.dumps(
            {
                "status": artifact["provisional_status"],
                "phase": phase,
                "engine": engine,
                "artifact_digest": artifact["canonical_digest"],
            }
        )
    )


def load_and_validate_outcome(
    phase: str,
    label: str,
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
    manifest: dict[str, Any],
    preflight: dict[str, Any],
    lock: dict[str, Any],
) -> dict[str, Any]:
    path = phase_paths(phase)[label]
    if not path.is_file():
        raise RuntimeError(f"OUTCOME_ARTIFACT_MISSING:{phase}:{label}")
    artifact = read_json(path)
    validate_result_identity(
        artifact,
        phase,
        checkpoint,
        seal,
        manifest,
        preflight,
        lock,
        f"{phase}_{label}",
    )
    expected_engine = "main" if label == "result" else "independent_replay"
    if artifact.get("engine") != expected_engine:
        raise RuntimeError(f"OUTCOME_ENGINE_MISMATCH:{phase}:{label}")
    if artifact.get("phase") != phase:
        raise RuntimeError(f"OUTCOME_PHASE_MISMATCH:{phase}:{label}")
    return artifact


def qualify_phase(phase: str) -> None:
    checkpoint, seal, manifest, preflight, lock = phase_ready_artifacts(phase)
    paths = phase_paths(phase)
    if paths["gate"].exists():
        gate = read_json(paths["gate"])
        verify_bound_identity(gate, checkpoint, seal, f"{phase}_gate")
        print(
            json.dumps(
                {
                    "status": "ALREADY_QUALIFIED",
                    "phase": phase,
                    "conclusion": gate.get("conclusion"),
                }
            )
        )
        return
    if paths["diagnostics"].exists():
        raise RuntimeError(f"GATE_MUST_PRECEDE_DIAGNOSTICS:{phase}")
    result = load_and_validate_outcome(
        phase,
        "result",
        checkpoint,
        seal,
        manifest,
        preflight,
        lock,
    )
    replay = load_and_validate_outcome(
        phase,
        "replay",
        checkpoint,
        seal,
        manifest,
        preflight,
        lock,
    )
    comparisons = {
        "identity": result["identity"] == replay["identity"],
        "rows": result["rows"] == replay["rows"],
        "combined_rows": result["combined_rows"] == replay["combined_rows"],
        "analyses": result["analyses"] == replay["analyses"],
        "all_applicable_gates_pass": (
            result["all_applicable_gates_pass"]
            == replay["all_applicable_gates_pass"]
        ),
        "provisional_status": (
            result["provisional_status"] == replay["provisional_status"]
        ),
    }
    identity_closed = all(comparisons.values())
    economic_pass = (
        identity_closed
        and result["all_applicable_gates_pass"] is True
        and replay["all_applicable_gates_pass"] is True
    )
    if not identity_closed:
        conclusion = "CANNOT_DETERMINE"
    elif not economic_pass:
        conclusion = "DOES_NOT_SUPPORT"
    elif phase == "development":
        conclusion = "DEVELOPMENT_AUTHORIZES_EVALUATION"
    else:
        conclusion = "SUPPORTS_WITHIN_SCOPE"
    gate = atomic_write_json(
        paths["gate"],
        {
            "artifact_kind": "PHASE_GATE_DECISION",
            "generated_at_utc": utc_now(),
            "phase": phase,
            "result_canonical_digest": result["canonical_digest"],
            "result_sha256": sha256_path(paths["result"]),
            "replay_canonical_digest": replay["canonical_digest"],
            "replay_sha256": sha256_path(paths["replay"]),
            "exact_comparisons": comparisons,
            "identity_closed": identity_closed,
            "economic_gates_pass": economic_pass,
            "applicable_analyses": list(result["analyses"]),
            "conclusion": conclusion,
            "evaluation_authorized": (
                phase == "development"
                and conclusion == "DEVELOPMENT_AUTHORIZES_EVALUATION"
            ),
            "scope_boundary": (
                "No product, Demo, real-account, capital or order action is "
                "authorized. SUPPORTS_WITHIN_SCOPE only permits a separately "
                "authorized paper/Demo forward-validation proposal."
            ),
            "source_bindings": source_bindings(checkpoint, seal),
        },
    )
    print(
        json.dumps(
            {
                "status": "QUALIFIED",
                "phase": phase,
                "conclusion": conclusion,
                "gate_digest": gate["canonical_digest"],
            }
        )
    )


def validate_gate_decision(
    phase: str,
    checkpoint: dict[str, Any],
    seal: dict[str, Any],
) -> dict[str, Any]:
    paths = phase_paths(phase)
    if not paths["gate"].is_file():
        raise RuntimeError(f"GATE_DECISION_MISSING:{phase}")
    gate = read_json(paths["gate"])
    verify_bound_identity(gate, checkpoint, seal, f"{phase}_gate")
    if gate.get("phase") != phase:
        raise RuntimeError(f"GATE_PHASE_MISMATCH:{phase}")
    for label in ("result", "replay"):
        artifact = read_json(paths[label])
        verify_bound_identity(artifact, checkpoint, seal, f"{phase}_{label}")
        if gate.get(f"{label}_canonical_digest") != artifact["canonical_digest"]:
            raise RuntimeError(f"GATE_{label.upper()}_DIGEST_MISMATCH:{phase}")
        if gate.get(f"{label}_sha256") != sha256_path(paths[label]):
            raise RuntimeError(f"GATE_{label.upper()}_SHA256_MISMATCH:{phase}")
    return gate


def compute_diagnostics_rows(
    checkpoint: dict[str, Any],
    phase: str,
    prices: dict[int, Decimal],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    stress_cost = Decimal(checkpoint["costs_round_trip_all_in"]["stress"])
    diagnostic_cost = Decimal("0.0020")
    rows: list[dict[str, Any]] = []
    diagnostic_equity = Decimal(1)
    period_positive: dict[str, dict[str, Decimal | int]] = {}
    for event in phase_events(checkpoint, phase):
        event_window = require_window_prices(
            prices,
            parse_utc(event["statement_utc"]),
            f"diagnostic:{event['event_id']}:event",
        )
        event_gross = event_window[-1] / event_window[0] - Decimal(1)
        controls: list[Decimal] = []
        for control in event["controls"]:
            control_window = require_window_prices(
                prices,
                parse_utc(control["utc"]),
                f"diagnostic:{event['event_id']}:{control['kind']}",
            )
            controls.append(
                control_window[-1] / control_window[0] - Decimal(1)
            )
        diagnostic_net = event_gross - diagnostic_cost
        stress_net = event_gross - stress_cost
        diagnostic_equity *= Decimal(1) + diagnostic_net
        contribution = stress_net if stress_net > 0 else Decimal(0)
        period = event["period_label"]
        if period not in period_positive:
            period_positive[period] = {
                "positive_count": 0,
                "positive_sum": Decimal(0),
                "positive_max": Decimal(0),
            }
        if contribution > 0:
            period_positive[period]["positive_count"] = (
                int(period_positive[period]["positive_count"]) + 1
            )
            period_positive[period]["positive_sum"] = (
                Decimal(period_positive[period]["positive_sum"]) + contribution
            )
            period_positive[period]["positive_max"] = max(
                Decimal(period_positive[period]["positive_max"]),
                contribution,
            )
        rows.append(
            {
                "event_id": event["event_id"],
                "period_label": period,
                "statement_utc": event["statement_utc"],
                "event_gross": decimal_string(event_gross),
                "minus_7_local_control_gross": decimal_string(controls[0]),
                "plus_7_local_control_gross": decimal_string(controls[1]),
                "event_net_at_20bp_all_in": decimal_string(diagnostic_net),
                "positive_stress_contribution": decimal_string(contribution),
            }
        )
    period_detail = {
        label: {
            "positive_count": int(values["positive_count"]),
            "positive_sum": decimal_string(Decimal(values["positive_sum"])),
            "positive_max": decimal_string(Decimal(values["positive_max"])),
        }
        for label, values in period_positive.items()
    }
    sensitivity = {
        "cost_round_trip_all_in": "0.002",
        "compounded_return": decimal_string(diagnostic_equity - Decimal(1)),
        "positive_event_count": sum(
            Decimal(row["event_net_at_20bp_all_in"]) > 0 for row in rows
        ),
        "event_count": len(rows),
    }
    return rows, {
        "twenty_bp_sensitivity": sensitivity,
        "declared_period_positive_contributions": period_detail,
    }


def diagnostics_phase(phase: str) -> None:
    if phase == "evaluation":
        verify_development_authorization()
    elif phase_paths("evaluation")["root"].exists():
        development_gate = read_json(phase_paths("development")["gate"])
        if development_gate.get("conclusion") != "DEVELOPMENT_AUTHORIZES_EVALUATION":
            raise RuntimeError("DEVELOPMENT_DIAGNOSTICS_REJECT_PREMATURE_EVALUATION")
    checkpoint, seal = verify_seal()
    paths = phase_paths(phase)
    if paths["diagnostics"].exists():
        diagnostics = read_json(paths["diagnostics"])
        verify_bound_identity(diagnostics, checkpoint, seal, f"{phase}_diagnostics")
        print(json.dumps({"status": "ALREADY_DIAGNOSED", "phase": phase}))
        return
    gate = validate_gate_decision(phase, checkpoint, seal)
    if gate.get("conclusion") == "CANNOT_DETERMINE":
        raise RuntimeError(f"DIAGNOSTICS_FORBIDDEN_WITH_UNCLOSED_IDENTITY:{phase}")
    manifest = validate_manifest(phase, checkpoint, seal)
    prices = parse_phase_prices_main(phase, manifest)
    rows, summaries = compute_diagnostics_rows(checkpoint, phase, prices)
    artifact = atomic_write_json(
        paths["diagnostics"],
        {
            "artifact_kind": "POST_GATE_FIXED_DIAGNOSTICS",
            "generated_at_utc": utc_now(),
            "phase": phase,
            "gate_decision_canonical_digest": gate["canonical_digest"],
            "gate_decision_sha256": sha256_path(paths["gate"]),
            "gate_conclusion_unchanged": gate["conclusion"],
            "allowed_diagnostics_only": [
                "20bp all-in event-cost sensitivity",
                "event gross return and the two matched control gross returns",
                "event and declared-period positive contribution detail",
            ],
            "rows": rows,
            **summaries,
            "cannot_change_candidate_or_gate": True,
            "source_bindings": source_bindings(checkpoint, seal),
        },
    )
    print(
        json.dumps(
            {
                "status": "POST_GATE_DIAGNOSTICS_WRITTEN",
                "phase": phase,
                "diagnostics_digest": artifact["canonical_digest"],
            }
        )
    )


def self_check(_args: argparse.Namespace) -> None:
    if timestamp_to_milliseconds("1609459200000") != 1_609_459_200_000:
        raise RuntimeError("SELF_CHECK_MILLISECOND_TIMESTAMP_FAILED")
    if timestamp_to_milliseconds("1609459200000000") != 1_609_459_200_000:
        raise RuntimeError("SELF_CHECK_MICROSECOND_TIMESTAMP_FAILED")
    try:
        timestamp_to_milliseconds("1609459200001")
    except RuntimeError:
        pass
    else:
        raise RuntimeError("SELF_CHECK_NON_HOUR_TIMESTAMP_ACCEPTED")

    values = [Decimal("0.01"), Decimal("-0.02"), Decimal("0.03")]
    identity_only = randomization_stream(
        vector_length=3,
        draws=257,
        seed=20260723,
    )
    evaluated = randomization_stream(
        vector_length=3,
        draws=257,
        seed=20260723,
        values=values,
    )
    if identity_only["sign_bit_stream_sha256"] != evaluated[
        "sign_bit_stream_sha256"
    ]:
        raise RuntimeError("SELF_CHECK_SIGN_STREAM_IDENTITY_FAILED")
    if evaluated["p_denominator"] != 258:
        raise RuntimeError("SELF_CHECK_ADD_ONE_P_VALUE_FAILED")

    synthetic_event_checkpoint = {
        "costs_round_trip_all_in": {
            "base": "0.0030",
            "stress": "0.0050",
        },
        "events": [
            {
                "event_id": "SYNTHETIC_FOMC",
                "phase": "development",
                "period_label": "SYNTHETIC",
                "statement_utc": "2026-01-15T19:00:00Z",
                "controls": [
                    {
                        "kind": "minus_7_local_calendar_days",
                        "utc": "2026-01-08T19:00:00Z",
                    },
                    {
                        "kind": "plus_7_local_calendar_days",
                        "utc": "2026-01-22T19:00:00Z",
                    },
                ],
            }
        ],
    }
    synthetic_prices: dict[int, Decimal] = {}
    synthetic_anchors_and_exits = (
        ("2026-01-15T19:00:00Z", Decimal("100"), Decimal("110")),
        ("2026-01-08T19:00:00Z", Decimal("100"), Decimal("102")),
        ("2026-01-22T19:00:00Z", Decimal("100"), Decimal("98")),
    )
    for anchor_text, entry, exit_value in synthetic_anchors_and_exits:
        timestamps = window_timestamps(parse_utc(anchor_text))
        for index, stamp in enumerate(timestamps):
            synthetic_prices[int(stamp.timestamp()) * 1000] = (
                entry if index < 24 else exit_value
            )
    main_event_rows = compute_event_rows_main(
        synthetic_event_checkpoint,
        "development",
        synthetic_prices,
    )
    replay_event_rows = compute_event_rows_replay(
        synthetic_event_checkpoint,
        "development",
        synthetic_prices,
    )
    if main_event_rows != replay_event_rows:
        raise RuntimeError("SELF_CHECK_EVENT_MAIN_REPLAY_DIVERGENCE")
    expected_event_values = {
        "event_gross": "0.1",
        "base_event_net": "0.097",
        "stress_event_net": "0.095",
        "matched_control_gross": "0",
        "d_i": "0.097",
    }
    if {
        key: main_event_rows[0][key] for key in expected_event_values
    } != expected_event_values:
        raise RuntimeError("SELF_CHECK_EVENT_FORMULA_OR_TIMING_FAILED")
    nonterminating_prices = dict(synthetic_prices)
    nonterminating_endpoints = (
        ("2026-01-15T19:00:00Z", Decimal("30000.12"), Decimal("30123.45")),
        ("2026-01-08T19:00:00Z", Decimal("29777.31"), Decimal("29888.76")),
        ("2026-01-22T19:00:00Z", Decimal("30444.19"), Decimal("30333.28")),
    )
    for anchor_text, entry, exit_value in nonterminating_endpoints:
        timestamps = window_timestamps(parse_utc(anchor_text))
        nonterminating_prices[int(timestamps[0].timestamp()) * 1000] = entry
        nonterminating_prices[int(timestamps[-1].timestamp()) * 1000] = exit_value
    nonterminating_main = compute_event_rows_main(
        synthetic_event_checkpoint,
        "development",
        nonterminating_prices,
    )
    nonterminating_replay = compute_event_rows_replay(
        synthetic_event_checkpoint,
        "development",
        nonterminating_prices,
    )
    if nonterminating_main != nonterminating_replay:
        raise RuntimeError("SELF_CHECK_NONTERMINATING_DECIMAL_REPLAY_DIVERGENCE")
    expected_nonterminating_gross = decimal_string(
        Decimal("30123.45") / Decimal("30000.12") - Decimal("1")
    )
    if nonterminating_main[0]["event_gross"] != expected_nonterminating_gross:
        raise RuntimeError("SELF_CHECK_FROZEN_RETURN_OPERATION_ORDER_FAILED")

    synthetic_checkpoint = {
        "randomization": {"draws": 257, "seed": 20260723},
        "gates": {
            "development": {
                "required_events": 3,
                "required_windows": 9,
                "mean_base_matched_excess_min_inclusive": "-1",
                "sign_flip_p_max_inclusive": "1",
                "base_positive_event_fraction_min_inclusive": "0",
                "stress_compounded_return_min_exclusive": "-1",
                "stress_exit_equity_mdd_min_inclusive": "-1",
                "period_labels": ["A", "B"],
                "nonnegative_periods_min": 0,
                "positive_stress_contribution_max_inclusive": "1",
                "positive_set_must_be_nonempty": True,
            }
        },
    }
    rows = [
        {
            "event_id": "S1",
            "phase": "development",
            "period_label": "A",
            "statement_utc": "2026-01-01T00:00:00Z",
            "event_gross": "0.02",
            "base_event_net": "0.01",
            "stress_event_net": "0.01",
            "matched_control_gross": "0",
            "d_i": "0.01",
        },
        {
            "event_id": "S2",
            "phase": "development",
            "period_label": "A",
            "statement_utc": "2026-02-01T00:00:00Z",
            "event_gross": "-0.01",
            "base_event_net": "-0.02",
            "stress_event_net": "-0.02",
            "matched_control_gross": "0",
            "d_i": "-0.02",
        },
        {
            "event_id": "S3",
            "phase": "development",
            "period_label": "B",
            "statement_utc": "2026-03-01T00:00:00Z",
            "event_gross": "0.04",
            "base_event_net": "0.03",
            "stress_event_net": "0.03",
            "matched_control_gross": "0",
            "d_i": "0.03",
        },
    ]
    stream = randomization_stream(vector_length=3, draws=257, seed=20260723)
    main_metrics, main_gates = main_metric_summary(
        rows,
        "development",
        synthetic_checkpoint,
        stream,
    )
    replay_metrics, replay_gates = replay_metric_summary(
        rows,
        "development",
        synthetic_checkpoint,
        stream,
    )
    if main_metrics != replay_metrics or main_gates != replay_gates:
        raise RuntimeError("SELF_CHECK_MAIN_REPLAY_DIVERGENCE")

    empty_rows = [
        {**row, "stress_event_net": "-0.01"} for row in rows
    ]
    _, empty_gates = main_metric_summary(
        empty_rows,
        "development",
        synthetic_checkpoint,
        stream,
    )
    if empty_gates["positive_stress_concentration"]:
        raise RuntimeError("SELF_CHECK_EMPTY_POSITIVE_SET_VACUOUS_PASS")
    if Decimal(main_metrics["stress_exit_equity_mdd"]) > 0:
        raise RuntimeError("SELF_CHECK_MDD_INITIAL_HIGH_WATER_FAILED")
    print(
        json.dumps(
            {
                "status": "SELF_CHECK_PASS",
                "files_written": 0,
                "network_requests": 0,
                "synthetic_only": True,
            }
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Sequential, sealed BTCUSDT pre-FOMC event-window research. "
            "No command performs Demo or real-account actions."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("self-check").set_defaults(handler=self_check)
    subparsers.add_parser("seal").set_defaults(handler=command_seal)
    for phase in PHASES:
        subparsers.add_parser(f"fetch-{phase}").set_defaults(
            handler=lambda _args, selected=phase: fetch_phase(selected)
        )
        subparsers.add_parser(f"preflight-{phase}").set_defaults(
            handler=lambda _args, selected=phase: preflight_phase(selected)
        )
        subparsers.add_parser(f"lock-{phase}").set_defaults(
            handler=lambda _args, selected=phase: lock_phase(selected)
        )
        subparsers.add_parser(f"analyze-{phase}").set_defaults(
            handler=lambda _args, selected=phase: analyze_phase(
                selected,
                replay=False,
            )
        )
        subparsers.add_parser(f"replay-{phase}").set_defaults(
            handler=lambda _args, selected=phase: analyze_phase(
                selected,
                replay=True,
            )
        )
        subparsers.add_parser(f"qualify-{phase}").set_defaults(
            handler=lambda _args, selected=phase: qualify_phase(selected)
        )
        subparsers.add_parser(f"diagnostics-{phase}").set_defaults(
            handler=lambda _args, selected=phase: diagnostics_phase(selected)
        )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
