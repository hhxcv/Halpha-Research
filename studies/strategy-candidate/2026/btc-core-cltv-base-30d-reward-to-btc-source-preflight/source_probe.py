"""Bounded current-source probe for the frozen Core BTC staking preflight."""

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
USER_AGENT = "Halpha-Research/1.0 core-btc-source-preflight"
TIMEOUT_SECONDS = 30

GET_SOURCES = {
    "staking-round.json": (
        "https://staking-api.coredao.org/staking/status/round"
    ),
    "validators.json": (
        "https://staking-api.coredao.org/staking/status/validators"
    ),
    "overall-staking.json": (
        "https://staking-api.coredao.org/staking/summary/overall"
    ),
    "dual-staking-grade.json": (
        "https://staking-api.coredao.org/staking/summary/dualstaking_grade"
    ),
    "binance-coreusdt-symbol.json": (
        "https://api.binance.com/api/v3/exchangeInfo?symbol=COREUSDT"
    ),
    "binance-btcusdt-symbol.json": (
        "https://api.binance.com/api/v3/exchangeInfo?symbol=BTCUSDT"
    ),
}

CORE_RPC_URL = "https://rpc.coredao.org"
SYSTEM_CONTRACTS = {
    "validator_set": "0x0000000000000000000000000000000000001000",
    "btc_light_client": "0x0000000000000000000000000000000000001003",
    "candidate_hub": "0x0000000000000000000000000000000000001005",
    "gov_hub": "0x0000000000000000000000000000000000001006",
    "stake_hub": "0x0000000000000000000000000000000000001010",
    "bitcoin_agent": "0x0000000000000000000000000000000000001013",
    "bitcoin_stake": "0x0000000000000000000000000000000000001014",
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


def _request(request: urllib.request.Request) -> tuple[bytes, str, int]:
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


def _get(url: str) -> tuple[bytes, str, int]:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )
    return _request(request)


def _rpc_payload() -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = [
        {"jsonrpc": "2.0", "id": "chain_id", "method": "eth_chainId", "params": []},
        {
            "jsonrpc": "2.0",
            "id": "block_number",
            "method": "eth_blockNumber",
            "params": [],
        },
        {
            "jsonrpc": "2.0",
            "id": "client_version",
            "method": "web3_clientVersion",
            "params": [],
        },
    ]
    calls.extend(
        {
            "jsonrpc": "2.0",
            "id": f"code_{name}",
            "method": "eth_getCode",
            "params": [address, "latest"],
        }
        for name, address in SYSTEM_CONTRACTS.items()
    )
    return calls


def _post_json(url: str, body: Any) -> tuple[bytes, str, int, bytes]:
    request_body = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=request_body,
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    raw, content_type, status = _request(request)
    return raw, content_type, status, request_body


def _entry(
    *,
    filename: str,
    url: str,
    method: str,
    raw: bytes,
    content_type: str,
    http_status: int,
    acquired_at: str,
    request_sha256: str | None = None,
) -> dict[str, Any]:
    return {
        "filename": filename,
        "url": url,
        "method": method,
        "acquired_at_utc": acquired_at,
        "content_type": content_type,
        "http_status": http_status,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "request_body_sha256": request_sha256,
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
                method="GET",
                raw=raw,
                content_type=content_type,
                http_status=http_status,
                acquired_at=acquired_at,
            )
        )

    rpc_calls = _rpc_payload()
    raw, content_type, http_status, request_body = _post_json(
        CORE_RPC_URL, rpc_calls
    )
    rpc_filename = "core-rpc-latest-code.json"
    _atomic_write(EVIDENCE_DIR / rpc_filename, raw)
    entries.append(
        _entry(
            filename=rpc_filename,
            url=CORE_RPC_URL,
            method="POST",
            raw=raw,
            content_type=content_type,
            http_status=http_status,
            acquired_at=acquired_at,
            request_sha256=hashlib.sha256(request_body).hexdigest(),
        )
    )

    manifest = {
        "probe": "CORE_BTC_STAKING_BOUNDED_CURRENT_SOURCE_PREFLIGHT",
        "acquired_at_utc": acquired_at,
        "timeout_seconds": TIMEOUT_SECONDS,
        "user_agent": USER_AGENT,
        "full_history_opened": False,
        "reward_rate_queried": False,
        "price_history_opened": False,
        "wallet_or_account_action": False,
        "rpc_methods": sorted({call["method"] for call in rpc_calls}),
        "system_contracts": SYSTEM_CONTRACTS,
        "entries": entries,
    }
    payload = (
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    _atomic_write(EVIDENCE_DIR / "source-probe-manifest.json", payload)


if __name__ == "__main__":
    main()
