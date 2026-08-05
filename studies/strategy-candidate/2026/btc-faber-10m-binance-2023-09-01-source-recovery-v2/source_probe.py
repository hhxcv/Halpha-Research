"""Two-acquisition integrity probe for one frozen Binance archive pair."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
ARCHIVE_NAME = "BTCUSDT-1m-2023-09-01.zip"
CSV_MEMBER = "BTCUSDT-1m-2023-09-01.csv"
BASE_URL = (
    "https://data.binance.vision/data/spot/daily/klines/"
    "BTCUSDT/1m/"
)
ARCHIVE_URL = BASE_URL + ARCHIVE_NAME
CHECKSUM_URL = ARCHIVE_URL + ".CHECKSUM"
USER_AGENT = "Halpha-Research/1.0 faber-source-recovery-v2"
TIMEOUT_SECONDS = 60
ACQUISITION_ROUNDS = 2
CHUNK_BYTES = 1024 * 1024


def _atomic_write(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def _request(url: str) -> urllib.response.addinfourl:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/octet-stream,*/*",
            "Cache-Control": "no-cache",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )
    return urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS)


def _headers(response: urllib.response.addinfourl) -> dict[str, str | None]:
    return {
        "content_type": response.headers.get("Content-Type"),
        "content_length": response.headers.get("Content-Length"),
        "etag": response.headers.get("ETag"),
        "last_modified": response.headers.get("Last-Modified"),
        "cache_control": response.headers.get("Cache-Control"),
    }


def _checksum_round(round_number: int) -> tuple[str, dict[str, Any]]:
    acquired_at = datetime.now(UTC).isoformat()
    with _request(CHECKSUM_URL) as response:
        raw = response.read()
        status = response.status
        headers = _headers(response)
    text = raw.decode("ascii").strip()
    token = text.split()[0].lower() if text else ""
    if not re.fullmatch(r"[0-9a-f]{64}", token):
        raise ValueError("OFFICIAL_CHECKSUM_FORMAT_INVALID")
    _atomic_write(
        EVIDENCE_DIR / f"round-{round_number}-checksum.txt",
        raw,
    )
    return token, {
        "url": CHECKSUM_URL,
        "acquired_at_utc": acquired_at,
        "http_status": status,
        "bytes": len(raw),
        "raw_sha256": hashlib.sha256(raw).hexdigest(),
        "official_archive_sha256": token,
        "headers": headers,
    }


def _archive_round(round_number: int) -> dict[str, Any]:
    acquired_at = datetime.now(UTC).isoformat()
    fd, temp_name = tempfile.mkstemp(
        prefix=f"halpha-faber-source-round-{round_number}-",
        suffix=".zip",
    )
    os.close(fd)
    temp_path = Path(temp_name)
    digest = hashlib.sha256()
    size = 0
    try:
        with _request(ARCHIVE_URL) as response:
            status = response.status
            headers = _headers(response)
            with temp_path.open("wb") as handle:
                while True:
                    chunk = response.read(CHUNK_BYTES)
                    if not chunk:
                        break
                    digest.update(chunk)
                    size += len(chunk)
                    handle.write(chunk)
        with zipfile.ZipFile(temp_path) as archive:
            names = archive.namelist()
            bad_member = archive.testzip()
        return {
            "url": ARCHIVE_URL,
            "acquired_at_utc": acquired_at,
            "http_status": status,
            "bytes": size,
            "sha256": digest.hexdigest(),
            "headers": headers,
            "members": names,
            "exact_member": names == [CSV_MEMBER],
            "crc_ok": bad_member is None,
            "csv_rows_parsed": 0,
        }
    finally:
        if temp_path.exists():
            temp_path.unlink()


def main() -> None:
    rounds: list[dict[str, Any]] = []
    for round_number in range(1, ACQUISITION_ROUNDS + 1):
        official, checksum = _checksum_round(round_number)
        archive = _archive_round(round_number)
        rounds.append(
            {
                "round": round_number,
                "checksum": checksum,
                "archive": archive,
                "archive_matches_official": archive["sha256"] == official,
            }
        )

    archive_hashes = {item["archive"]["sha256"] for item in rounds}
    archive_sizes = {item["archive"]["bytes"] for item in rounds}
    official_hashes = {
        item["checksum"]["official_archive_sha256"] for item in rounds
    }
    passed = (
        len(archive_hashes) == 1
        and len(archive_sizes) == 1
        and len(official_hashes) == 1
        and all(item["archive_matches_official"] for item in rounds)
        and all(item["archive"]["exact_member"] for item in rounds)
        and all(item["archive"]["crc_ok"] for item in rounds)
    )
    manifest = {
        "probe": "FABER_10M_SINGLE_OBJECT_SOURCE_RECOVERY_V2",
        "candidate_id": "FABER_10M_BINANCE_2023_09_01_SOURCE_RECOVERY_V2",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "acquisition_rounds": ACQUISITION_ROUNDS,
        "rounds": rounds,
        "same_archive_hash": len(archive_hashes) == 1,
        "same_archive_size": len(archive_sizes) == 1,
        "same_official_checksum": len(official_hashes) == 1,
        "market_price_outcomes_opened": False,
        "strategy_outcomes_opened": False,
        "csv_rows_parsed": 0,
        "decision": (
            "PASS_TO_SEPARATELY_SEALED_FULL_SOURCE_V2_ONLY"
            if passed
            else "CANNOT_DETERMINE_SOURCE_BYTES_STILL_UNSTABLE_OR_INCONSISTENT"
        ),
        "candidate_increment": 0,
    }
    payload = (
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    _atomic_write(EVIDENCE_DIR / "source-recovery-manifest.json", payload)


if __name__ == "__main__":
    main()
