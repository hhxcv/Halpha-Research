from __future__ import annotations

import argparse
import ast
import calendar
import csv
import hashlib
import http.client
import io
import inspect
import json
import os
import re
import shutil
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN, localcontext
from pathlib import Path, PurePosixPath
from typing import Any, Sequence


STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[3]
CHECKPOINT_PATH = STUDY_DIR / "checkpoint.json"
SEAL_PATH = STUDY_DIR / "seal.json"
PRE_RESULT_REVIEW_PATH = STUDY_DIR / "pre_result_review.json"
EVIDENCE_DIR = STUDY_DIR / "evidence"
SEMANTIC_FILES = (
    "README.md",
    "sources.md",
    "preregistration.md",
    "checkpoint.json",
    "study.py",
)
EXPECTED_CHECKPOINT_CANONICAL_DIGEST = (
    "8c6fe0c5956909dbecc6251437cd4b3f60e1fcd1f77cd2183b0e696053a64fe6"
)
BASE_URL = "https://data.binance.vision/data"
USER_AGENT = "HalphaResearch/1.0 source-audit"
GET_ATTEMPTS = 5
GET_THROTTLE_SECONDS = 0.5
MAX_HTTP_BODY_BYTES = 64 * 1024 * 1024
MAX_CSV_MEMBER_BYTES = 48 * 1024 * 1024
HEX64 = re.compile(r"[0-9a-f]{64}")
MILLISECOND_TEXT = re.compile(r"[0-9]{13}")
MICROSECOND_TEXT = re.compile(r"[0-9]{16}")
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
REPORTING_QUANTUM = Decimal("0.000000000000000001")
ONE = Decimal("1")
ZERO = Decimal("0")
TEN = Decimal("10")
COSTS = {
    "base": Decimal("0.0015"),
    "stress": Decimal("0.0030"),
}
PERIODS = {
    "full": (
        datetime(2018, 7, 1, 0, 1, tzinfo=UTC),
        datetime(2026, 7, 1, 0, 1, tzinfo=UTC),
    ),
    "context_1": (
        datetime(2018, 7, 1, 0, 1, tzinfo=UTC),
        datetime(2021, 7, 1, 0, 1, tzinfo=UTC),
    ),
    "context_2": (
        datetime(2021, 7, 1, 0, 1, tzinfo=UTC),
        datetime(2024, 7, 1, 0, 1, tzinfo=UTC),
    ),
    "context_3": (
        datetime(2024, 7, 1, 0, 1, tzinfo=UTC),
        datetime(2026, 7, 1, 0, 1, tzinfo=UTC),
    ),
}
RETRYABLE_TRANSPORT_ERRORS = (
    urllib.error.URLError,
    TimeoutError,
    http.client.IncompleteRead,
    http.client.RemoteDisconnected,
    ConnectionError,
    ConnectionResetError,
)


class StudyError(RuntimeError):
    pass


class SourceContractError(StudyError):
    pass


class SequenceError(StudyError):
    pass


def utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    value: dict[str, Any] = {}
    for key, item in pairs:
        if key in value:
            raise StudyError(f"DUPLICATE_JSON_KEY:{key}")
        value[key] = item
    return value


def canonical_bytes(value: object) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        + b"\n"
    )


def digest_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def digest_object(value: object) -> str:
    return digest_bytes(canonical_bytes(value))


def digest_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def without_digest(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if key != "canonical_digest"}


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(
            path.read_text(encoding="utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=lambda item: (_ for _ in ()).throw(
                StudyError(f"NONFINITE_JSON_CONSTANT:{item}")
            ),
        )
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise StudyError(f"JSON_READ_FAILED:{path}") from error
    if not isinstance(value, dict):
        raise StudyError(f"JSON_ROOT_NOT_OBJECT:{path}")
    return value


def atomic_write_bytes(path: Path, raw: bytes, *, replace: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not replace:
        raise SequenceError(f"REFUSE_OVERWRITE:{path}")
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
            raise SequenceError(f"REFUSE_OVERWRITE:{path}")
        os.replace(temporary, path)
    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise


def atomic_write_json(
    path: Path,
    value: dict[str, Any],
    *,
    replace: bool = False,
) -> dict[str, Any]:
    payload = dict(value)
    payload["canonical_digest"] = digest_object(without_digest(payload))
    raw = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
        allow_nan=False,
    ).encode("utf-8") + b"\n"
    atomic_write_bytes(path, raw, replace=replace)
    return payload


def verify_artifact(value: dict[str, Any], label: str) -> None:
    if value.get("canonical_digest") != digest_object(without_digest(value)):
        raise StudyError(f"ARTIFACT_DIGEST_MISMATCH:{label}")


def add_months(month: str, offset: int) -> str:
    year, number = (int(part) for part in month.split("-"))
    absolute = year * 12 + number - 1 + offset
    return f"{absolute // 12:04d}-{absolute % 12 + 1:02d}"


def month_range(first: str, last: str) -> tuple[str, ...]:
    if first > last:
        raise StudyError("MONTH_RANGE_REVERSED")
    rows: list[str] = []
    current = first
    while True:
        rows.append(current)
        if current == last:
            break
        current = add_months(current, 1)
    return tuple(rows)


def expected_source_objects() -> tuple[dict[str, str], ...]:
    objects: list[dict[str, str]] = []
    for month in month_range("2017-09", "2026-06"):
        archive_name = f"BTCUSDT-1d-{month}.zip"
        remote = f"spot/monthly/klines/BTCUSDT/1d/{archive_name}"
        objects.append(
            {
                "kind": "monthly_1d",
                "key": month,
                "archive_name": archive_name,
                "csv_member": archive_name.removesuffix(".zip") + ".csv",
                "relative_path": remote,
                "checksum_relative_path": remote + ".CHECKSUM",
                "archive_url": f"{BASE_URL}/{remote}",
                "checksum_url": f"{BASE_URL}/{remote}.CHECKSUM",
            }
        )
    for month in month_range("2018-07", "2026-07"):
        day_key = f"{month}-01"
        archive_name = f"BTCUSDT-1m-{day_key}.zip"
        remote = f"spot/daily/klines/BTCUSDT/1m/{archive_name}"
        objects.append(
            {
                "kind": "first_day_1m",
                "key": day_key,
                "archive_name": archive_name,
                "csv_member": archive_name.removesuffix(".zip") + ".csv",
                "relative_path": remote,
                "checksum_relative_path": remote + ".CHECKSUM",
                "archive_url": f"{BASE_URL}/{remote}",
                "checksum_url": f"{BASE_URL}/{remote}.CHECKSUM",
            }
        )
    objects.sort(key=lambda item: (item["kind"], item["key"]))
    if len(objects) != 203:
        raise StudyError("EXPECTED_SOURCE_ARCHIVE_COUNT_CHANGED")
    paths = [
        path
        for item in objects
        for path in (item["relative_path"], item["checksum_relative_path"])
    ]
    if len(paths) != 406 or len(set(paths)) != 406:
        raise StudyError("EXPECTED_SOURCE_OBJECT_SET_NOT_UNIQUE")
    return tuple(objects)


EXPECTED_SOURCE_OBJECTS = expected_source_objects()
EXPECTED_SOURCE_CONTRACT_DIGEST = digest_object(EXPECTED_SOURCE_OBJECTS)


def validate_checkpoint() -> dict[str, Any]:
    checkpoint = read_json(CHECKPOINT_PATH)
    actual = digest_object(checkpoint)
    if actual != EXPECTED_CHECKPOINT_CANONICAL_DIGEST:
        raise StudyError(
            "CHECKPOINT_CANONICAL_DIGEST_MISMATCH:"
            f"{actual}:{EXPECTED_CHECKPOINT_CANONICAL_DIGEST}"
        )
    if checkpoint.get("status") != (
        "DRAFT_AWAITING_ROOT_INDEPENDENT_REVIEW_BEFORE_SEAL"
    ):
        raise StudyError("CHECKPOINT_STATUS_CHANGED")
    if checkpoint.get("market_data_used") is not False:
        raise StudyError("CHECKPOINT_MARKET_DATA_BOUNDARY_CHANGED")
    if checkpoint.get("outcomes_computed") is not False:
        raise StudyError("CHECKPOINT_OUTCOME_BOUNDARY_CHANGED")
    data_contract = checkpoint.get("data_contract")
    if not isinstance(data_contract, dict):
        raise StudyError("CHECKPOINT_DATA_CONTRACT_MISSING")
    if data_contract.get("zip_count") != 203:
        raise StudyError("CHECKPOINT_ZIP_COUNT_CHANGED")
    if data_contract.get("checksum_count") != 203:
        raise StudyError("CHECKPOINT_CHECKSUM_COUNT_CHANGED")
    if checkpoint.get("costs_one_way") != {
        "base": "0.0015",
        "stress": "0.0030",
    }:
        raise StudyError("CHECKPOINT_COSTS_CHANGED")
    if checkpoint.get("trial_count") != 1:
        raise StudyError("CHECKPOINT_TRIAL_COUNT_CHANGED")
    return checkpoint


def validate_semantic_files() -> None:
    for name in SEMANTIC_FILES:
        path = STUDY_DIR / name
        if not path.is_file() or path.is_symlink():
            raise StudyError(f"SEMANTIC_FILE_INVALID:{name}")


def study_top_level_entries() -> set[str]:
    entries: set[str] = set()
    for path in STUDY_DIR.iterdir():
        if path.is_symlink():
            raise StudyError(f"STUDY_SYMLINK_FORBIDDEN:{path.name}")
        entries.add(path.name)
    return entries


def validate_known_study_layout() -> None:
    validate_semantic_files()
    allowed = set(SEMANTIC_FILES) | {
        "seal.json",
        "pre_result_review.json",
        "evidence",
    }
    actual = study_top_level_entries()
    extra = actual - allowed
    if extra:
        raise StudyError(f"UNKNOWN_STUDY_ARTIFACTS:{sorted(extra)}")
    for path in (SEAL_PATH, PRE_RESULT_REVIEW_PATH):
        if path.exists() and (not path.is_file() or path.is_symlink()):
            raise StudyError(f"POST_DRAFT_FILE_INVALID:{path.name}")
    if EVIDENCE_DIR.exists() and (
        not EVIDENCE_DIR.is_dir() or EVIDENCE_DIR.is_symlink()
    ):
        raise StudyError("EVIDENCE_DIRECTORY_INVALID")


def reject_preseal_pollution() -> None:
    validate_semantic_files()
    actual = study_top_level_entries()
    expected = set(SEMANTIC_FILES)
    if actual != expected:
        raise StudyError(
            "PRESEAL_STUDY_FILE_SET_CHANGED:"
            f"missing={sorted(expected - actual)}:"
            f"extra={sorted(actual - expected)}"
        )


def semantic_identity() -> dict[str, Any]:
    checkpoint = validate_checkpoint()
    validate_known_study_layout()
    hashes = {
        name: digest_path(STUDY_DIR / name)
        for name in sorted(SEMANTIC_FILES)
    }
    payload = {
        "checkpoint_canonical_digest": digest_object(checkpoint),
        "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
        "semantic_file_sha256": hashes,
    }
    return {
        **payload,
        "semantic_digest": digest_object(payload),
    }


def external_data_root(raw: str, *, must_exist: bool) -> Path:
    path = Path(raw).expanduser().resolve()
    if path == REPO_ROOT or REPO_ROOT in path.parents:
        raise StudyError(f"DATA_ROOT_MUST_BE_OUTSIDE_GIT_REPOSITORY:{path}")
    if must_exist:
        if not path.is_dir() or path.is_symlink():
            raise StudyError(f"DATA_ROOT_NOT_A_REGULAR_DIRECTORY:{path}")
    elif path.exists():
        raise StudyError(f"DATA_ROOT_ALREADY_EXISTS:{path}")
    return path


def safe_remove_temporary_tree(path: Path, parent: Path, prefix: str) -> None:
    resolved = path.resolve()
    if parent.resolve() not in resolved.parents or not path.name.startswith(prefix):
        raise StudyError(f"REFUSE_TEMPORARY_CLEANUP:{path}")
    shutil.rmtree(path)


def command_identity(_: argparse.Namespace) -> None:
    payload = {
        **semantic_identity(),
        "archive_count": len(EXPECTED_SOURCE_OBJECTS),
        "retained_object_count": len(EXPECTED_SOURCE_OBJECTS) * 2,
        "market_data_used": False,
        "outcomes_computed": False,
    }
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))


def command_seal(args: argparse.Namespace) -> None:
    sealed_by = args.sealed_by.strip()
    if not sealed_by:
        raise StudyError("SEALED_BY_REQUIRED")
    reject_preseal_pollution()
    identity = semantic_identity()
    seal = atomic_write_json(
        SEAL_PATH,
        {
            "artifact": "semantic_seal",
            "created_at_utc": utc_now(),
            "sealed_by": sealed_by,
            **identity,
            "archive_count": len(EXPECTED_SOURCE_OBJECTS),
            "retained_object_count": len(EXPECTED_SOURCE_OBJECTS) * 2,
            "market_data_used": False,
            "outcomes_computed": False,
        },
    )
    print(
        json.dumps(
            {
                "status": "SEALED",
                "semantic_digest": identity["semantic_digest"],
                "seal_canonical_digest": seal["canonical_digest"],
                "seal_path": str(SEAL_PATH),
            },
            sort_keys=True,
        )
    )


def verify_seal() -> dict[str, Any]:
    seal = read_json(SEAL_PATH)
    verify_artifact(seal, "semantic_seal")
    if seal.get("artifact") != "semantic_seal":
        raise StudyError("SEMANTIC_SEAL_ARTIFACT_CHANGED")
    identity = semantic_identity()
    for key, value in identity.items():
        if seal.get(key) != value:
            raise StudyError(f"SEMANTIC_SEAL_CHANGED:{key}")
    if seal.get("archive_count") != len(EXPECTED_SOURCE_OBJECTS):
        raise StudyError("SEMANTIC_SEAL_ARCHIVE_COUNT_CHANGED")
    if seal.get("retained_object_count") != len(EXPECTED_SOURCE_OBJECTS) * 2:
        raise StudyError("SEMANTIC_SEAL_OBJECT_COUNT_CHANGED")
    return seal


def command_record_review(args: argparse.Namespace) -> None:
    reviewed_by = args.reviewed_by.strip()
    if not reviewed_by:
        raise StudyError("REVIEWED_BY_REQUIRED")
    if PRE_RESULT_REVIEW_PATH.exists():
        raise SequenceError("PRE_RESULT_REVIEW_ALREADY_EXISTS")
    if EVIDENCE_DIR.exists():
        raise SequenceError("EVIDENCE_EXISTS_BEFORE_PRE_RESULT_REVIEW")
    expected_entries = set(SEMANTIC_FILES) | {"seal.json"}
    actual_entries = study_top_level_entries()
    if actual_entries != expected_entries:
        raise SequenceError(
            "PRE_RESULT_REVIEW_LAYOUT_CHANGED:"
            f"missing={sorted(expected_entries - actual_entries)}:"
            f"extra={sorted(actual_entries - expected_entries)}"
        )
    seal = verify_seal()
    review = atomic_write_json(
        PRE_RESULT_REVIEW_PATH,
        {
            "artifact": "pre_result_review",
            "created_at_utc": utc_now(),
            "reviewed_by": reviewed_by,
            "decision": "APPROVE_FETCH_AFTER_SEAL_VERIFICATION",
            "candidate_id": (
                "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1"
            ),
            "seal_sha256": digest_path(SEAL_PATH),
            "seal_canonical_digest": seal["canonical_digest"],
            "semantic_digest": seal["semantic_digest"],
            "checkpoint_canonical_digest": (
                seal["checkpoint_canonical_digest"]
            ),
            "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
            "market_data_used": False,
            "outcomes_computed": False,
        },
    )
    print(
        json.dumps(
            {
                "status": "PRE_RESULT_REVIEW_RECORDED",
                "review_canonical_digest": review["canonical_digest"],
                "review_path": str(PRE_RESULT_REVIEW_PATH),
            },
            sort_keys=True,
        )
    )


