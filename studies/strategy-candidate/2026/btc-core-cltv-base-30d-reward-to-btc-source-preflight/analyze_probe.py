"""Analyze only the bounded local evidence from the Core BTC staking probe."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
RESULT_PATH = STUDY_DIR / "results.json"


def _load(name: str) -> Any:
    return json.loads((EVIDENCE_DIR / name).read_text(encoding="utf-8"))


def _rpc_results() -> dict[str, Any]:
    payload = _load("core-rpc-latest-code.json")
    return {str(item["id"]): item.get("result") for item in payload}


def _code_identity(rpc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    identities: dict[str, dict[str, Any]] = {}
    for key, value in sorted(rpc.items()):
        if not key.startswith("code_"):
            continue
        raw = bytes.fromhex(value.removeprefix("0x"))
        identities[key.removeprefix("code_")] = {
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
    return identities


def main() -> None:
    manifest = _load("source-probe-manifest.json")
    round_data = _load("staking-round.json")["data"]
    overall = _load("overall-staking.json")["data"]
    grades = _load("dual-staking-grade.json")["data"][
        "dualStakingGradeList"
    ]
    validator_payload = _load("validators.json")["data"]
    validators = validator_payload["validatorsList"]
    core_symbol = _load("binance-coreusdt-symbol.json")
    btc_symbol_payload = _load("binance-btcusdt-symbol.json")
    btc_symbol = btc_symbol_payload["symbols"][0]
    rpc = _rpc_results()

    status_counts = Counter(str(item["status"]) for item in validators)
    active_count = int(validator_payload["activeValidatorCount"])
    matching_statuses = [
        int(status)
        for status, count in status_counts.items()
        if count == active_count
    ]

    current_active_example: dict[str, Any] | None = None
    if len(matching_statuses) == 1:
        inferred_status = matching_statuses[0]
        eligible = [
            item for item in validators if item["status"] == inferred_status
        ]
        selected = min(
            eligible,
            key=lambda item: (
                -float(item["estimatedBTCRewardRate"]),
                item["operatorAddress"].lower(),
            ),
        )
        current_active_example = {
            "status_value_inferred_from_count_only": inferred_status,
            "operator_address": selected["operatorAddress"],
            "name": selected["name"],
            "estimated_btc_reward_rate": selected[
                "estimatedBTCRewardRate"
            ],
            "interpretation": (
                "CURRENT SCHEMA EXAMPLE ONLY; NOT A HISTORICAL SELECTION "
                "OR EXPECTED RETURN"
            ),
        }

    results = {
        "analysis_kind": "FROZEN_BOUNDED_SOURCE_PREFLIGHT_ONLY",
        "parameter_trials": 1,
        "acquired_at_utc": manifest["acquired_at_utc"],
        "historical_reward_outcomes_opened": False,
        "historical_price_outcomes_opened": False,
        "current_core_state": {
            "chain_id_hex": rpc["chain_id"],
            "block_number_hex": rpc["block_number"],
            "block_number": int(rpc["block_number"], 16),
            "client_version": rpc["client_version"],
            "latest_staking_round": int(round_data["latestRound"]),
            "system_contract_code_identity": _code_identity(rpc),
        },
        "current_staking_schema": {
            "active_validator_count": active_count,
            "inactive_validator_count": int(
                validator_payload["inactiveValidatorCount"]
            ),
            "validators_returned": len(validators),
            "validator_status_counts": dict(sorted(status_counts.items())),
            "btc_staker_count": int(overall["btcStakerCount"]),
            "staked_btc_sats": int(overall["stakedBTCAmount"]),
            "staked_btc": int(overall["stakedBTCAmount"]) / 100_000_000,
            "dual_staking_grades": grades,
            "current_active_example": current_active_example,
        },
        "fixed_conversion_path": {
            "coreusdt_http_status": next(
                entry["http_status"]
                for entry in manifest["entries"]
                if entry["filename"] == "binance-coreusdt-symbol.json"
            ),
            "coreusdt_response": core_symbol,
            "btc_usdt_http_status": next(
                entry["http_status"]
                for entry in manifest["entries"]
                if entry["filename"] == "binance-btcusdt-symbol.json"
            ),
            "btcusdt_symbol": btc_symbol["symbol"],
            "btcusdt_status": btc_symbol["status"],
            "btcusdt_spot_allowed": btc_symbol["isSpotTradingAllowed"],
            "path_available": False,
        },
        "source_gates": {
            "current_official_staking_json_reachable": True,
            "current_core_rpc_and_system_code_reachable": True,
            "fixed_coreusdt_symbol_exists": False,
            "historical_contract_version_binding": "NOT_OPENED",
            "historical_validator_rule_replay": "NOT_OPENED",
            "historical_per_staker_reward_replay": "NOT_OPENED",
            "fixed_conversion_execution_replay": False,
        },
        "stop": {
            "status": "NO_GO_FIXED_CONVERSION_PATH_DOES_NOT_EXIST",
            "research_conclusion": "DOES_NOT_SUPPORT_STOP_BEFORE_OUTCOMES",
            "candidate_increment": 0,
            "reason": (
                "The preregistered Binance COREUSDT leg returns "
                "Invalid symbol. The study forbids switching venues after "
                "the probe, and no reward or price history was opened."
            ),
        },
    }

    RESULT_PATH.write_text(
        json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
