"""Bounded OKX current-instrument probe for the frozen Core BTC candidate."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
USER_AGENT = "Halpha-Research/1.0 core-btc-okx-instrument-preflight"
TIMEOUT_SECONDS = 30

GET_SOURCES = {
    "okx-core-usdt-instrument.json": (
        "https://www.okx.com/api/v5/public/instruments"
        "?instType=SPOT&instId=CORE-USDT"
    ),
    "okx-btc-usdt-instrument.json": (
        "https://www.okx.com/api/v5/public/instruments"
        "?instType=SPOT&instId=BTC-USDT"
    ),
}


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


def _get(url: str) -> tuple[bytes, str, int]:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read()
            content_type = response.headers.get("Content-Type", "")
            status = response.status
    except urllib.error.HTTPError as error:
        raw = error.read()
        content_type = error.headers.get("Content-Type", "")
        status = error.code
    json.loads(raw)
    return raw, content_type, status


def _entry(
    *,
    filename: str,
    url: str,
    raw: bytes,
    content_type: str,
    http_status: int,
    acquired_at: str,
) -> dict[str, Any]:
    return {
        "filename": filename,
        "url": url,
        "method": "GET",
        "acquired_at_utc": acquired_at,
        "content_type": content_type,
        "http_status": http_status,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def main() -> None:
    acquired_at = datetime.now(UTC).isoformat()
    entries: list[dict[str, Any]] = []

    for filename, url in GET_SOURCES.items():
        raw, content_type, http_status = _get(url)
        _atomic_write(EVIDENCE_DIR / filename, raw)
        entries.append(
            _entry(
                filename=filename,
                url=url,
                raw=raw,
                content_type=content_type,
                http_status=http_status,
                acquired_at=acquired_at,
            )
        )

    manifest = {
        "probe": "CORE_BTC_OKX_BOUNDED_CURRENT_INSTRUMENT_PREFLIGHT",
        "acquired_at_utc": acquired_at,
        "timeout_seconds": TIMEOUT_SECONDS,
        "user_agent": USER_AGENT,
        "current_instruments_only": True,
        "historical_reward_opened": False,
        "historical_price_opened": False,
        "ticker_or_order_book_opened": False,
        "account_or_auth_action": False,
        "wallet_or_fund_action": False,
        "entries": entries,
    }
    payload = (
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    _atomic_write(EVIDENCE_DIR / "source-probe-manifest.json", payload)


if __name__ == "__main__":
    main()