def verify_pre_result_review() -> tuple[dict[str, Any], dict[str, Any]]:
    seal = verify_seal()
    if (
        not PRE_RESULT_REVIEW_PATH.is_file()
        or PRE_RESULT_REVIEW_PATH.is_symlink()
    ):
        raise StudyError("PRE_RESULT_REVIEW_FILE_INVALID")
    review = read_json(PRE_RESULT_REVIEW_PATH)
    verify_artifact(review, "pre_result_review")
    expected = {
        "artifact": "pre_result_review",
        "decision": "APPROVE_FETCH_AFTER_SEAL_VERIFICATION",
        "candidate_id": "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1",
        "seal_sha256": digest_path(SEAL_PATH),
        "seal_canonical_digest": seal["canonical_digest"],
        "semantic_digest": seal["semantic_digest"],
        "checkpoint_canonical_digest": seal["checkpoint_canonical_digest"],
        "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
        "market_data_used": False,
        "outcomes_computed": False,
    }
    for key, value in expected.items():
        if review.get(key) != value:
            raise StudyError(f"PRE_RESULT_REVIEW_BINDING_CHANGED:{key}")
    if not isinstance(review.get("reviewed_by"), str) or not review[
        "reviewed_by"
    ].strip():
        raise StudyError("PRE_RESULT_REVIEW_REVIEWER_MISSING")
    return seal, review


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


def request_bytes(url: str) -> tuple[bytes, dict[str, Any]]:
    if not url.startswith(f"{BASE_URL}/") or not url.startswith("https://"):
        raise StudyError(f"URL_OUTSIDE_FROZEN_SOURCE:{url}")
    opener = urllib.request.build_opener(NoRedirect())
    last_error: Exception | None = None
    for attempt in range(GET_ATTEMPTS):
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/octet-stream",
                "User-Agent": USER_AGENT,
            },
            method="GET",
        )
        try:
            time.sleep(GET_THROTTLE_SECONDS)
            with opener.open(request, timeout=90) as response:
                status = int(response.status)
                final_url = response.geturl()
                if not 200 <= status < 300:
                    raise SourceContractError(f"HTTP_STATUS_NOT_SUCCESS:{status}")
                if final_url != url:
                    raise SourceContractError(
                        f"HTTP_REDIRECT_NOT_ALLOWED:{url}:{final_url}"
                    )
                raw = response.read(MAX_HTTP_BODY_BYTES + 1)
                if not raw:
                    raise SourceContractError(f"EMPTY_HTTP_BODY:{url}")
                if len(raw) > MAX_HTTP_BODY_BYTES:
                    raise SourceContractError(f"HTTP_BODY_TOO_LARGE:{url}")
                return raw, {
                    "attempt": attempt + 1,
                    "http_status": status,
                    "final_url": final_url,
                    "acquired_at_utc": utc_now(),
                    "size": len(raw),
                    "sha256": digest_bytes(raw),
                    "response_headers": sorted(
                        [
                            [key.lower(), value]
                            for key, value in response.headers.items()
                        ]
                    ),
                }
        except urllib.error.HTTPError as error:
            code = int(error.code)
            if 300 <= code < 500 and code != 429:
                raise SourceContractError(
                    f"NONRETRYABLE_HTTP_STATUS:{code}:{url}"
                ) from error
            last_error = error
        except RETRYABLE_TRANSPORT_ERRORS as error:
            last_error = error
        except http.client.HTTPException as error:
            last_error = error
        if attempt + 1 < GET_ATTEMPTS:
            time.sleep(min(2**attempt, 8))
    raise StudyError(f"DOWNLOAD_FAILED_AFTER_RETRIES:{url}") from last_error


def checksum_value(raw: bytes, archive_name: str) -> str:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise SourceContractError("CHECKSUM_NOT_UTF8") from error
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) != 1:
        raise SourceContractError("CHECKSUM_SINGLE_LINE_REQUIRED")
    parts = lines[0].split()
    if len(parts) != 2:
        raise SourceContractError("CHECKSUM_TWO_FIELDS_REQUIRED")
    official = parts[0].lower()
    filename = parts[1].lstrip("*")
    if HEX64.fullmatch(official) is None:
        raise SourceContractError("CHECKSUM_SHA256_REQUIRED")
    if filename != archive_name:
        raise SourceContractError(
            f"CHECKSUM_FILENAME_MISMATCH:{filename}:{archive_name}"
        )
    return official


def validate_zip_bytes(raw: bytes, expected_member: str) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
            if bundle.namelist() != [expected_member]:
                raise SourceContractError(
                    f"ZIP_MEMBER_SET_INVALID:{bundle.namelist()}:{expected_member}"
                )
            info = bundle.getinfo(expected_member)
            if info.is_dir() or not 0 < info.file_size <= MAX_CSV_MEMBER_BYTES:
                raise SourceContractError(
                    f"ZIP_MEMBER_SIZE_INVALID:{expected_member}:{info.file_size}"
                )
            failed_member = bundle.testzip()
            if failed_member is not None:
                raise SourceContractError(f"ZIP_CRC_FAILURE:{failed_member}")
    except zipfile.BadZipFile as error:
        raise SourceContractError(f"BAD_ZIP:{expected_member}") from error


def safe_destination(root: Path, relative: str) -> Path:
    pure = PurePosixPath(relative)
    if pure.is_absolute() or ".." in pure.parts:
        raise StudyError(f"UNSAFE_RELATIVE_PATH:{relative}")
    destination = root.joinpath(*pure.parts)
    if root.resolve() not in destination.resolve().parents:
        raise StudyError(f"DESTINATION_ESCAPES_ROOT:{relative}")
    return destination


def expected_retained_paths() -> set[str]:
    return {
        path
        for item in EXPECTED_SOURCE_OBJECTS
        for path in (item["relative_path"], item["checksum_relative_path"])
    }


def validate_source_file_set(root: Path, *, manifest_expected: bool) -> None:
    if not root.is_dir() or root.is_symlink():
        raise SourceContractError(f"SOURCE_ROOT_INVALID:{root}")
    actual: set[str] = set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise SourceContractError(f"SOURCE_SYMLINK_FORBIDDEN:{path}")
        if path.is_file():
            actual.add(path.relative_to(root).as_posix())
    expected = expected_retained_paths()
    if manifest_expected:
        expected.add("fetch_manifest.json")
    if actual != expected:
        raise SourceContractError(
            "SOURCE_FILE_SET_MISMATCH:"
            f"missing={sorted(expected - actual)[:8]}:"
            f"extra={sorted(actual - expected)[:8]}"
        )


def current_manifest_entries(
    root: Path,
    *,
    manifest_expected: bool,
) -> list[dict[str, Any]]:
    validate_source_file_set(root, manifest_expected=manifest_expected)
    rows: list[dict[str, Any]] = []
    for expected in EXPECTED_SOURCE_OBJECTS:
        archive_path = safe_destination(root, expected["relative_path"])
        checksum_path = safe_destination(
            root,
            expected["checksum_relative_path"],
        )
        official = checksum_value(
            checksum_path.read_bytes(),
            expected["archive_name"],
        )
        actual = digest_path(archive_path)
        if actual != official:
            raise SourceContractError(
                f"OFFICIAL_ARCHIVE_CHECKSUM_MISMATCH:"
                f"{expected['relative_path']}"
            )
        for path, relative, url in (
            (
                archive_path,
                expected["relative_path"],
                expected["archive_url"],
            ),
            (
                checksum_path,
                expected["checksum_relative_path"],
                expected["checksum_url"],
            ),
        ):
            rows.append(
                {
                    "path": relative,
                    "url": url,
                    "size": path.stat().st_size,
                    "sha256": digest_path(path),
                }
            )
    rows.sort(key=lambda item: item["path"])
    if len(rows) != 406 or len({item["path"] for item in rows}) != 406:
        raise SourceContractError("CURRENT_SOURCE_OBJECT_COUNT_CHANGED")
    return rows


def source_identity(semantic_digest: str, objects: list[dict[str, Any]]) -> str:
    return digest_object(
        {
            "semantic_digest": semantic_digest,
            "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
            "objects": objects,
        }
    )


def command_fetch(args: argparse.Namespace) -> None:
    seal, review = verify_pre_result_review()
    if EVIDENCE_DIR.exists():
        raise SequenceError("EVIDENCE_EXISTS_BEFORE_FETCH")
    source_root = external_data_root(args.data_root, must_exist=False)
    source_root.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(
        tempfile.mkdtemp(prefix=".fetch-", dir=str(source_root.parent))
    ).resolve()
    try:
        acquisition: list[dict[str, Any]] = []
        for expected in EXPECTED_SOURCE_OBJECTS:
            checksum_raw, checksum_http = request_bytes(
                expected["checksum_url"]
            )
            official = checksum_value(
                checksum_raw,
                expected["archive_name"],
            )
            archive_raw, archive_http = request_bytes(expected["archive_url"])
            if digest_bytes(archive_raw) != official:
                raise SourceContractError(
                    f"DOWNLOADED_ARCHIVE_CHECKSUM_MISMATCH:"
                    f"{expected['relative_path']}"
                )
            validate_zip_bytes(archive_raw, expected["csv_member"])
            archive_path = safe_destination(
                temporary,
                expected["relative_path"],
            )
            checksum_path = safe_destination(
                temporary,
                expected["checksum_relative_path"],
            )
            atomic_write_bytes(archive_path, archive_raw)
            atomic_write_bytes(checksum_path, checksum_raw)
            acquisition.append(
                {
                    "kind": expected["kind"],
                    "key": expected["key"],
                    "archive_path": expected["relative_path"],
                    "archive_http": archive_http,
                    "checksum_path": expected["checksum_relative_path"],
                    "checksum_http": checksum_http,
                    "official_archive_sha256": official,
                }
            )
        objects = current_manifest_entries(
            temporary,
            manifest_expected=False,
        )
        identity = source_identity(seal["semantic_digest"], objects)
        atomic_write_json(
            temporary / "fetch_manifest.json",
            {
                "artifact": "fetch_manifest",
                "created_at_utc": utc_now(),
                "semantic_digest": seal["semantic_digest"],
                "pre_result_review_digest": review["canonical_digest"],
                "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
                "archive_count": len(EXPECTED_SOURCE_OBJECTS),
                "retained_object_count": len(objects),
                "objects": objects,
                "source_identity": identity,
                "acquisition": acquisition,
                "market_data_used": False,
                "outcomes_computed": False,
            },
        )
        current_manifest_entries(temporary, manifest_expected=True)
        temporary.replace(source_root)
    except Exception:
        if temporary.exists():
            safe_remove_temporary_tree(
                temporary,
                source_root.parent,
                ".fetch-",
            )
        raise
    print(
        json.dumps(
            {
                "status": "FETCHED",
                "archive_count": len(EXPECTED_SOURCE_OBJECTS),
                "retained_object_count": 406,
                "source_root": str(source_root),
            },
            sort_keys=True,
        )
    )


def verify_current_source(
    source_root: Path,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, Any],
    Path,
]:
    seal, review = verify_pre_result_review()
    source_root = external_data_root(str(source_root), must_exist=True)
    manifest_path = source_root / "fetch_manifest.json"
    manifest = read_json(manifest_path)
    verify_artifact(manifest, "fetch_manifest")
    objects = current_manifest_entries(source_root, manifest_expected=True)
    identity = source_identity(seal["semantic_digest"], objects)
    if manifest.get("artifact") != "fetch_manifest":
        raise SourceContractError("FETCH_MANIFEST_ARTIFACT_CHANGED")
    if manifest.get("semantic_digest") != seal["semantic_digest"]:
        raise SourceContractError("FETCH_MANIFEST_SEMANTIC_CHANGED")
    if manifest.get("pre_result_review_digest") != review["canonical_digest"]:
        raise SourceContractError("FETCH_MANIFEST_REVIEW_BINDING_CHANGED")
    if manifest.get("source_contract_digest") != (
        EXPECTED_SOURCE_CONTRACT_DIGEST
    ):
        raise SourceContractError("FETCH_MANIFEST_CONTRACT_CHANGED")
    if manifest.get("archive_count") != len(EXPECTED_SOURCE_OBJECTS):
        raise SourceContractError("FETCH_MANIFEST_ARCHIVE_COUNT_CHANGED")
    if manifest.get("retained_object_count") != len(objects):
        raise SourceContractError("FETCH_MANIFEST_OBJECT_COUNT_CHANGED")
    if manifest.get("objects") != objects:
        raise SourceContractError("FETCH_MANIFEST_CURRENT_BYTES_CHANGED")
    if manifest.get("source_identity") != identity:
        raise SourceContractError("FETCH_MANIFEST_SOURCE_IDENTITY_CHANGED")
    return seal, review, manifest, source_root


@dataclass(frozen=True)
class EpochValue:
    raw: int
    units_per_second: int
    instant: datetime


@dataclass(frozen=True)
class DailyBar:
    day: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal


@dataclass(frozen=True)
class FirstDayRisk:
    instant: datetime
    minute0_low: Decimal
    post_action_low: Decimal


@dataclass(frozen=True)
class MarketData:
    daily: dict[date, DailyBar]
    execution_open: dict[datetime, Decimal]
    first_day_risk: dict[datetime, FirstDayRisk]
    source_identity: str
    fetch_manifest_digest: str
    source_binding_digest: str
    structural_summary: dict[str, Any]


