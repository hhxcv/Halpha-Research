"""Analyze only the frozen G1 OKX instrument evidence."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any


STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
EXPECTED = {
    "CORE-USDT": "okx-core-usdt-instrument.json",
    "BTC-USDT": "okx-btc-usdt-instrument.json",
}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iso_from_ms(value: str) -> str:
    timestamp = int(value) / 1000
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()


def _atomic_json(path: Path, value: Any) -> None:
    payload = (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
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


def _instrument(inst_id: str, filename: str) -> dict[str, Any]:
    path = EVIDENCE_DIR / filename
    body = _load_json(path)
    rows = body.get("data", [])
    row = rows[0] if len(rows) == 1 else {}
    checks = {
        "api_code_zero": body.get("code") == "0",
        "exactly_one_row": len(rows) == 1,
        "instrument_id_matches": row.get("instId") == inst_id,
        "spot": row.get("instType") == "SPOT",
        "live": row.get("state") == "live",
        "base_matches": row.get("baseCcy") == inst_id.split("-")[0],
        "quote_usdt": row.get("quoteCcy") == "USDT",
        "positive_tick": Decimal(row.get("tickSz", "0")) > 0,
        "positive_lot": Decimal(row.get("lotSz", "0")) > 0,
        "positive_minimum": Decimal(row.get("minSz", "0")) > 0,
        "listing_time_present": bool(row.get("listTime")),
    }
    return {
        "filename": filename,
        "sha256": _sha256(path),
        "checks": checks,
        "all_checks_pass": all(checks.values()),
        "fields": {
            "instId": row.get("instId"),
            "instType": row.get("instType"),
            "state": row.get("state"),
            "baseCcy": row.get("baseCcy"),
            "quoteCcy": row.get("quoteCcy"),
            "tickSz": row.get("tickSz"),
            "lotSz": row.get("lotSz"),
            "minSz": row.get("minSz"),
            "listTime": row.get("listTime"),
            "listTimeUtc": (
                _iso_from_ms(row["listTime"]) if row.get("listTime") else None
            ),
        },
    }


def main() -> None:
    manifest_path = EVIDENCE_DIR / "source-probe-manifest.json"
    manifest = _load_json(manifest_path)
    instruments = {
        inst_id: _instrument(inst_id, filename)
        for inst_id, filename in EXPECTED.items()
    }
    manifest_checks = {
        "current_instruments_only": manifest.get("current_instruments_only")
        is True,
        "historical_reward_closed": manifest.get("historical_reward_opened")
        is False,
        "historical_price_closed": manifest.get("historical_price_opened")
        is False,
        "ticker_or_book_closed": manifest.get(
            "ticker_or_order_book_opened"
        )
        is False,
        "account_or_auth_closed": manifest.get("account_or_auth_action")
        is False,
        "wallet_or_fund_closed": manifest.get("wallet_or_fund_action")
        is False,
        "two_entries": len(manifest.get("entries", [])) == 2,
        "all_http_200": all(
            entry.get("http_status") == 200
            for entry in manifest.get("entries", [])
        ),
    }
    passed = all(manifest_checks.values()) and all(
        item["all_checks_pass"] for item in instruments.values()
    )
    result = {
        "candidate_id": "BTC_CORE_CLTV_BASE_30D_OKX_REWARD_TO_BTC_V1",
        "gate": "G1_CURRENT_INSTRUMENTS_ONLY",
        "decision": (
            "PASS_TO_G2_OFFICIAL_SCHEMA_REVIEW"
            if passed
            else "STOP_G1_CURRENT_INSTRUMENT_GATE_FAILED"
        ),
        "candidate_increment": 0,
        "historical_outcomes_opened": False,
        "manifest_sha256": _sha256(manifest_path),
        "manifest_checks": manifest_checks,
        "instruments": instruments,
        "interpretation_limit": (
            "Current live metadata does not establish historical listing, "
            "liquidity, fees, deposit/withdrawal availability, or returns."
        ),
    }
    _atomic_json(STUDY_DIR / "results.json", result)


if __name__ == "__main__":
    main()