def parse_epoch(raw: str, label: str) -> EpochValue:
    if MILLISECOND_TEXT.fullmatch(raw):
        units = 1_000
    elif MICROSECOND_TEXT.fullmatch(raw):
        units = 1_000_000
    else:
        raise SourceContractError(f"TIMESTAMP_UNIT_INVALID:{label}:{raw}")
    value = int(raw)
    seconds, remainder = divmod(value, units)
    instant = EPOCH + timedelta(
        seconds=seconds,
        microseconds=remainder * (1_000_000 // units),
    )
    return EpochValue(
        raw=value,
        units_per_second=units,
        instant=instant,
    )


def parse_decimal(raw: str, label: str, *, positive: bool) -> Decimal:
    try:
        value = Decimal(raw)
    except InvalidOperation as error:
        raise SourceContractError(f"DECIMAL_INVALID:{label}:{raw}") from error
    if not value.is_finite():
        raise SourceContractError(f"DECIMAL_NONFINITE:{label}:{raw}")
    if positive and value <= ZERO:
        raise SourceContractError(f"DECIMAL_NOT_POSITIVE:{label}:{raw}")
    if not positive and value < ZERO:
        raise SourceContractError(f"DECIMAL_NEGATIVE:{label}:{raw}")
    return value


def parse_kline_row(
    row: Sequence[str],
    *,
    expected_open: datetime,
    interval_seconds: int,
    label: str,
) -> tuple[Decimal, Decimal, Decimal, Decimal, int]:
    if len(row) != 12:
        raise SourceContractError(
            f"KLINE_COLUMN_COUNT_INVALID:{label}:{len(row)}"
        )
    opened = parse_epoch(row[0], f"{label}:open_time")
    closed = parse_epoch(row[6], f"{label}:close_time")
    if opened.units_per_second != closed.units_per_second:
        raise SourceContractError(f"KLINE_TIMESTAMP_UNIT_MIXED:{label}")
    if opened.instant != expected_open:
        raise SourceContractError(
            f"KLINE_OPEN_TIME_MISMATCH:{label}:"
            f"{opened.instant.isoformat()}:{expected_open.isoformat()}"
        )
    expected_close_raw = (
        opened.raw + interval_seconds * opened.units_per_second - 1
    )
    if closed.raw != expected_close_raw:
        raise SourceContractError(
            f"KLINE_CLOSE_TIME_MISMATCH:{label}:"
            f"{closed.raw}:{expected_close_raw}"
        )
    open_value = parse_decimal(row[1], f"{label}:open", positive=True)
    high = parse_decimal(row[2], f"{label}:high", positive=True)
    low = parse_decimal(row[3], f"{label}:low", positive=True)
    close = parse_decimal(row[4], f"{label}:close", positive=True)
    if low > min(open_value, close) or high < max(open_value, close):
        raise SourceContractError(f"KLINE_OHLC_ORDER_INVALID:{label}")
    for index, name in (
        (5, "volume"),
        (7, "quote_volume"),
        (9, "taker_buy_base"),
        (10, "taker_buy_quote"),
        (11, "ignore"),
    ):
        parse_decimal(row[index], f"{label}:{name}", positive=False)
    if re.fullmatch(r"[0-9]+", row[8]) is None:
        raise SourceContractError(f"KLINE_TRADE_COUNT_INVALID:{label}")
    return open_value, high, low, close, opened.units_per_second


def archive_rows(path: Path, expected_member: str) -> list[list[str]]:
    try:
        with zipfile.ZipFile(path) as bundle:
            if bundle.namelist() != [expected_member]:
                raise SourceContractError(
                    f"ZIP_MEMBER_SET_INVALID:{path.name}:"
                    f"{bundle.namelist()}:{expected_member}"
                )
            info = bundle.getinfo(expected_member)
            if info.is_dir() or not 0 < info.file_size <= MAX_CSV_MEMBER_BYTES:
                raise SourceContractError(
                    f"ZIP_MEMBER_SIZE_INVALID:{path.name}:{info.file_size}"
                )
            failed_member = bundle.testzip()
            if failed_member is not None:
                raise SourceContractError(
                    f"ZIP_CRC_FAILURE:{path.name}:{failed_member}"
                )
            with bundle.open(expected_member) as raw_handle:
                with io.TextIOWrapper(
                    raw_handle,
                    encoding="utf-8-sig",
                    newline="",
                ) as text_handle:
                    return [list(row) for row in csv.reader(text_handle)]
    except zipfile.BadZipFile as error:
        raise SourceContractError(f"BAD_ZIP:{path}") from error
    except UnicodeError as error:
        raise SourceContractError(f"CSV_NOT_UTF8:{path}") from error


def expected_daily_dates() -> tuple[date, ...]:
    start = date(2017, 9, 1)
    end = date(2026, 7, 1)
    rows: list[date] = []
    current = start
    while current < end:
        rows.append(current)
        current += timedelta(days=1)
    return tuple(rows)


def expected_execution_instants() -> tuple[datetime, ...]:
    return tuple(
        datetime(
            int(month[:4]),
            int(month[5:]),
            1,
            0,
            1,
            tzinfo=UTC,
        )
        for month in month_range("2018-07", "2026-07")
    )


EXPECTED_DAILY_DATES = expected_daily_dates()
EXPECTED_EXECUTION_INSTANTS = expected_execution_instants()


def manifest_sha_map(manifest: dict[str, Any]) -> dict[str, str]:
    objects = manifest.get("objects")
    if not isinstance(objects, list):
        raise SourceContractError("FETCH_MANIFEST_OBJECTS_INVALID")
    result: dict[str, str] = {}
    for item in objects:
        if not isinstance(item, dict):
            raise SourceContractError("FETCH_MANIFEST_OBJECT_INVALID")
        path = item.get("path")
        sha = item.get("sha256")
        if not isinstance(path, str) or not isinstance(sha, str):
            raise SourceContractError("FETCH_MANIFEST_OBJECT_FIELDS_INVALID")
        if path in result:
            raise SourceContractError(
                f"FETCH_MANIFEST_OBJECT_PATH_DUPLICATE:{path}"
            )
        result[path] = sha
    return result


def scan_source(source_root: Path) -> MarketData:
    seal, review, manifest, root = verify_current_source(source_root)
    sha_map = manifest_sha_map(manifest)
    daily: dict[date, DailyBar] = {}
    execution: dict[datetime, Decimal] = {}
    first_day_risk: dict[datetime, FirstDayRisk] = {}
    binding_rows: list[dict[str, Any]] = []
    unit_counts = {"milliseconds": 0, "microseconds": 0}
    minute_rows_validated = 0

    for expected in EXPECTED_SOURCE_OBJECTS:
        archive_path = safe_destination(root, expected["relative_path"])
        rows = archive_rows(archive_path, expected["csv_member"])
        archive_sha = sha_map.get(expected["relative_path"])
        if archive_sha is None:
            raise SourceContractError(
                f"ARCHIVE_NOT_BOUND_IN_FETCH_MANIFEST:"
                f"{expected['relative_path']}"
            )
        if expected["kind"] == "monthly_1d":
            year = int(expected["key"][:4])
            month = int(expected["key"][5:])
            day_count = calendar.monthrange(year, month)[1]
            if len(rows) != day_count:
                raise SourceContractError(
                    f"MONTHLY_1D_ROW_COUNT_INVALID:"
                    f"{expected['key']}:{len(rows)}:{day_count}"
                )
            for index, row in enumerate(rows, start=1):
                current_day = date(year, month, index)
                expected_open = datetime(
                    year,
                    month,
                    index,
                    tzinfo=UTC,
                )
                (
                    open_value,
                    high,
                    low,
                    close,
                    units,
                ) = parse_kline_row(
                    row,
                    expected_open=expected_open,
                    interval_seconds=86_400,
                    label=f"{expected['key']}:{index}",
                )
                if current_day in daily:
                    raise SourceContractError(
                        f"DAILY_KEY_DUPLICATE:{current_day.isoformat()}"
                    )
                daily[current_day] = DailyBar(
                    day=current_day,
                    open=open_value,
                    high=high,
                    low=low,
                    close=close,
                )
                unit_counts[
                    "milliseconds" if units == 1_000 else "microseconds"
                ] += 1
                binding_rows.append(
                    {
                        "kind": "daily_ohlc",
                        "key": current_day.isoformat(),
                        "object": expected["relative_path"],
                        "archive_sha256": archive_sha,
                        "columns": ["low", "close"],
                    }
                )
        elif expected["kind"] == "first_day_1m":
            day = date.fromisoformat(expected["key"])
            if len(rows) != 1_440:
                raise SourceContractError(
                    f"FIRST_DAY_1M_ROW_COUNT_INVALID:"
                    f"{expected['key']}:{len(rows)}"
                )
            target: Decimal | None = None
            minute0_low: Decimal | None = None
            post_action_low: Decimal | None = None
            for index, row in enumerate(rows):
                expected_open = datetime(
                    day.year,
                    day.month,
                    day.day,
                    tzinfo=UTC,
                ) + timedelta(minutes=index)
                (
                    open_value,
                    _high,
                    low,
                    _close,
                    units,
                ) = parse_kline_row(
                    row,
                    expected_open=expected_open,
                    interval_seconds=60,
                    label=f"{expected['key']}:{index:04d}",
                )
                unit_counts[
                    "milliseconds" if units == 1_000 else "microseconds"
                ] += 1
                minute_rows_validated += 1
                if index == 0:
                    minute0_low = low
                if index == 1:
                    target = open_value
                if index >= 1 and (
                    post_action_low is None or low < post_action_low
                ):
                    post_action_low = low
            target_instant = datetime(
                day.year,
                day.month,
                day.day,
                0,
                1,
                tzinfo=UTC,
            )
            if (
                target is None
                or minute0_low is None
                or post_action_low is None
                or target_instant in execution
                or target_instant in first_day_risk
            ):
                raise SourceContractError(
                    f"EXECUTION_KEY_NOT_UNIQUE:{target_instant.isoformat()}"
                )
            execution[target_instant] = target
            first_day_risk[target_instant] = FirstDayRisk(
                instant=target_instant,
                minute0_low=minute0_low,
                post_action_low=post_action_low,
            )
            binding_rows.append(
                {
                    "kind": "first_day_execution_and_split_lows",
                    "key": target_instant.isoformat().replace("+00:00", "Z"),
                    "object": expected["relative_path"],
                    "archive_sha256": archive_sha,
                    "minute0_low": {
                        "row_range_zero_based_inclusive": [0, 0],
                        "column_index_zero_based": 3,
                    },
                    "execution_open": {
                        "row_index_zero_based": 1,
                        "column_index_zero_based": 1,
                    },
                    "post_action_low": {
                        "row_range_zero_based_inclusive": [1, 1439],
                        "column_index_zero_based": 3,
                        "reduction": "min",
                    },
                }
            )
        else:
            raise SourceContractError(
                f"UNKNOWN_SOURCE_KIND:{expected['kind']}"
            )

    if set(daily) != set(EXPECTED_DAILY_DATES):
        missing = sorted(set(EXPECTED_DAILY_DATES) - set(daily))
        extra = sorted(set(daily) - set(EXPECTED_DAILY_DATES))
        raise SourceContractError(
            f"DAILY_COVERAGE_MISMATCH:"
            f"missing={missing[:4]}:extra={extra[:4]}"
        )
    if set(execution) != set(EXPECTED_EXECUTION_INSTANTS):
        missing_instants = sorted(
            set(EXPECTED_EXECUTION_INSTANTS) - set(execution)
        )
        extra_instants = sorted(
            set(execution) - set(EXPECTED_EXECUTION_INSTANTS)
        )
        raise SourceContractError(
            "EXECUTION_COVERAGE_MISMATCH:"
            f"missing={missing_instants[:4]}:extra={extra_instants[:4]}"
        )
    if set(first_day_risk) != set(EXPECTED_EXECUTION_INSTANTS):
        raise SourceContractError("FIRST_DAY_RISK_COVERAGE_MISMATCH")
    cross_source_checks = 0
    for instant, price in execution.items():
        bar = daily.get(instant.date())
        if bar is None:
            if instant != PERIODS["full"][1]:
                raise SourceContractError(
                    f"EXECUTION_DAY_BAR_MISSING:{iso_z(instant)}"
                )
            continue
        if not bar.low <= price <= bar.high:
            raise SourceContractError(
                f"EXECUTION_OPEN_OUTSIDE_DAILY_RANGE:{iso_z(instant)}"
            )
        risk = first_day_risk[instant]
        if min(risk.minute0_low, risk.post_action_low) != bar.low:
            raise SourceContractError(
                f"FIRST_DAY_SPLIT_LOW_DAILY_MISMATCH:{iso_z(instant)}"
            )
        cross_source_checks += 1
    summary = {
        "archive_count": len(EXPECTED_SOURCE_OBJECTS),
        "retained_object_count": 406,
        "daily_rows_validated": len(daily),
        "minute_rows_validated": minute_rows_validated,
        "execution_keys_bound": len(execution),
        "first_day_split_low_keys_bound": len(first_day_risk),
        "execution_daily_range_cross_checks": cross_source_checks,
        "timestamp_unit_row_counts": unit_counts,
        "price_values_persisted_by_preflight": False,
        "signals_or_returns_computed_by_preflight": False,
    }
    return MarketData(
        daily=daily,
        execution_open=execution,
        first_day_risk=first_day_risk,
        source_identity=manifest["source_identity"],
        fetch_manifest_digest=manifest["canonical_digest"],
        source_binding_digest=digest_object(binding_rows),
        structural_summary=summary,
    )


def replay_zip_csv_rows(
    archive_raw: bytes,
    expected_member: str,
) -> list[list[str]]:
    if not 0 < len(archive_raw) <= MAX_HTTP_BODY_BYTES:
        raise SourceContractError("REPLAY_ARCHIVE_BYTE_SIZE_INVALID")
    try:
        with zipfile.ZipFile(io.BytesIO(archive_raw), mode="r") as bundle:
            members = bundle.infolist()
            if (
                len(members) != 1
                or members[0].filename != expected_member
                or members[0].is_dir()
            ):
                raise SourceContractError(
                    f"REPLAY_ZIP_MEMBER_INVALID:{expected_member}"
                )
            if not 0 < members[0].file_size <= MAX_CSV_MEMBER_BYTES:
                raise SourceContractError(
                    f"REPLAY_ZIP_MEMBER_SIZE_INVALID:{expected_member}"
                )
            corrupt = bundle.testzip()
            if corrupt is not None:
                raise SourceContractError(
                    f"REPLAY_ZIP_CRC_FAILURE:{corrupt}"
                )
            member_raw = bundle.read(expected_member)
    except zipfile.BadZipFile as error:
        raise SourceContractError(
            f"REPLAY_BAD_ZIP:{expected_member}"
        ) from error
    try:
        text = member_raw.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise SourceContractError(
            f"REPLAY_CSV_NOT_UTF8:{expected_member}"
        ) from error
    return [
        list(row)
        for row in csv.reader(io.StringIO(text, newline=""))
    ]


def replay_epoch_value(raw: str, label: str) -> tuple[int, int, datetime]:
    if not raw.isascii() or not raw.isdecimal():
        raise SourceContractError(
            f"REPLAY_TIMESTAMP_NOT_DECIMAL:{label}:{raw}"
        )
    value = int(raw)
    if 1_000_000_000_000 <= value < 10_000_000_000_000:
        units = 1_000
    elif 1_000_000_000_000_000 <= value < 10_000_000_000_000_000:
        units = 1_000_000
    else:
        raise SourceContractError(
            f"REPLAY_TIMESTAMP_MAGNITUDE_INVALID:{label}:{raw}"
        )
    whole_seconds, fractional = divmod(value, units)
    instant = datetime.fromtimestamp(whole_seconds, tz=UTC).replace(
        microsecond=fractional * (1_000_000 // units)
    )
    return value, units, instant


def replay_decimal_value(
    raw: str,
    label: str,
    *,
    strictly_positive: bool,
) -> Decimal:
    if raw != raw.strip() or not raw:
        raise SourceContractError(
            f"REPLAY_DECIMAL_TEXT_INVALID:{label}:{raw!r}"
        )
    try:
        value = Decimal(raw)
    except InvalidOperation as error:
        raise SourceContractError(
            f"REPLAY_DECIMAL_INVALID:{label}:{raw}"
        ) from error
    if not value.is_finite():
        raise SourceContractError(
            f"REPLAY_DECIMAL_NONFINITE:{label}:{raw}"
        )
    if strictly_positive and value <= ZERO:
        raise SourceContractError(
            f"REPLAY_DECIMAL_NOT_POSITIVE:{label}:{raw}"
        )
    if not strictly_positive and value < ZERO:
        raise SourceContractError(
            f"REPLAY_DECIMAL_NEGATIVE:{label}:{raw}"
        )
    return value


def replay_validate_kline(
    row: Sequence[str],
    *,
    expected_open: datetime,
    interval_seconds: int,
    label: str,
) -> tuple[Decimal, Decimal, Decimal, Decimal, int]:
    if len(row) != 12:
        raise SourceContractError(
            f"REPLAY_KLINE_COLUMN_COUNT_INVALID:{label}:{len(row)}"
        )
    open_raw, open_units, opened_at = replay_epoch_value(
        row[0],
        f"{label}:open_time",
    )
    close_raw, close_units, _closed_at = replay_epoch_value(
        row[6],
        f"{label}:close_time",
    )
    if open_units != close_units:
        raise SourceContractError(
            f"REPLAY_KLINE_TIMESTAMP_UNIT_MIXED:{label}"
        )
    if opened_at != expected_open:
        raise SourceContractError(
            f"REPLAY_KLINE_OPEN_TIME_MISMATCH:{label}:"
            f"{opened_at.isoformat()}:{expected_open.isoformat()}"
        )
    if close_raw != open_raw + interval_seconds * open_units - 1:
        raise SourceContractError(
            f"REPLAY_KLINE_CLOSE_TIME_MISMATCH:{label}"
        )
    open_value = replay_decimal_value(
        row[1],
        f"{label}:open",
        strictly_positive=True,
    )
    high = replay_decimal_value(
        row[2],
        f"{label}:high",
        strictly_positive=True,
    )
    low = replay_decimal_value(
        row[3],
        f"{label}:low",
        strictly_positive=True,
    )
    close = replay_decimal_value(
        row[4],
        f"{label}:close",
        strictly_positive=True,
    )
    if low > open_value or low > close or high < open_value or high < close:
        raise SourceContractError(
            f"REPLAY_KLINE_OHLC_ORDER_INVALID:{label}"
        )
    for index, name in (
        (5, "volume"),
        (7, "quote_volume"),
        (9, "taker_buy_base"),
        (10, "taker_buy_quote"),
        (11, "ignore"),
    ):
        replay_decimal_value(
            row[index],
            f"{label}:{name}",
            strictly_positive=False,
        )
    trade_text = row[8]
    if (
        not trade_text
        or not trade_text.isascii()
        or not trade_text.isdecimal()
    ):
        raise SourceContractError(
            f"REPLAY_KLINE_TRADE_COUNT_INVALID:{label}"
        )
    return open_value, high, low, close, open_units


def replay_scan_source(source_root: Path) -> MarketData:
    _seal, _review, manifest, root = verify_current_source(source_root)
    object_hashes = manifest_sha_map(manifest)
    replay_daily: dict[date, DailyBar] = {}
    replay_execution: dict[datetime, Decimal] = {}
    replay_first_day_risk: dict[datetime, FirstDayRisk] = {}
    replay_bindings: list[dict[str, Any]] = []
    replay_units = {"milliseconds": 0, "microseconds": 0}
    validated_minutes = 0

    for contract in EXPECTED_SOURCE_OBJECTS:
        archive = safe_destination(root, contract["relative_path"])
        rows = replay_zip_csv_rows(
            archive.read_bytes(),
            contract["csv_member"],
        )
        archive_hash = object_hashes.get(contract["relative_path"])
        if archive_hash is None:
            raise SourceContractError(
                f"REPLAY_ARCHIVE_MANIFEST_BINDING_MISSING:"
                f"{contract['relative_path']}"
            )
        if contract["kind"] == "monthly_1d":
            year, month_number = (
                int(part)
                for part in contract["key"].split("-")
            )
            expected_count = calendar.monthrange(
                year,
                month_number,
            )[1]
            if len(rows) != expected_count:
                raise SourceContractError(
                    f"REPLAY_MONTHLY_1D_ROW_COUNT_INVALID:"
                    f"{contract['key']}:{len(rows)}:{expected_count}"
                )
            for zero_index, row in enumerate(rows):
                day_number = zero_index + 1
                current_day = date(year, month_number, day_number)
                opened_at = datetime(
                    year,
                    month_number,
                    day_number,
                    tzinfo=UTC,
                )
                (
                    open_value,
                    high,
                    low,
                    close,
                    units,
                ) = replay_validate_kline(
                    row,
                    expected_open=opened_at,
                    interval_seconds=86_400,
                    label=(
                        f"replay:{contract['key']}:{day_number}"
                    ),
                )
                if current_day in replay_daily:
                    raise SourceContractError(
                        f"REPLAY_DAILY_KEY_DUPLICATE:"
                        f"{current_day.isoformat()}"
                    )
                replay_daily[current_day] = DailyBar(
                    day=current_day,
                    open=open_value,
                    high=high,
                    low=low,
                    close=close,
                )
                unit_name = (
                    "milliseconds"
                    if units == 1_000
                    else "microseconds"
                )
                replay_units[unit_name] += 1
                replay_bindings.append(
                    {
                        "kind": "daily_ohlc",
                        "key": current_day.isoformat(),
                        "object": contract["relative_path"],
                        "archive_sha256": archive_hash,
                        "columns": ["low", "close"],
                    }
                )
        elif contract["kind"] == "first_day_1m":
            archive_day = date.fromisoformat(contract["key"])
            if len(rows) != 1_440:
                raise SourceContractError(
                    f"REPLAY_FIRST_DAY_1M_ROW_COUNT_INVALID:"
                    f"{contract['key']}:{len(rows)}"
                )
            minute_zero_low: Decimal | None = None
            action_open: Decimal | None = None
            after_action_low: Decimal | None = None
            for minute_number, row in enumerate(rows):
                opened_at = datetime(
                    archive_day.year,
                    archive_day.month,
                    archive_day.day,
                    tzinfo=UTC,
                ) + timedelta(minutes=minute_number)
                (
                    row_open,
                    _row_high,
                    row_low,
                    _row_close,
                    units,
                ) = replay_validate_kline(
                    row,
                    expected_open=opened_at,
                    interval_seconds=60,
                    label=(
                        f"replay:{contract['key']}:{minute_number:04d}"
                    ),
                )
                unit_name = (
                    "milliseconds"
                    if units == 1_000
                    else "microseconds"
                )
                replay_units[unit_name] += 1
                validated_minutes += 1
                if minute_number == 0:
                    minute_zero_low = row_low
                if minute_number == 1:
                    action_open = row_open
                if minute_number >= 1 and (
                    after_action_low is None
                    or row_low < after_action_low
                ):
                    after_action_low = row_low
            action_instant = datetime(
                archive_day.year,
                archive_day.month,
                archive_day.day,
                0,
                1,
                tzinfo=UTC,
            )
            if (
                minute_zero_low is None
                or action_open is None
                or after_action_low is None
                or action_instant in replay_execution
                or action_instant in replay_first_day_risk
            ):
                raise SourceContractError(
                    f"REPLAY_EXECUTION_KEY_NOT_UNIQUE:"
                    f"{replay_iso_z(action_instant)}"
                )
            replay_execution[action_instant] = action_open
            replay_first_day_risk[action_instant] = FirstDayRisk(
                instant=action_instant,
                minute0_low=minute_zero_low,
                post_action_low=after_action_low,
            )
            replay_bindings.append(
                {
                    "kind": "first_day_execution_and_split_lows",
                    "key": replay_iso_z(action_instant),
                    "object": contract["relative_path"],
                    "archive_sha256": archive_hash,
                    "minute0_low": {
                        "row_range_zero_based_inclusive": [0, 0],
                        "column_index_zero_based": 3,
                    },
                    "execution_open": {
                        "row_index_zero_based": 1,
                        "column_index_zero_based": 1,
                    },
                    "post_action_low": {
                        "row_range_zero_based_inclusive": [1, 1439],
                        "column_index_zero_based": 3,
                        "reduction": "min",
                    },
                }
            )
        else:
            raise SourceContractError(
                f"REPLAY_SOURCE_KIND_UNKNOWN:{contract['kind']}"
            )

    if set(replay_daily) != set(EXPECTED_DAILY_DATES):
        raise SourceContractError("REPLAY_DAILY_COVERAGE_MISMATCH")
    expected_instants = set(EXPECTED_EXECUTION_INSTANTS)
    if set(replay_execution) != expected_instants:
        raise SourceContractError("REPLAY_EXECUTION_COVERAGE_MISMATCH")
    if set(replay_first_day_risk) != expected_instants:
        raise SourceContractError(
            "REPLAY_FIRST_DAY_RISK_COVERAGE_MISMATCH"
        )
    range_checks = 0
    for instant, execution_value in replay_execution.items():
        day_bar = replay_daily.get(instant.date())
        if day_bar is None:
            if instant != PERIODS["full"][1]:
                raise SourceContractError(
                    "REPLAY_EXECUTION_DAY_BAR_MISSING:"
                    f"{replay_iso_z(instant)}"
                )
            continue
        if not day_bar.low <= execution_value <= day_bar.high:
            raise SourceContractError(
                "REPLAY_EXECUTION_OUTSIDE_DAILY_RANGE:"
                f"{replay_iso_z(instant)}"
            )
        risk = replay_first_day_risk[instant]
        if min(risk.minute0_low, risk.post_action_low) != day_bar.low:
            raise SourceContractError(
                "REPLAY_SPLIT_LOW_DAILY_MISMATCH:"
                f"{replay_iso_z(instant)}"
            )
        range_checks += 1
    summary = {
        "archive_count": len(EXPECTED_SOURCE_OBJECTS),
        "retained_object_count": 406,
        "daily_rows_validated": len(replay_daily),
        "minute_rows_validated": validated_minutes,
        "execution_keys_bound": len(replay_execution),
        "first_day_split_low_keys_bound": len(replay_first_day_risk),
        "execution_daily_range_cross_checks": range_checks,
        "timestamp_unit_row_counts": replay_units,
        "price_values_persisted_by_preflight": False,
        "signals_or_returns_computed_by_preflight": False,
    }
    return MarketData(
        daily=replay_daily,
        execution_open=replay_execution,
        first_day_risk=replay_first_day_risk,
        source_identity=manifest["source_identity"],
        fetch_manifest_digest=manifest["canonical_digest"],
        source_binding_digest=digest_object(replay_bindings),
        structural_summary=summary,
    )


def evidence_path(name: str) -> Path:
    return EVIDENCE_DIR / name


def source_manifest_payload(
    market: MarketData,
    seal: dict[str, Any],
    review: dict[str, Any],
) -> dict[str, Any]:
    return {
        "artifact": "source_manifest",
        "created_at_utc": utc_now(),
        "candidate_id": "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1",
        "semantic_digest": seal["semantic_digest"],
        "seal_canonical_digest": seal["canonical_digest"],
        "pre_result_review_digest": review["canonical_digest"],
        "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
        "fetch_manifest_digest": market.fetch_manifest_digest,
        "source_identity": market.source_identity,
        "source_binding_digest": market.source_binding_digest,
        "structural_summary": market.structural_summary,
        "market_data_used_for_integrity_only": True,
        "prices_persisted": False,
        "outcomes_computed": False,
    }


def reject_existing_outcome_evidence() -> None:
    for name in (
        "pre_result_lock.json",
        "analysis.json",
        "replay.json",
        "qualification.json",
    ):
        if evidence_path(name).exists():
            raise SequenceError(f"PREMATURE_EVIDENCE_EXISTS:{name}")


def command_preflight(args: argparse.Namespace) -> None:
    if evidence_path("source_manifest.json").exists():
        raise SequenceError("SOURCE_MANIFEST_ALREADY_EXISTS")
    if evidence_path("preflight.json").exists():
        raise SequenceError("PREFLIGHT_ALREADY_EXISTS")
    reject_existing_outcome_evidence()
    source_root = external_data_root(args.data_root, must_exist=True)
    seal, review = verify_pre_result_review()
    market = scan_source(source_root)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    source_manifest = atomic_write_json(
        evidence_path("source_manifest.json"),
        source_manifest_payload(market, seal, review),
    )
    preflight = atomic_write_json(
        evidence_path("preflight.json"),
        {
            "artifact": "preflight",
            "created_at_utc": utc_now(),
            "candidate_id": (
                "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1"
            ),
            "semantic_digest": seal["semantic_digest"],
            "seal_canonical_digest": seal["canonical_digest"],
            "pre_result_review_digest": review["canonical_digest"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "source_identity": market.source_identity,
            "source_binding_digest": market.source_binding_digest,
            "structural_summary": market.structural_summary,
            "integrity_pass": True,
            "market_data_used_for_integrity_only": True,
            "prices_persisted": False,
            "signals_computed": False,
            "outcomes_computed": False,
        },
    )
    print(
        json.dumps(
            {
                "status": "PREFLIGHT_PASSED",
                "preflight_digest": preflight["canonical_digest"],
                "source_identity": market.source_identity,
                "outcomes_computed": False,
            },
            sort_keys=True,
        )
    )


def require_preflight(
    market: MarketData,
    seal: dict[str, Any],
    review: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    source_manifest = read_json(evidence_path("source_manifest.json"))
    preflight = read_json(evidence_path("preflight.json"))
    verify_artifact(source_manifest, "source_manifest")
    verify_artifact(preflight, "preflight")
    expected_source = source_manifest_payload(market, seal, review)
    for key, value in expected_source.items():
        if key == "created_at_utc":
            continue
        if source_manifest.get(key) != value:
            raise SourceContractError(
                f"SOURCE_MANIFEST_CURRENT_BINDING_CHANGED:{key}"
            )
    expected_preflight = {
        "artifact": "preflight",
        "candidate_id": "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1",
        "semantic_digest": seal["semantic_digest"],
        "seal_canonical_digest": seal["canonical_digest"],
        "pre_result_review_digest": review["canonical_digest"],
        "source_manifest_digest": source_manifest["canonical_digest"],
        "source_identity": market.source_identity,
        "source_binding_digest": market.source_binding_digest,
        "structural_summary": market.structural_summary,
        "integrity_pass": True,
        "market_data_used_for_integrity_only": True,
        "prices_persisted": False,
        "signals_computed": False,
        "outcomes_computed": False,
    }
    for key, value in expected_preflight.items():
        if preflight.get(key) != value:
            raise SourceContractError(
                f"PREFLIGHT_CURRENT_BINDING_CHANGED:{key}"
            )
    return source_manifest, preflight


def frozen_configuration(seal: dict[str, Any]) -> dict[str, Any]:
    return {
        "checkpoint_canonical_digest": seal["checkpoint_canonical_digest"],
        "semantic_digest": seal["semantic_digest"],
        "source_contract_digest": EXPECTED_SOURCE_CONTRACT_DIGEST,
        "periods": {
            name: [
                iso_z(start),
                iso_z(end),
            ]
            for name, (start, end) in PERIODS.items()
        },
        "costs": {
            name: str(cost)
            for name, cost in COSTS.items()
        },
        "reporting_quantum": str(REPORTING_QUANTUM),
        "sample_sufficiency": {
            "full": 4,
            "context_1": 1,
            "context_2": 1,
            "context_3": 1,
        },
    }


def command_lock(args: argparse.Namespace) -> None:
    if evidence_path("pre_result_lock.json").exists():
        raise SequenceError("PRE_RESULT_LOCK_ALREADY_EXISTS")
    for name in ("analysis.json", "replay.json", "qualification.json"):
        if evidence_path(name).exists():
            raise SequenceError(f"OUTCOME_EXISTS_BEFORE_LOCK:{name}")
    source_root = external_data_root(args.data_root, must_exist=True)
    seal, review = verify_pre_result_review()
    market = scan_source(source_root)
    source_manifest, preflight = require_preflight(market, seal, review)
    configuration = frozen_configuration(seal)
    lock = atomic_write_json(
        evidence_path("pre_result_lock.json"),
        {
            "artifact": "pre_result_lock",
            "created_at_utc": utc_now(),
            "candidate_id": (
                "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1"
            ),
            "semantic_digest": seal["semantic_digest"],
            "seal_canonical_digest": seal["canonical_digest"],
            "pre_result_review_digest": review["canonical_digest"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "preflight_digest": preflight["canonical_digest"],
            "source_identity": market.source_identity,
            "source_binding_digest": market.source_binding_digest,
            "configuration": configuration,
            "configuration_digest": digest_object(configuration),
            "market_data_used_for_integrity_only": True,
            "signals_computed": False,
            "outcomes_computed": False,
        },
    )
    print(
        json.dumps(
            {
                "status": "PRE_RESULT_LOCKED",
                "lock_digest": lock["canonical_digest"],
                "outcomes_computed": False,
            },
            sort_keys=True,
        )
    )


def require_lock(
    market: MarketData,
    seal: dict[str, Any],
    review: dict[str, Any],
    source_manifest: dict[str, Any],
    preflight: dict[str, Any],
) -> dict[str, Any]:
    lock = read_json(evidence_path("pre_result_lock.json"))
    verify_artifact(lock, "pre_result_lock")
    expected = {
        "artifact": "pre_result_lock",
        "candidate_id": "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1",
        "semantic_digest": seal["semantic_digest"],
        "seal_canonical_digest": seal["canonical_digest"],
        "pre_result_review_digest": review["canonical_digest"],
        "source_manifest_digest": source_manifest["canonical_digest"],
        "preflight_digest": preflight["canonical_digest"],
        "source_identity": market.source_identity,
        "source_binding_digest": market.source_binding_digest,
        "market_data_used_for_integrity_only": True,
        "signals_computed": False,
        "outcomes_computed": False,
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise SourceContractError(f"LOCK_CURRENT_BINDING_CHANGED:{key}")
    configuration = lock.get("configuration")
    if not isinstance(configuration, dict):
        raise StudyError("LOCK_CONFIGURATION_INVALID")
    if configuration != frozen_configuration(seal):
        raise StudyError("LOCK_CONFIGURATION_CHANGED")
    if lock.get("configuration_digest") != digest_object(configuration):
        raise StudyError("LOCK_CONFIGURATION_DIGEST_CHANGED")
    return lock


@dataclass(frozen=True)
class Action:
    instant: datetime
    signal_month: str
    monthly_close: Decimal
    sma10: Decimal
    previous_target: int
    target: int
    changed: bool


def metric_text(value: Decimal) -> str:
    if not value.is_finite():
        raise StudyError("METRIC_NONFINITE")
    with localcontext() as context:
        context.prec = 80
        quantized = value.quantize(
            REPORTING_QUANTUM,
            rounding=ROUND_HALF_EVEN,
        )
    if quantized == ZERO:
        quantized = ZERO.quantize(REPORTING_QUANTUM)
    return format(quantized, "f")


def metric_value(value: str) -> Decimal:
    result = Decimal(value)
    if not result.is_finite():
        raise StudyError(f"REPORTED_METRIC_NONFINITE:{value}")
    return result


def iso_z(value: datetime) -> str:
    if value.tzinfo != UTC:
        raise StudyError("NON_UTC_DATETIME")
    return value.isoformat().replace("+00:00", "Z")


def replay_iso_z(value: datetime) -> str:
    if value.utcoffset() != timedelta(0):
        raise StudyError("REPLAY_NON_UTC_DATETIME")
    rendered = value.isoformat()
    if not rendered.endswith("+00:00"):
        raise StudyError("REPLAY_UTC_OFFSET_FORMAT_INVALID")
    return rendered[:-6] + "Z"


def replay_add_months(month: str, offset: int) -> str:
    parts = month.split("-")
    if (
        len(parts) != 2
        or len(parts[0]) != 4
        or len(parts[1]) != 2
        or not all(part.isdecimal() for part in parts)
    ):
        raise StudyError(f"REPLAY_MONTH_KEY_INVALID:{month}")
    year = int(parts[0])
    month_number = int(parts[1])
    if month_number < 1 or month_number > 12:
        raise StudyError(f"REPLAY_MONTH_NUMBER_INVALID:{month}")
    shifted = year * 12 + month_number - 1 + offset
    return f"{shifted // 12:04d}-{shifted % 12 + 1:02d}"


def month_start_sequence(start: datetime, end: datetime) -> tuple[datetime, ...]:
    if (
        start.tzinfo != UTC
        or end.tzinfo != UTC
        or start.day != 1
        or end.day != 1
        or (start.hour, start.minute, start.second, start.microsecond)
        != (0, 1, 0, 0)
        or (end.hour, end.minute, end.second, end.microsecond)
        != (0, 1, 0, 0)
        or start >= end
    ):
        raise StudyError("PERIOD_BOUNDARY_INVALID")
    rows: list[datetime] = []
    current = start
    while current < end:
        rows.append(current)
        next_key = add_months(f"{current.year:04d}-{current.month:02d}", 1)
        current = datetime(
            int(next_key[:4]),
            int(next_key[5:]),
            1,
            0,
            1,
            tzinfo=UTC,
        )
    return tuple(rows)


def monthly_close(market: MarketData, month: str) -> Decimal:
    year = int(month[:4])
    number = int(month[5:])
    last_day = calendar.monthrange(year, number)[1]
    key = date(year, number, last_day)
    try:
        return market.daily[key].close
    except KeyError as error:
        raise SourceContractError(
            f"MONTHLY_CLOSE_MISSING:{month}"
        ) from error


def build_schedule(
    market: MarketData,
    start: datetime,
    end: datetime,
) -> tuple[Action, ...]:
    actions: list[Action] = []
    current_target = 0
    for instant in month_start_sequence(start, end):
        action_month = f"{instant.year:04d}-{instant.month:02d}"
        signal_month = add_months(action_month, -1)
        close_months = [
            add_months(signal_month, offset)
            for offset in range(-9, 1)
        ]
        closes = [monthly_close(market, month) for month in close_months]
        with localcontext() as context:
            context.prec = 80
            sma = sum(closes, ZERO) / TEN
        signal_close = closes[-1]
        target = 1 if signal_close > sma else 0
        changed = target != current_target
        actions.append(
            Action(
                instant=instant,
                signal_month=signal_month,
                monthly_close=signal_close,
                sma10=sma,
                previous_target=current_target,
                target=target,
                changed=changed,
            )
        )
        current_target = target
    return tuple(actions)


def action_payload(actions: Sequence[Action]) -> dict[str, Any]:
    rows = [
        {
            "instant": iso_z(action.instant),
            "signal_month": action.signal_month,
            "monthly_close": metric_text(action.monthly_close),
            "sma10": metric_text(action.sma10),
            "comparison": (
                "GT" if action.monthly_close > action.sma10 else "LE"
            ),
            "previous_target": action.previous_target,
            "target": action.target,
            "target_changed": action.changed,
        }
        for action in actions
    ]
    return {
        "monthly_action_count": len(rows),
        "target_switch_count": sum(
            1 for action in actions if action.changed
        ),
        "ledger": rows,
        "ledger_digest": digest_object(rows),
    }


def replay_monthly_close_value(
    market: MarketData,
    month: str,
) -> Decimal:
    year = int(month[0:4])
    month_number = int(month[5:7])
    next_month = replay_add_months(month, 1)
    next_first = date(
        int(next_month[0:4]),
        int(next_month[5:7]),
        1,
    )
    final_day = next_first - timedelta(days=1)
    if final_day.year != year or final_day.month != month_number:
        raise StudyError(f"REPLAY_MONTH_END_INVALID:{month}")
    bar = market.daily.get(final_day)
    if bar is None or bar.day != final_day:
        raise SourceContractError(
            f"REPLAY_MONTHLY_CLOSE_MISSING:{month}"
        )
    return bar.close


def replay_build_schedule(
    market: MarketData,
    start: datetime,
    end: datetime,
) -> tuple[Action, ...]:
    if (
        start.tzinfo != UTC
        or end.tzinfo != UTC
        or (start.day, start.hour, start.minute, start.second)
        != (1, 0, 1, 0)
        or (end.day, end.hour, end.minute, end.second)
        != (1, 0, 1, 0)
        or start.microsecond != 0
        or end.microsecond != 0
        or start >= end
    ):
        raise StudyError("REPLAY_PERIOD_BOUNDARY_INVALID")
    current = start
    prior_target = 0
    ledger: list[Action] = []
    while current < end:
        action_month = f"{current.year:04d}-{current.month:02d}"
        signal_month = replay_add_months(action_month, -1)
        lookback_months = tuple(
            replay_add_months(signal_month, -lag)
            for lag in range(9, -1, -1)
        )
        lookback_closes = tuple(
            replay_monthly_close_value(market, key)
            for key in lookback_months
        )
        rolling_sum = ZERO
        with localcontext() as context:
            context.prec = 80
            for value in lookback_closes:
                rolling_sum += value
            average = rolling_sum / Decimal(len(lookback_closes))
        observed_close = lookback_closes[-1]
        next_target = int(observed_close > average)
        ledger.append(
            Action(
                instant=current,
                signal_month=signal_month,
                monthly_close=observed_close,
                sma10=average,
                previous_target=prior_target,
                target=next_target,
                changed=next_target != prior_target,
            )
        )
        prior_target = next_target
        next_key = replay_add_months(action_month, 1)
        current = datetime(
            int(next_key[0:4]),
            int(next_key[5:7]),
            1,
            0,
            1,
            tzinfo=UTC,
        )
    return tuple(ledger)


def replay_action_payload(actions: Sequence[Action]) -> dict[str, Any]:
    replay_rows: list[dict[str, Any]] = []
    switch_count = 0
    for action in actions:
        if action.changed:
            switch_count += 1
        replay_rows.append(
            {
                "instant": replay_iso_z(action.instant),
                "signal_month": action.signal_month,
                "monthly_close": metric_text(action.monthly_close),
                "sma10": metric_text(action.sma10),
                "comparison": (
                    "GT"
                    if action.monthly_close > action.sma10
                    else "LE"
                ),
                "previous_target": action.previous_target,
                "target": action.target,
                "target_changed": action.changed,
            }
        )
    return {
        "monthly_action_count": len(replay_rows),
        "target_switch_count": switch_count,
        "ledger": replay_rows,
        "ledger_digest": digest_object(replay_rows),
    }


def period_days(start: datetime, end: datetime) -> tuple[date, ...]:
    rows: list[date] = []
    current = start.date()
    while current < end.date():
        rows.append(current)
        current += timedelta(days=1)
    return tuple(rows)


def maximum_drawdown(path: Sequence[Decimal]) -> Decimal:
    if not path:
        raise StudyError("EMPTY_EQUITY_PATH")
    peak = path[0]
    if peak <= ZERO:
        raise StudyError("NONPOSITIVE_EQUITY_PATH")
    worst = ZERO
    with localcontext() as context:
        context.prec = 80
        for value in path:
            if value <= ZERO or not value.is_finite():
                raise StudyError("NONPOSITIVE_OR_NONFINITE_EQUITY")
            if value > peak:
                peak = value
            drawdown = value / peak - ONE
            if drawdown < worst:
                worst = drawdown
    return worst


def normalized_path_digest(path: Sequence[Decimal]) -> str:
    return digest_object([metric_text(value) for value in path])


def action_map(actions: Sequence[Action]) -> dict[datetime, Action]:
    result = {action.instant: action for action in actions}
    if len(result) != len(actions):
        raise StudyError("ACTION_INSTANT_DUPLICATE")
    return result


def execution_price(market: MarketData, instant: datetime) -> Decimal:
    try:
        return market.execution_open[instant]
    except KeyError as error:
        raise SourceContractError(
            f"EXECUTION_PRICE_MISSING:{iso_z(instant)}"
        ) from error


def split_first_day_risk(
    market: MarketData,
    instant: datetime,
) -> FirstDayRisk:
    try:
        risk = market.first_day_risk[instant]
    except KeyError as error:
        raise SourceContractError(
            f"FIRST_DAY_RISK_MISSING:{iso_z(instant)}"
        ) from error
    if risk.instant != instant:
        raise SourceContractError(
            f"FIRST_DAY_RISK_KEY_MISMATCH:{iso_z(instant)}"
        )
    return risk


def simulate_strategy_primary(
    market: MarketData,
    actions: Sequence[Action],
    start: datetime,
    end: datetime,
    cost: Decimal,
) -> dict[str, Any]:
    by_instant = action_map(actions)
    cash = ONE
    quantity = ZERO
    target = 0
    path: list[Decimal] = [ONE]
    charged_actions: list[str] = []
    with localcontext() as context:
        context.prec = 80
        for day in period_days(start, end):
            if day.day == 1:
                instant = datetime(
                    day.year,
                    day.month,
                    1,
                    0,
                    1,
                    tzinfo=UTC,
                )
                action = by_instant.get(instant)
                if action is None:
                    raise StudyError(
                        f"MONTHLY_ACTION_MISSING:{iso_z(instant)}"
                    )
                if action.previous_target != target:
                    raise StudyError(
                        f"ACTION_STATE_MISMATCH:{iso_z(instant)}"
                    )
                risk = split_first_day_risk(market, instant)
                if target == 1:
                    path.append(quantity * risk.minute0_low)
                price = execution_price(market, instant)
                pre_action = cash if target == 0 else quantity * price
                path.append(pre_action)
                if action.target != target:
                    charged_actions.append(iso_z(instant))
                    if target == 0 and action.target == 1:
                        quantity = cash * (ONE - cost) / price
                        cash = ZERO
                    elif target == 1 and action.target == 0:
                        cash = quantity * price * (ONE - cost)
                        quantity = ZERO
                    else:
                        raise StudyError("TARGET_TRANSITION_INVALID")
                    target = action.target
                    path.append(cash if target == 0 else quantity * price)
            bar = market.daily.get(day)
            if bar is None:
                raise SourceContractError(
                    f"DAILY_BAR_MISSING:{day.isoformat()}"
                )
            if target == 1:
                path.append(
                    quantity
                    * (
                        risk.post_action_low
                        if day.day == 1
                        else bar.low
                    )
                )
                path.append(quantity * bar.close)
            else:
                path.extend((cash, cash))
        terminal_risk = split_first_day_risk(market, end)
        if target == 1:
            path.append(quantity * terminal_risk.minute0_low)
        terminal_price = execution_price(market, end)
        terminal_pre = cash if target == 0 else quantity * terminal_price
        path.append(terminal_pre)
        if target == 1:
            charged_actions.append(iso_z(end))
            cash = quantity * terminal_price * (ONE - cost)
            quantity = ZERO
            target = 0
            path.append(cash)
        terminal = cash
    return {
        "terminal_wealth": metric_text(terminal),
        "maximum_drawdown": metric_text(maximum_drawdown(path)),
        "charged_action_times": charged_actions,
        "charged_action_times_digest": digest_object(charged_actions),
        "equity_path_point_count": len(path),
        "equity_path_digest": normalized_path_digest(path),
    }


def simulate_benchmark_primary(
    market: MarketData,
    start: datetime,
    end: datetime,
    cost: Decimal,
) -> dict[str, Any]:
    start_price = execution_price(market, start)
    with localcontext() as context:
        context.prec = 80
        quantity = (ONE - cost) / start_price
        path: list[Decimal] = [ONE, quantity * start_price]
        for day in period_days(start, end):
            bar = market.daily.get(day)
            if bar is None:
                raise SourceContractError(
                    f"DAILY_BAR_MISSING:{day.isoformat()}"
                )
            if day == start.date():
                day_low = split_first_day_risk(
                    market,
                    start,
                ).post_action_low
            else:
                day_low = bar.low
            path.append(quantity * day_low)
            path.append(quantity * bar.close)
        terminal_risk = split_first_day_risk(market, end)
        path.append(quantity * terminal_risk.minute0_low)
        terminal_price = execution_price(market, end)
        terminal_pre = quantity * terminal_price
        path.append(terminal_pre)
        terminal = terminal_pre * (ONE - cost)
        path.append(terminal)
    charged = [iso_z(start), iso_z(end)]
    return {
        "terminal_wealth": metric_text(terminal),
        "maximum_drawdown": metric_text(maximum_drawdown(path)),
        "charged_action_times": charged,
        "charged_action_times_digest": digest_object(charged),
        "equity_path_point_count": len(path),
        "equity_path_digest": normalized_path_digest(path),
    }


def replay_period_days(
    start: datetime,
    end: datetime,
) -> tuple[date, ...]:
    current_day = start.date()
    final_day = end.date()
    if current_day >= final_day:
        raise StudyError("REPLAY_EMPTY_OR_REVERSED_PERIOD")
    replay_days: list[date] = []
    while current_day != final_day:
        replay_days.append(current_day)
        current_day = current_day + timedelta(days=1)
        if current_day > final_day:
            raise StudyError("REPLAY_PERIOD_DAY_OVERFLOW")
    return tuple(replay_days)


def replay_action_map(
    actions: Sequence[Action],
) -> dict[datetime, Action]:
    mapped: dict[datetime, Action] = {}
    for action in actions:
        if action.instant in mapped:
            raise StudyError(
                "REPLAY_ACTION_INSTANT_DUPLICATE:"
                f"{replay_iso_z(action.instant)}"
            )
        mapped[action.instant] = action
    return mapped


def replay_execution_price(
    market: MarketData,
    instant: datetime,
) -> Decimal:
    if instant not in market.execution_open:
        raise SourceContractError(
            f"REPLAY_EXECUTION_PRICE_MISSING:{replay_iso_z(instant)}"
        )
    price = market.execution_open[instant]
    if price <= ZERO or not price.is_finite():
        raise SourceContractError(
            f"REPLAY_EXECUTION_PRICE_INVALID:{replay_iso_z(instant)}"
        )
    return price


def replay_split_first_day_risk(
    market: MarketData,
    instant: datetime,
) -> FirstDayRisk:
    if instant not in market.first_day_risk:
        raise SourceContractError(
            f"REPLAY_FIRST_DAY_RISK_MISSING:{replay_iso_z(instant)}"
        )
    replay_risk = market.first_day_risk[instant]
    if replay_risk.instant != instant:
        raise SourceContractError(
            "REPLAY_FIRST_DAY_RISK_KEY_MISMATCH:"
            f"{replay_iso_z(instant)}"
        )
    if (
        replay_risk.minute0_low <= ZERO
        or replay_risk.post_action_low <= ZERO
        or not replay_risk.minute0_low.is_finite()
        or not replay_risk.post_action_low.is_finite()
    ):
        raise SourceContractError(
            f"REPLAY_FIRST_DAY_RISK_INVALID:{replay_iso_z(instant)}"
        )
    return replay_risk


def replay_maximum_drawdown(path: Sequence[Decimal]) -> Decimal:
    if len(path) == 0:
        raise StudyError("REPLAY_EMPTY_EQUITY_PATH")
    high_water: Decimal | None = None
    lowest_ratio_loss = ZERO
    with localcontext() as context:
        context.prec = 80
        for observation in path:
            if observation <= ZERO or not observation.is_finite():
                raise StudyError(
                    "REPLAY_NONPOSITIVE_OR_NONFINITE_EQUITY"
                )
            if high_water is None or observation > high_water:
                high_water = observation
            ratio_loss = observation / high_water - ONE
            if ratio_loss < lowest_ratio_loss:
                lowest_ratio_loss = ratio_loss
    return lowest_ratio_loss


def replay_normalized_path_digest(path: Sequence[Decimal]) -> str:
    replay_points: list[str] = []
    for observation in path:
        replay_points.append(metric_text(observation))
    return digest_object(replay_points)


def simulate_strategy_replay(
    market: MarketData,
    actions: Sequence[Action],
    start: datetime,
    end: datetime,
    cost: Decimal,
) -> dict[str, Any]:
    by_instant = replay_action_map(actions)
    wealth = ONE
    target = 0
    mark_price: Decimal | None = None
    path: list[Decimal] = [ONE]
    charged_actions: list[str] = []
    with localcontext() as context:
        context.prec = 80
        for day in replay_period_days(start, end):
            if day.day == 1:
                instant = datetime(
                    day.year,
                    day.month,
                    1,
                    0,
                    1,
                    tzinfo=UTC,
                )
                action = by_instant.get(instant)
                if action is None or action.previous_target != target:
                    raise StudyError(
                        "REPLAY_ACTION_STATE_INVALID:"
                        f"{replay_iso_z(instant)}"
                    )
                risk = replay_split_first_day_risk(market, instant)
                if target == 1:
                    if mark_price is None:
                        raise StudyError(
                            "REPLAY_PREACTION_MARK_PRICE_MISSING"
                        )
                    path.append(
                        wealth * risk.minute0_low / mark_price
                    )
                price = replay_execution_price(market, instant)
                if target == 1:
                    if mark_price is None:
                        raise StudyError("REPLAY_MARK_PRICE_MISSING")
                    wealth = wealth * price / mark_price
                    mark_price = price
                path.append(wealth)
                if action.target != target:
                    charged_actions.append(replay_iso_z(instant))
                    wealth *= ONE - cost
                    target = action.target
                    mark_price = price if target == 1 else None
                    path.append(wealth)
            bar = market.daily.get(day)
            if bar is None:
                raise SourceContractError(
                    f"REPLAY_DAILY_BAR_MISSING:{day.isoformat()}"
                )
            if target == 1:
                if mark_price is None:
                    raise StudyError("REPLAY_DAILY_MARK_PRICE_MISSING")
                day_low = (
                    risk.post_action_low
                    if day.day == 1
                    else bar.low
                )
                path.append(wealth * day_low / mark_price)
                wealth = wealth * bar.close / mark_price
                mark_price = bar.close
                path.append(wealth)
            else:
                path.extend((wealth, wealth))
        terminal_risk = replay_split_first_day_risk(market, end)
        if target == 1:
            if mark_price is None:
                raise StudyError(
                    "REPLAY_TERMINAL_PREACTION_MARK_PRICE_MISSING"
                )
            path.append(
                wealth * terminal_risk.minute0_low / mark_price
            )
        terminal_price = replay_execution_price(market, end)
        if target == 1:
            if mark_price is None:
                raise StudyError("REPLAY_TERMINAL_MARK_PRICE_MISSING")
            wealth = wealth * terminal_price / mark_price
            mark_price = terminal_price
        path.append(wealth)
        if target == 1:
            charged_actions.append(replay_iso_z(end))
            wealth *= ONE - cost
            target = 0
            mark_price = None
            path.append(wealth)
    return {
        "terminal_wealth": metric_text(wealth),
        "maximum_drawdown": metric_text(replay_maximum_drawdown(path)),
        "charged_action_times": charged_actions,
        "charged_action_times_digest": digest_object(charged_actions),
        "equity_path_point_count": len(path),
        "equity_path_digest": replay_normalized_path_digest(path),
    }


def simulate_benchmark_replay(
    market: MarketData,
    start: datetime,
    end: datetime,
    cost: Decimal,
) -> dict[str, Any]:
    wealth = ONE
    start_price = replay_execution_price(market, start)
    mark_price = start_price
    with localcontext() as context:
        context.prec = 80
        wealth *= ONE - cost
        path: list[Decimal] = [ONE, wealth]
        for day in replay_period_days(start, end):
            bar = market.daily.get(day)
            if bar is None:
                raise SourceContractError(
                    f"REPLAY_BH_DAILY_BAR_MISSING:{day.isoformat()}"
                )
            if day == start.date():
                day_low = replay_split_first_day_risk(
                    market,
                    start,
                ).post_action_low
            else:
                day_low = bar.low
            path.append(wealth * day_low / mark_price)
            wealth = wealth * bar.close / mark_price
            mark_price = bar.close
            path.append(wealth)
        terminal_risk = replay_split_first_day_risk(market, end)
        path.append(wealth * terminal_risk.minute0_low / mark_price)
        terminal_price = replay_execution_price(market, end)
        wealth = wealth * terminal_price / mark_price
        path.append(wealth)
        wealth *= ONE - cost
        path.append(wealth)
    charged = [replay_iso_z(start), replay_iso_z(end)]
    return {
        "terminal_wealth": metric_text(wealth),
        "maximum_drawdown": metric_text(replay_maximum_drawdown(path)),
        "charged_action_times": charged,
        "charged_action_times_digest": digest_object(charged),
        "equity_path_point_count": len(path),
        "equity_path_digest": replay_normalized_path_digest(path),
    }


def scenario_result(
    strategy: dict[str, Any],
    benchmark: dict[str, Any],
) -> dict[str, Any]:
    strategy_terminal = metric_value(strategy["terminal_wealth"])
    benchmark_terminal = metric_value(benchmark["terminal_wealth"])
    if strategy_terminal <= ZERO or benchmark_terminal <= ZERO:
        raise StudyError("NONPOSITIVE_TERMINAL_WEALTH")
    with localcontext() as context:
        context.prec = 80
        relative = strategy_terminal / benchmark_terminal - ONE
    return {
        "strategy_terminal_wealth": strategy["terminal_wealth"],
        "benchmark_terminal_wealth": benchmark["terminal_wealth"],
        "relative_to_benchmark": metric_text(relative),
        "strategy_maximum_drawdown": strategy["maximum_drawdown"],
        "benchmark_maximum_drawdown": benchmark["maximum_drawdown"],
        "strategy_charged_action_times": strategy["charged_action_times"],
        "strategy_charged_action_times_digest": (
            strategy["charged_action_times_digest"]
        ),
        "benchmark_charged_action_times": benchmark[
            "charged_action_times"
        ],
        "strategy_equity_path_point_count": (
            strategy["equity_path_point_count"]
        ),
        "benchmark_equity_path_point_count": (
            benchmark["equity_path_point_count"]
        ),
        "strategy_equity_path_digest": strategy["equity_path_digest"],
        "benchmark_equity_path_digest": benchmark["equity_path_digest"],
    }


def evaluate_economic_gates(
    results: dict[str, dict[str, dict[str, Any]]],
) -> dict[str, bool]:
    full_base = results["full"]["base"]
    full_stress = results["full"]["stress"]
    context_relative = [
        metric_value(results[name]["stress"]["relative_to_benchmark"])
        for name in ("context_1", "context_2", "context_3")
    ]
    action_times_equal = all(
        results[period]["base"]["strategy_charged_action_times"]
        == results[period]["stress"]["strategy_charged_action_times"]
        for period in PERIODS
    )
    return {
        "full_base_terminal_strictly_above_bh": (
            metric_value(full_base["strategy_terminal_wealth"])
            > metric_value(full_base["benchmark_terminal_wealth"])
        ),
        "full_stress_terminal_strictly_above_bh": (
            metric_value(full_stress["strategy_terminal_wealth"])
            > metric_value(full_stress["benchmark_terminal_wealth"])
        ),
        "full_stress_relative_at_least_10pct": (
            metric_value(full_stress["relative_to_benchmark"])
            >= Decimal("0.10")
        ),
        "full_base_mdd_not_worse_than_bh": (
            metric_value(full_base["strategy_maximum_drawdown"])
            >= metric_value(full_base["benchmark_maximum_drawdown"])
        ),
        "full_stress_mdd_not_worse_than_bh": (
            metric_value(full_stress["strategy_maximum_drawdown"])
            >= metric_value(full_stress["benchmark_maximum_drawdown"])
        ),
        "at_least_two_context_stress_relatives_strictly_positive": (
            sum(value > ZERO for value in context_relative) >= 2
        ),
        "worst_context_stress_relative_at_least_minus_10pct": (
            min(context_relative) >= Decimal("-0.10")
        ),
        "base_stress_action_times_identical_all_periods": (
            action_times_equal
        ),
    }


def calculate_primary_core(market: MarketData) -> dict[str, Any]:
    schedules = {
        name: build_schedule(market, start, end)
        for name, (start, end) in PERIODS.items()
    }
    schedule_payloads = {
        name: action_payload(actions)
        for name, actions in schedules.items()
    }
    thresholds = {
        "full": 4,
        "context_1": 1,
        "context_2": 1,
        "context_3": 1,
    }
    sufficiency_checks = {
        name: schedule_payloads[name]["target_switch_count"] >= minimum
        for name, minimum in thresholds.items()
    }
    sufficiency = {
        "thresholds": thresholds,
        "observed_target_switches": {
            name: payload["target_switch_count"]
            for name, payload in schedule_payloads.items()
        },
        "checks": sufficiency_checks,
        "all_pass": all(sufficiency_checks.values()),
    }
    base = {
        "candidate_id": "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1",
        "source_identity": market.source_identity,
        "source_binding_digest": market.source_binding_digest,
        "schedule": schedule_payloads,
        "sample_sufficiency": sufficiency,
        "market_data_used": True,
        "signals_and_target_ledger_computed": True,
        "outcomes_revealed": True,
    }
    if not sufficiency["all_pass"]:
        return {
            **base,
            "economic_metrics_computed": False,
            "economic_results": None,
            "economic_gates": None,
            "conclusion": "INSUFFICIENT_EVIDENCE",
            "claim_limit": (
                "target-switch sufficiency failed before economic "
                "metric calculation"
            ),
        }

    results: dict[str, dict[str, dict[str, Any]]] = {}
    for period_name, (start, end) in PERIODS.items():
        period_result: dict[str, dict[str, Any]] = {}
        for scenario_name, cost in COSTS.items():
            strategy = simulate_strategy_primary(
                market,
                schedules[period_name],
                start,
                end,
                cost,
            )
            benchmark = simulate_benchmark_primary(
                market,
                start,
                end,
                cost,
            )
            period_result[scenario_name] = scenario_result(
                strategy,
                benchmark,
            )
        results[period_name] = period_result
    gates = evaluate_economic_gates(results)
    all_pass = all(gates.values())
    return {
        **base,
        "economic_metrics_computed": True,
        "economic_results": results,
        "economic_gates": {
            "checks": gates,
            "all_pass": all_pass,
        },
        "conclusion": (
            "SUPPORTS_WITHIN_SCOPE" if all_pass else "DOES_NOT_SUPPORT"
        ),
        "claim_limit": (
            "exposed-history support for separately authorized Demo or "
            "paper forward validation consideration only"
            if all_pass
            else "the frozen candidate failed at least one preregistered gate"
        ),
    }


def replay_scenario_result(
    strategy: dict[str, Any],
    benchmark: dict[str, Any],
) -> dict[str, Any]:
    replay_strategy_terminal = metric_value(strategy["terminal_wealth"])
    replay_benchmark_terminal = metric_value(benchmark["terminal_wealth"])
    if (
        replay_strategy_terminal <= ZERO
        or replay_benchmark_terminal <= ZERO
    ):
        raise StudyError("REPLAY_NONPOSITIVE_TERMINAL_WEALTH")
    with localcontext() as context:
        context.prec = 80
        replay_relative = (
            replay_strategy_terminal / replay_benchmark_terminal - ONE
        )
    replay_result: dict[str, Any] = {}
    replay_result["strategy_terminal_wealth"] = strategy[
        "terminal_wealth"
    ]
    replay_result["benchmark_terminal_wealth"] = benchmark[
        "terminal_wealth"
    ]
    replay_result["relative_to_benchmark"] = metric_text(
        replay_relative
    )
    replay_result["strategy_maximum_drawdown"] = strategy[
        "maximum_drawdown"
    ]
    replay_result["benchmark_maximum_drawdown"] = benchmark[
        "maximum_drawdown"
    ]
    replay_result["strategy_charged_action_times"] = strategy[
        "charged_action_times"
    ]
    replay_result["strategy_charged_action_times_digest"] = strategy[
        "charged_action_times_digest"
    ]
    replay_result["benchmark_charged_action_times"] = benchmark[
        "charged_action_times"
    ]
    replay_result["strategy_equity_path_point_count"] = strategy[
        "equity_path_point_count"
    ]
    replay_result["benchmark_equity_path_point_count"] = benchmark[
        "equity_path_point_count"
    ]
    replay_result["strategy_equity_path_digest"] = strategy[
        "equity_path_digest"
    ]
    replay_result["benchmark_equity_path_digest"] = benchmark[
        "equity_path_digest"
    ]
    return replay_result


def replay_economic_gates(
    results: dict[str, dict[str, dict[str, Any]]],
) -> dict[str, bool]:
    replay_full_base = results["full"]["base"]
    replay_full_stress = results["full"]["stress"]
    replay_context_relatives: list[Decimal] = []
    for context_name in ("context_1", "context_2", "context_3"):
        replay_context_relatives.append(
            metric_value(
                results[context_name]["stress"][
                    "relative_to_benchmark"
                ]
            )
        )
    replay_action_times_equal = True
    for period_name in PERIODS:
        if (
            results[period_name]["base"][
                "strategy_charged_action_times"
            ]
            != results[period_name]["stress"][
                "strategy_charged_action_times"
            ]
        ):
            replay_action_times_equal = False
    positive_context_count = 0
    for relative in replay_context_relatives:
        if relative > ZERO:
            positive_context_count += 1
    return {
        "full_base_terminal_strictly_above_bh": (
            metric_value(
                replay_full_base["strategy_terminal_wealth"]
            )
            > metric_value(
                replay_full_base["benchmark_terminal_wealth"]
            )
        ),
        "full_stress_terminal_strictly_above_bh": (
            metric_value(
                replay_full_stress["strategy_terminal_wealth"]
            )
            > metric_value(
                replay_full_stress["benchmark_terminal_wealth"]
            )
        ),
        "full_stress_relative_at_least_10pct": (
            metric_value(
                replay_full_stress["relative_to_benchmark"]
            )
            >= Decimal("0.10")
        ),
        "full_base_mdd_not_worse_than_bh": (
            metric_value(
                replay_full_base["strategy_maximum_drawdown"]
            )
            >= metric_value(
                replay_full_base["benchmark_maximum_drawdown"]
            )
        ),
        "full_stress_mdd_not_worse_than_bh": (
            metric_value(
                replay_full_stress["strategy_maximum_drawdown"]
            )
            >= metric_value(
                replay_full_stress["benchmark_maximum_drawdown"]
            )
        ),
        "at_least_two_context_stress_relatives_strictly_positive": (
            positive_context_count >= 2
        ),
        "worst_context_stress_relative_at_least_minus_10pct": (
            min(replay_context_relatives) >= Decimal("-0.10")
        ),
        "base_stress_action_times_identical_all_periods": (
            replay_action_times_equal
        ),
    }


def calculate_replay_core(market: MarketData) -> dict[str, Any]:
    replay_schedules = {
        name: replay_build_schedule(market, start, end)
        for name, (start, end) in PERIODS.items()
    }
    replay_schedule_payloads = {
        name: replay_action_payload(actions)
        for name, actions in replay_schedules.items()
    }
    replay_thresholds = {
        "full": 4,
        "context_1": 1,
        "context_2": 1,
        "context_3": 1,
    }
    replay_sufficiency_checks: dict[str, bool] = {}
    for period_name, minimum in replay_thresholds.items():
        replay_sufficiency_checks[period_name] = (
            replay_schedule_payloads[period_name][
                "target_switch_count"
            ]
            >= minimum
        )
    replay_observed_switches: dict[str, int] = {}
    for period_name, payload in replay_schedule_payloads.items():
        replay_observed_switches[period_name] = payload[
            "target_switch_count"
        ]
    replay_sufficiency = {
        "thresholds": replay_thresholds,
        "observed_target_switches": replay_observed_switches,
        "checks": replay_sufficiency_checks,
        "all_pass": all(replay_sufficiency_checks.values()),
    }
    replay_base = {
        "candidate_id": "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1",
        "source_identity": market.source_identity,
        "source_binding_digest": market.source_binding_digest,
        "schedule": replay_schedule_payloads,
        "sample_sufficiency": replay_sufficiency,
        "market_data_used": True,
        "signals_and_target_ledger_computed": True,
        "outcomes_revealed": True,
    }
    if not replay_sufficiency["all_pass"]:
        return {
            **replay_base,
            "economic_metrics_computed": False,
            "economic_results": None,
            "economic_gates": None,
            "conclusion": "INSUFFICIENT_EVIDENCE",
            "claim_limit": (
                "target-switch sufficiency failed before economic "
                "metric calculation"
            ),
        }

    replay_results: dict[str, dict[str, dict[str, Any]]] = {}
    for period_name, (start, end) in PERIODS.items():
        replay_period_result: dict[str, dict[str, Any]] = {}
        for scenario_name, cost in COSTS.items():
            replay_strategy = simulate_strategy_replay(
                market,
                replay_schedules[period_name],
                start,
                end,
                cost,
            )
            replay_benchmark = simulate_benchmark_replay(
                market,
                start,
                end,
                cost,
            )
            replay_period_result[scenario_name] = (
                replay_scenario_result(
                    replay_strategy,
                    replay_benchmark,
                )
            )
        replay_results[period_name] = replay_period_result
    replay_gate_checks = replay_economic_gates(replay_results)
    replay_all_gates_pass = all(replay_gate_checks.values())
    return {
        **replay_base,
        "economic_metrics_computed": True,
        "economic_results": replay_results,
        "economic_gates": {
            "checks": replay_gate_checks,
            "all_pass": replay_all_gates_pass,
        },
        "conclusion": (
            "SUPPORTS_WITHIN_SCOPE"
            if replay_all_gates_pass
            else "DOES_NOT_SUPPORT"
        ),
        "claim_limit": (
            "exposed-history support for separately authorized Demo or "
            "paper forward validation consideration only"
            if replay_all_gates_pass
            else "the frozen candidate failed at least one preregistered gate"
        ),
    }


def command_analyze(args: argparse.Namespace) -> None:
    if evidence_path("analysis.json").exists():
        raise SequenceError("ANALYSIS_ALREADY_EXISTS")
    if evidence_path("replay.json").exists() or evidence_path(
        "qualification.json"
    ).exists():
        raise SequenceError("LATER_EVIDENCE_EXISTS_BEFORE_ANALYSIS")
    source_root = external_data_root(args.data_root, must_exist=True)
    seal, review = verify_pre_result_review()
    market = scan_source(source_root)
    source_manifest, preflight = require_preflight(market, seal, review)
    lock = require_lock(
        market,
        seal,
        review,
        source_manifest,
        preflight,
    )
    core = calculate_primary_core(market)
    artifact = atomic_write_json(
        evidence_path("analysis.json"),
        {
            "artifact": "analysis",
            "created_at_utc": utc_now(),
            "semantic_digest": seal["semantic_digest"],
            "seal_canonical_digest": seal["canonical_digest"],
            "pre_result_review_digest": review["canonical_digest"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "pre_result_lock_digest": lock["canonical_digest"],
            "source_identity": market.source_identity,
            "source_binding_digest": market.source_binding_digest,
            "calculation_path": "quantity_and_cash_primary",
            "core": core,
            "core_digest": digest_object(core),
            "market_data_used": True,
            "outcomes_revealed": True,
        },
    )
    print(
        json.dumps(
            {
                "status": "ANALYZED",
                "conclusion": core["conclusion"],
                "core_digest": artifact["core_digest"],
                "analysis_digest": artifact["canonical_digest"],
            },
            sort_keys=True,
        )
    )


def require_analysis(
    market: MarketData,
    seal: dict[str, Any],
    review: dict[str, Any],
    source_manifest: dict[str, Any],
    lock: dict[str, Any],
) -> dict[str, Any]:
    analysis = read_json(evidence_path("analysis.json"))
    verify_artifact(analysis, "analysis")
    expected = {
        "artifact": "analysis",
        "semantic_digest": seal["semantic_digest"],
        "seal_canonical_digest": seal["canonical_digest"],
        "pre_result_review_digest": review["canonical_digest"],
        "source_manifest_digest": source_manifest["canonical_digest"],
        "pre_result_lock_digest": lock["canonical_digest"],
        "source_identity": market.source_identity,
        "source_binding_digest": market.source_binding_digest,
        "calculation_path": "quantity_and_cash_primary",
        "market_data_used": True,
        "outcomes_revealed": True,
    }
    for key, value in expected.items():
        if analysis.get(key) != value:
            raise StudyError(f"ANALYSIS_CURRENT_BINDING_CHANGED:{key}")
    core = analysis.get("core")
    if not isinstance(core, dict):
        raise StudyError("ANALYSIS_CORE_INVALID")
    if analysis.get("core_digest") != digest_object(core):
        raise StudyError("ANALYSIS_CORE_DIGEST_CHANGED")
    return analysis


def command_replay(args: argparse.Namespace) -> None:
    if evidence_path("replay.json").exists():
        raise SequenceError("REPLAY_ALREADY_EXISTS")
    if evidence_path("qualification.json").exists():
        raise SequenceError("QUALIFICATION_EXISTS_BEFORE_REPLAY")
    source_root = external_data_root(args.data_root, must_exist=True)
    seal, review = verify_pre_result_review()
    market = replay_scan_source(source_root)
    source_manifest, preflight = require_preflight(market, seal, review)
    lock = require_lock(
        market,
        seal,
        review,
        source_manifest,
        preflight,
    )
    analysis = require_analysis(
        market,
        seal,
        review,
        source_manifest,
        lock,
    )
    replay_core = calculate_replay_core(market)
    replay_digest = digest_object(replay_core)
    match = replay_digest == analysis["core_digest"]
    artifact = atomic_write_json(
        evidence_path("replay.json"),
        {
            "artifact": "replay",
            "created_at_utc": utc_now(),
            "semantic_digest": seal["semantic_digest"],
            "seal_canonical_digest": seal["canonical_digest"],
            "pre_result_review_digest": review["canonical_digest"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "pre_result_lock_digest": lock["canonical_digest"],
            "analysis_digest": analysis["canonical_digest"],
            "analysis_core_digest": analysis["core_digest"],
            "calculation_path": (
                "independent_raw_parser_signal_ledger_and_wealth_ratio"
            ),
            "source_binding_digest": market.source_binding_digest,
            "recomputed_core_digest": replay_digest,
            "exact_match": match,
            "recomputed_core": replay_core,
            "market_data_used": True,
            "outcomes_revealed": True,
        },
    )
    print(
        json.dumps(
            {
                "status": "REPLAYED",
                "exact_match": match,
                "replay_digest": artifact["canonical_digest"],
                "recomputed_core_digest": replay_digest,
            },
            sort_keys=True,
        )
    )


def require_replay(
    analysis: dict[str, Any],
    seal: dict[str, Any],
    review: dict[str, Any],
    source_manifest: dict[str, Any],
    lock: dict[str, Any],
) -> dict[str, Any]:
    replay = read_json(evidence_path("replay.json"))
    verify_artifact(replay, "replay")
    expected = {
        "artifact": "replay",
        "semantic_digest": seal["semantic_digest"],
        "seal_canonical_digest": seal["canonical_digest"],
        "pre_result_review_digest": review["canonical_digest"],
        "source_manifest_digest": source_manifest["canonical_digest"],
        "pre_result_lock_digest": lock["canonical_digest"],
        "analysis_digest": analysis["canonical_digest"],
        "analysis_core_digest": analysis["core_digest"],
        "calculation_path": (
            "independent_raw_parser_signal_ledger_and_wealth_ratio"
        ),
        "source_binding_digest": analysis["core"][
            "source_binding_digest"
        ],
        "market_data_used": True,
        "outcomes_revealed": True,
    }
    for key, value in expected.items():
        if replay.get(key) != value:
            raise StudyError(f"REPLAY_CURRENT_BINDING_CHANGED:{key}")
    recomputed = replay.get("recomputed_core")
    if not isinstance(recomputed, dict):
        raise StudyError("REPLAY_CORE_INVALID")
    if replay.get("recomputed_core_digest") != digest_object(recomputed):
        raise StudyError("REPLAY_CORE_DIGEST_CHANGED")
    expected_match = replay["recomputed_core_digest"] == analysis["core_digest"]
    if replay.get("exact_match") is not expected_match:
        raise StudyError("REPLAY_MATCH_FLAG_INVALID")
    return replay


def command_qualify(args: argparse.Namespace) -> None:
    if evidence_path("qualification.json").exists():
        raise SequenceError("QUALIFICATION_ALREADY_EXISTS")
    source_root = external_data_root(args.data_root, must_exist=True)
    seal, review = verify_pre_result_review()
    market = scan_source(source_root)
    source_manifest, preflight = require_preflight(market, seal, review)
    lock = require_lock(
        market,
        seal,
        review,
        source_manifest,
        preflight,
    )
    analysis = require_analysis(
        market,
        seal,
        review,
        source_manifest,
        lock,
    )
    replay = require_replay(
        analysis,
        seal,
        review,
        source_manifest,
        lock,
    )
    independent_market = replay_scan_source(source_root)
    independent_source_match = (
        independent_market.source_identity == market.source_identity
        and independent_market.source_binding_digest
        == market.source_binding_digest
        and independent_market.structural_summary
        == market.structural_summary
    )
    independently_recomputed = calculate_replay_core(
        independent_market
    )
    independent_replay_digest = digest_object(independently_recomputed)
    independent_replay_match = (
        independent_replay_digest == replay["recomputed_core_digest"]
    )
    recomputed_primary = calculate_primary_core(market)
    primary_match = digest_object(recomputed_primary) == analysis["core_digest"]
    replay_match = (
        replay["exact_match"] is True
        and independent_source_match
        and independent_replay_match
    )
    if not primary_match or not replay_match:
        conclusion = "CANNOT_DETERMINE"
        claim_limit = "source-bound recomputation or replay identity failed"
    else:
        conclusion = analysis["core"]["conclusion"]
        claim_limit = analysis["core"]["claim_limit"]
    artifact = atomic_write_json(
        evidence_path("qualification.json"),
        {
            "artifact": "qualification",
            "created_at_utc": utc_now(),
            "semantic_digest": seal["semantic_digest"],
            "seal_canonical_digest": seal["canonical_digest"],
            "pre_result_review_digest": review["canonical_digest"],
            "source_manifest_digest": source_manifest["canonical_digest"],
            "pre_result_lock_digest": lock["canonical_digest"],
            "analysis_digest": analysis["canonical_digest"],
            "replay_digest": replay["canonical_digest"],
            "analysis_core_digest": analysis["core_digest"],
            "qualification_recomputed_core_digest": digest_object(
                recomputed_primary
            ),
            "qualification_independent_replay_core_digest": (
                independent_replay_digest
            ),
            "primary_recompute_match": primary_match,
            "independent_source_match": independent_source_match,
            "independent_replay_recompute_match": (
                independent_replay_match
            ),
            "replay_match": replay_match,
            "sample_sufficiency": analysis["core"]["sample_sufficiency"],
            "economic_gates": analysis["core"]["economic_gates"],
            "conclusion": conclusion,
            "claim_limit": claim_limit,
            "demo_authorized": False,
            "product_effects": "NONE",
            "market_data_used": True,
            "outcomes_revealed": True,
        },
    )
    print(
        json.dumps(
            {
                "status": "QUALIFIED",
                "conclusion": conclusion,
                "qualification_digest": artifact["canonical_digest"],
                "demo_authorized": False,
            },
            sort_keys=True,
        )
    )


def synthetic_market() -> MarketData:
    monthly_values = {
        month: Decimal("100")
        for month in month_range("2020-01", "2020-10")
    }
    monthly_values.update(
        {
            "2020-11": Decimal("200"),
            "2020-12": Decimal("50"),
            "2021-01": Decimal("150"),
        }
    )
    daily: dict[date, DailyBar] = {}
    current = date(2020, 1, 1)
    end = date(2021, 2, 1)
    while current < end:
        key = f"{current.year:04d}-{current.month:02d}"
        close = monthly_values[key]
        daily[current] = DailyBar(
            day=current,
            open=close,
            high=close * Decimal("1.02"),
            low=close * Decimal("0.98"),
            close=close,
        )
        current += timedelta(days=1)
    execution = {
        datetime(2020, 11, 1, 0, 1, tzinfo=UTC): Decimal("100"),
        datetime(2020, 12, 1, 0, 1, tzinfo=UTC): Decimal("100"),
        datetime(2021, 1, 1, 0, 1, tzinfo=UTC): Decimal("120"),
        datetime(2021, 2, 1, 0, 1, tzinfo=UTC): Decimal("90"),
    }
    first_day_risk = {
        instant: FirstDayRisk(
            instant=instant,
            minute0_low=price * Decimal("0.99"),
            post_action_low=price * Decimal("0.98"),
        )
        for instant, price in execution.items()
    }
    return MarketData(
        daily=daily,
        execution_open=execution,
        first_day_risk=first_day_risk,
        source_identity="SYNTHETIC_SOURCE",
        fetch_manifest_digest="SYNTHETIC_MANIFEST",
        source_binding_digest="SYNTHETIC_BINDINGS",
        structural_summary={"synthetic": True},
    )


def synthetic_contract_market(*, alternating: bool) -> MarketData:
    values: dict[str, Decimal] = {}
    for index, month in enumerate(month_range("2017-09", "2026-06")):
        values[month] = (
            Decimal("100" if index % 2 == 0 else "200")
            if alternating
            else Decimal("100")
        )
    daily: dict[date, DailyBar] = {}
    for current in EXPECTED_DAILY_DATES:
        key = f"{current.year:04d}-{current.month:02d}"
        close = values[key]
        daily[current] = DailyBar(
            day=current,
            open=close,
            high=close * Decimal("1.10"),
            low=close * Decimal("0.90"),
            close=close,
        )
    execution = {
        instant: Decimal("150")
        for instant in EXPECTED_EXECUTION_INSTANTS
    }
    first_day_risk = {
        instant: FirstDayRisk(
            instant=instant,
            minute0_low=Decimal("135"),
            post_action_low=Decimal("140"),
        )
        for instant in EXPECTED_EXECUTION_INSTANTS
    }
    label = "ALTERNATING" if alternating else "CONSTANT"
    return MarketData(
        daily=daily,
        execution_open=execution,
        first_day_risk=first_day_risk,
        source_identity=f"SYNTHETIC_{label}_SOURCE",
        fetch_manifest_digest=f"SYNTHETIC_{label}_MANIFEST",
        source_binding_digest=f"SYNTHETIC_{label}_BINDINGS",
        structural_summary={"synthetic": True, "kind": label},
    )


def synthetic_kline_row(
    opened_at: datetime,
    *,
    interval_seconds: int,
    units_per_second: int,
    open_value: str = "100",
    high: str = "110",
    low: str = "90",
    close: str = "105",
) -> list[str]:
    epoch_seconds = int((opened_at - EPOCH).total_seconds())
    opened_raw = epoch_seconds * units_per_second
    closed_raw = opened_raw + interval_seconds * units_per_second - 1
    return [
        str(opened_raw),
        open_value,
        high,
        low,
        close,
        "1",
        str(closed_raw),
        "100",
        "1",
        "0.5",
        "50",
        "0",
    ]


def synthetic_zip_bytes(member: str, rows: Sequence[Sequence[str]]) -> bytes:
    csv_buffer = io.StringIO(newline="")
    writer = csv.writer(csv_buffer, lineterminator="\n")
    writer.writerows(rows)
    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(
        zip_buffer,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as bundle:
        bundle.writestr(member, csv_buffer.getvalue().encode("utf-8"))
    return zip_buffer.getvalue()


def synthetic_split_path_fixture() -> tuple[
    MarketData,
    tuple[Action, ...],
    datetime,
    datetime,
]:
    start = datetime(2020, 1, 1, 0, 1, tzinfo=UTC)
    end = datetime(2020, 2, 1, 0, 1, tzinfo=UTC)
    daily: dict[date, DailyBar] = {}
    current = start.date()
    while current < end.date():
        daily[current] = DailyBar(
            day=current,
            open=Decimal("100"),
            high=Decimal("110"),
            low=Decimal("80"),
            close=Decimal("100"),
        )
        current += timedelta(days=1)
    market = MarketData(
        daily=daily,
        execution_open={
            start: Decimal("100"),
            end: Decimal("100"),
        },
        first_day_risk={
            start: FirstDayRisk(
                instant=start,
                minute0_low=Decimal("1"),
                post_action_low=Decimal("90"),
            ),
            end: FirstDayRisk(
                instant=end,
                minute0_low=Decimal("50"),
                post_action_low=Decimal("90"),
            ),
        },
        source_identity="SYNTHETIC_SPLIT_SOURCE",
        fetch_manifest_digest="SYNTHETIC_SPLIT_MANIFEST",
        source_binding_digest="SYNTHETIC_SPLIT_BINDINGS",
        structural_summary={"synthetic": True, "kind": "SPLIT_PATH"},
    )
    actions = (
        Action(
            instant=start,
            signal_month="2019-12",
            monthly_close=Decimal("101"),
            sma10=Decimal("100"),
            previous_target=0,
            target=1,
            changed=True,
        ),
    )
    return market, actions, start, end


def command_self_check(_: argparse.Namespace) -> None:
    checkpoint = validate_checkpoint()
    if len(EXPECTED_SOURCE_OBJECTS) != 203:
        raise StudyError("SELF_CHECK_ARCHIVE_COUNT_FAILED")
    retained = expected_retained_paths()
    if len(retained) != 406:
        raise StudyError("SELF_CHECK_RETAINED_OBJECT_COUNT_FAILED")
    if sum(
        item["kind"] == "monthly_1d"
        for item in EXPECTED_SOURCE_OBJECTS
    ) != 106:
        raise StudyError("SELF_CHECK_MONTHLY_1D_COUNT_FAILED")
    if sum(
        item["kind"] == "first_day_1m"
        for item in EXPECTED_SOURCE_OBJECTS
    ) != 97:
        raise StudyError("SELF_CHECK_FIRST_DAY_1M_COUNT_FAILED")
    if not issubclass(
        http.client.IncompleteRead,
        RETRYABLE_TRANSPORT_ERRORS,
    ):
        raise StudyError("SELF_CHECK_INCOMPLETE_READ_RETRY_FAILED")
    if not issubclass(ConnectionError, RETRYABLE_TRANSPORT_ERRORS):
        raise StudyError("SELF_CHECK_CONNECTION_ERROR_RETRY_FAILED")
    primary_calculation_names = {
        "parse_epoch",
        "parse_decimal",
        "parse_kline_row",
        "archive_rows",
        "scan_source",
        "add_months",
        "iso_z",
        "monthly_close",
        "build_schedule",
        "action_payload",
        "period_days",
        "action_map",
        "execution_price",
        "split_first_day_risk",
        "maximum_drawdown",
        "normalized_path_digest",
        "simulate_strategy_primary",
        "simulate_benchmark_primary",
        "scenario_result",
        "evaluate_economic_gates",
        "calculate_primary_core",
        "calculate_core",
    }
    replay_calculation_functions = (
        replay_zip_csv_rows,
        replay_epoch_value,
        replay_decimal_value,
        replay_validate_kline,
        replay_scan_source,
        replay_iso_z,
        replay_add_months,
        replay_monthly_close_value,
        replay_build_schedule,
        replay_action_payload,
        replay_period_days,
        replay_action_map,
        replay_execution_price,
        replay_split_first_day_risk,
        replay_maximum_drawdown,
        replay_normalized_path_digest,
        simulate_strategy_replay,
        simulate_benchmark_replay,
        replay_scenario_result,
        replay_economic_gates,
        calculate_replay_core,
    )

    def ast_dependency_names(
        function: Any,
    ) -> tuple[set[str], set[str]]:
        source = textwrap.dedent(inspect.getsource(function))
        tree = ast.parse(source)
        called: set[str] = set()
        loaded: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(
                node.ctx,
                ast.Load,
            ):
                loaded.add(node.id)
            if not isinstance(node, ast.Call):
                continue
            if isinstance(node.func, ast.Name):
                called.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                called.add(node.func.attr)
        return loaded, called

    for independent_function in replay_calculation_functions:
        ast_loaded_names, ast_called_names = ast_dependency_names(
            independent_function
        )
        code_overlap = primary_calculation_names.intersection(
            independent_function.__code__.co_names
        ).intersection(ast_loaded_names)
        ast_overlap = primary_calculation_names.intersection(
            ast_called_names
        )
        if code_overlap or ast_overlap:
            raise StudyError(
                "SELF_CHECK_REPLAY_PRIMARY_DEPENDENCY:"
                f"{independent_function.__name__}:"
                f"co_names={sorted(code_overlap)}:"
                f"ast_calls={sorted(ast_overlap)}"
            )

    parser_instant = datetime(2025, 1, 1, tzinfo=UTC)
    millisecond_row = synthetic_kline_row(
        parser_instant,
        interval_seconds=60,
        units_per_second=1_000,
    )
    member = "synthetic.csv"
    replay_rows = replay_zip_csv_rows(
        synthetic_zip_bytes(member, [millisecond_row]),
        member,
    )
    replay_parsed = replay_validate_kline(
        replay_rows[0],
        expected_open=parser_instant,
        interval_seconds=60,
        label="synthetic:millisecond",
    )
    primary_parsed = parse_kline_row(
        millisecond_row,
        expected_open=parser_instant,
        interval_seconds=60,
        label="synthetic:millisecond",
    )
    if replay_parsed != primary_parsed:
        raise StudyError("SELF_CHECK_INDEPENDENT_MS_PARSER_MISMATCH")
    microsecond_row = synthetic_kline_row(
        parser_instant,
        interval_seconds=60,
        units_per_second=1_000_000,
    )
    if replay_validate_kline(
        microsecond_row,
        expected_open=parser_instant,
        interval_seconds=60,
        label="synthetic:microsecond",
    ) != parse_kline_row(
        microsecond_row,
        expected_open=parser_instant,
        interval_seconds=60,
        label="synthetic:microsecond",
    ):
        raise StudyError("SELF_CHECK_INDEPENDENT_US_PARSER_MISMATCH")

    market = synthetic_market()
    start = datetime(2020, 11, 1, 0, 1, tzinfo=UTC)
    end = datetime(2021, 2, 1, 0, 1, tzinfo=UTC)
    actions = build_schedule(market, start, end)
    if [action.target for action in actions] != [0, 1, 0]:
        raise StudyError("SELF_CHECK_SIGNAL_SEQUENCE_FAILED")
    if actions[0].monthly_close != actions[0].sma10:
        raise StudyError("SELF_CHECK_EQUALITY_FIXTURE_FAILED")
    if actions[0].target != 0:
        raise StudyError("SELF_CHECK_EQUALITY_TO_CASH_FAILED")
    if sum(action.changed for action in actions) != 2:
        raise StudyError("SELF_CHECK_TARGET_SWITCH_COUNT_FAILED")

    primary = simulate_strategy_primary(
        market,
        actions,
        start,
        end,
        COSTS["base"],
    )
    replay = simulate_strategy_replay(
        market,
        actions,
        start,
        end,
        COSTS["base"],
    )
    if primary != replay:
        raise StudyError(
            "SELF_CHECK_STRATEGY_REPLAY_MISMATCH:"
            f"{digest_object(primary)}:{digest_object(replay)}"
        )
    primary_benchmark = simulate_benchmark_primary(
        market,
        start,
        end,
        COSTS["base"],
    )
    replay_benchmark = simulate_benchmark_replay(
        market,
        start,
        end,
        COSTS["base"],
    )
    if primary_benchmark != replay_benchmark:
        raise StudyError("SELF_CHECK_BENCHMARK_REPLAY_MISMATCH")

    stress = simulate_strategy_primary(
        market,
        actions,
        start,
        end,
        COSTS["stress"],
    )
    if metric_value(stress["terminal_wealth"]) >= metric_value(
        primary["terminal_wealth"]
    ):
        raise StudyError("SELF_CHECK_COST_ORDER_FAILED")
    base_times = primary["charged_action_times"]
    stress_times = stress["charged_action_times"]
    if base_times != stress_times:
        raise StudyError("SELF_CHECK_ACTION_TIME_INVARIANCE_FAILED")
    mdd_path = [
        Decimal("1"),
        Decimal("0.8"),
        Decimal("1.2"),
        Decimal("0.9"),
    ]
    mdd = maximum_drawdown(mdd_path)
    replay_mdd = replay_maximum_drawdown(mdd_path)
    if (
        metric_text(mdd) != "-0.250000000000000000"
        or metric_text(replay_mdd) != metric_text(mdd)
    ):
        raise StudyError("SELF_CHECK_PRIMARY_REPLAY_MDD_FAILED")

    (
        split_market,
        split_actions,
        split_start,
        split_end,
    ) = synthetic_split_path_fixture()
    split_strategy = simulate_strategy_primary(
        split_market,
        split_actions,
        split_start,
        split_end,
        ZERO,
    )
    split_benchmark = simulate_benchmark_primary(
        split_market,
        split_start,
        split_end,
        ZERO,
    )
    if (
        split_strategy["maximum_drawdown"]
        != "-0.500000000000000000"
        or split_benchmark["maximum_drawdown"]
        != "-0.500000000000000000"
    ):
        raise StudyError("SELF_CHECK_SPLIT_LOW_MDD_ORDER_FAILED")
    if (
        split_strategy["equity_path_point_count"] != 68
        or split_benchmark["equity_path_point_count"] != 67
    ):
        raise StudyError("SELF_CHECK_SPLIT_LOW_PATH_COUNT_FAILED")
    split_replay_strategy = simulate_strategy_replay(
        split_market,
        split_actions,
        split_start,
        split_end,
        ZERO,
    )
    if split_strategy != split_replay_strategy:
        raise StudyError("SELF_CHECK_SPLIT_STRATEGY_REPLAY_FAILED")
    split_replay_benchmark = simulate_benchmark_replay(
        split_market,
        split_start,
        split_end,
        ZERO,
    )
    if split_benchmark != split_replay_benchmark:
        raise StudyError("SELF_CHECK_SPLIT_BENCHMARK_REPLAY_FAILED")
    if (
        split_strategy["maximum_drawdown"]
        != split_replay_strategy["maximum_drawdown"]
        or split_benchmark["maximum_drawdown"]
        != split_replay_benchmark["maximum_drawdown"]
    ):
        raise StudyError("SELF_CHECK_SPLIT_REPLAY_MDD_MISMATCH")

    insufficient_market = synthetic_contract_market(alternating=False)
    insufficient_core = calculate_primary_core(
        insufficient_market
    )
    insufficient_replay_core = calculate_replay_core(
        insufficient_market
    )
    if (
        insufficient_core["conclusion"] != "INSUFFICIENT_EVIDENCE"
        or insufficient_core["economic_metrics_computed"] is not False
        or insufficient_core["economic_results"] is not None
        or insufficient_core["economic_gates"] is not None
    ):
        raise StudyError("SELF_CHECK_SUFFICIENCY_FIRST_FAILED")
    if digest_object(insufficient_core) != digest_object(
        insufficient_replay_core
    ):
        raise StudyError(
            "SELF_CHECK_INSUFFICIENT_PRIMARY_REPLAY_MISMATCH"
        )
    full_market = synthetic_contract_market(alternating=True)
    full_primary = calculate_primary_core(full_market)
    full_replay = calculate_replay_core(full_market)
    if not full_primary["sample_sufficiency"]["all_pass"]:
        raise StudyError("SELF_CHECK_FULL_SUFFICIENCY_FIXTURE_FAILED")
    if not full_primary["economic_metrics_computed"]:
        raise StudyError("SELF_CHECK_FULL_ECONOMIC_PATH_NOT_OPENED")
    replay_exact_fields = (
        "strategy_terminal_wealth",
        "benchmark_terminal_wealth",
        "relative_to_benchmark",
        "strategy_maximum_drawdown",
        "benchmark_maximum_drawdown",
        "strategy_charged_action_times",
        "strategy_charged_action_times_digest",
        "benchmark_charged_action_times",
        "strategy_equity_path_point_count",
        "benchmark_equity_path_point_count",
        "strategy_equity_path_digest",
        "benchmark_equity_path_digest",
    )
    for period_name in PERIODS:
        for scenario_name in COSTS:
            primary_scenario = full_primary["economic_results"][
                period_name
            ][scenario_name]
            replay_scenario = full_replay["economic_results"][
                period_name
            ][scenario_name]
            for field in replay_exact_fields:
                if primary_scenario[field] != replay_scenario[field]:
                    raise StudyError(
                        "SELF_CHECK_REPLAY_GATE_INPUT_MISMATCH:"
                        f"{period_name}:{scenario_name}:{field}"
                    )
    if full_primary["economic_gates"] != full_replay["economic_gates"]:
        raise StudyError("SELF_CHECK_REPLAY_GATE_OUTPUT_MISMATCH")
    if digest_object(full_primary) != digest_object(full_replay):
        raise StudyError(
            "SELF_CHECK_FULL_REPLAY_MISMATCH:"
            f"{digest_object(full_primary)}:{digest_object(full_replay)}"
        )
    identity = semantic_identity()
    print(
        json.dumps(
            {
                "status": "SELF_CHECK_OK",
                "candidate_id": checkpoint["candidate_id"],
                "checkpoint_canonical_digest": (
                    identity["checkpoint_canonical_digest"]
                ),
                "source_contract_digest": (
                    identity["source_contract_digest"]
                ),
                "semantic_digest": identity["semantic_digest"],
                "synthetic_signal_targets": [
                    action.target
                    for action in actions
                ],
                "synthetic_target_switch_count": sum(
                    action.changed
                    for action in actions
                ),
                "synthetic_full_primary_replay_exact": True,
                "synthetic_gate_inputs_outputs_exact": True,
                "synthetic_insufficient_stopped_before_economics": True,
                "synthetic_independent_ms_us_parser_exact": True,
                "synthetic_mdd_relative_exact": True,
                "synthetic_replay_conclusion_dependency_free": True,
                "synthetic_split_low_time_order_exact": True,
                "retry_classification": {
                    "ConnectionError": True,
                    "http.client.IncompleteRead": True,
                },
                "real_market_data_used": False,
                "real_outcomes_computed": False,
                "files_written": False,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Outcome-gated Faber 10M BTCUSDT spot long/cash study"
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("identity").set_defaults(handler=command_identity)
    subparsers.add_parser("self-check").set_defaults(
        handler=command_self_check
    )

    seal = subparsers.add_parser("seal")
    seal.add_argument("--sealed-by", required=True)
    seal.set_defaults(handler=command_seal)

    review = subparsers.add_parser("record-review")
    review.add_argument("--reviewed-by", required=True)
    review.set_defaults(handler=command_record_review)

    for name, handler in (
        ("fetch", command_fetch),
        ("preflight", command_preflight),
        ("lock", command_lock),
        ("analyze", command_analyze),
        ("replay", command_replay),
        ("qualify", command_qualify),
    ):
        command = subparsers.add_parser(name)
        command.add_argument("--data-root", required=True)
        command.set_defaults(handler=handler)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.handler(args)
    except (StudyError, OSError, ValueError) as error:
        print(
            json.dumps(
                {
                    "status": "ERROR",
                    "error_type": type(error).__name__,
                    "message": str(error),
                },
                ensure_ascii=False,
                sort_keys=True,
            ),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
