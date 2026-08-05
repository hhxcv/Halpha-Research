"""Summarize the frozen Lightning Pool source probe without parameter search."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path


STUDY_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = STUDY_DIR / "evidence"
REFERENCE_DURATION_BLOCKS = 2016
REFERENCE_NOTIONAL_SATS = 10_000_000
REFERENCE_PREMIUM_PERCENT = 0.30
SUPPLY_UNIT_SATS = 100_000
LEGACY_ONE_CHANNEL_TRADER_WEIGHT = 651
DEFAULT_MAX_BATCH_FEE_SAT_PER_VBYTE = 100


def read_json(name: str) -> dict:
    return json.loads((EVIDENCE_DIR / name).read_text(encoding="utf-8"))


def tier_sum(entries: list[dict]) -> int:
    return sum(int(entry["value"]) for entry in entries)


def main() -> None:
    terms = read_json("auction-terms.json")
    market_info = read_json("market-info.json")
    batch_payload = read_json("latest-batch.json")
    manifest = read_json("source-probe-manifest.json")

    batches = batch_payload["batches"]
    if len(batches) != 1:
        raise ValueError(f"expected one latest batch, got {len(batches)}")
    batch = batches[0]
    market = market_info["markets"][str(REFERENCE_DURATION_BLOCKS)]
    matched_market = batch["matched_markets"].get(
        str(REFERENCE_DURATION_BLOCKS)
    )

    acquired_at = datetime.fromisoformat(
        next(
            record["acquired_at_utc"]
            for record in manifest["records"]
            if record["name"] == "latest-batch"
        )
    )
    batch_at = datetime.fromtimestamp(
        int(batch["creation_timestamp_ns"]) / 1_000_000_000,
        tz=UTC,
    )
    staleness_days = (acquired_at - batch_at).total_seconds() / 86_400

    rate_fixed = int(
        (REFERENCE_PREMIUM_PERCENT / 100) * 1_000_000_000
        / REFERENCE_DURATION_BLOCKS
    )
    premium_sats = int(
        REFERENCE_NOTIONAL_SATS
        * rate_fixed
        / 1_000_000_000
        * REFERENCE_DURATION_BLOCKS
    )
    execution_fee = int(terms["execution_fee"]["base_fee"]) + (
        REFERENCE_NOTIONAL_SATS
        * int(terms["execution_fee"]["fee_rate"])
        // 1_000_000
    )
    current_fee_rate = int(terms["next_batch_fee_rate_sat_per_kw"])
    current_batch_chain_fee = (
        current_fee_rate * LEGACY_ONE_CHANNEL_TRADER_WEIGHT // 1000
    )
    default_max_fee_rate = (
        DEFAULT_MAX_BATCH_FEE_SAT_PER_VBYTE * 1000 // 4
    )
    default_max_batch_chain_fee = (
        default_max_fee_rate * LEGACY_ONE_CHANNEL_TRADER_WEIGHT // 1000
    )

    matched_orders = [] if matched_market is None else matched_market[
        "matched_orders"
    ]
    result = {
        "analysis_kind": "FROZEN_SOURCE_PREFLIGHT_ONLY",
        "parameter_trials": 1,
        "full_batch_history_opened": False,
        "acquired_at_utc": acquired_at.isoformat(),
        "current_terms": {
            "execution_base_fee_sats": int(
                terms["execution_fee"]["base_fee"]
            ),
            "execution_fee_rate_ppm": int(
                terms["execution_fee"]["fee_rate"]
            ),
            "next_batch_fee_rate_sat_per_kw": current_fee_rate,
            "lease_durations": terms["lease_durations"],
        },
        "current_2016_market": {
            "ask_orders": tier_sum(market["num_asks"]),
            "bid_orders": tier_sum(market["num_bids"]),
            "ask_open_interest_units": tier_sum(
                market["ask_open_interest_units"]
            ),
            "bid_open_interest_units": tier_sum(
                market["bid_open_interest_units"]
            ),
            "ask_open_interest_sats": tier_sum(
                market["ask_open_interest_units"]
            )
            * SUPPLY_UNIT_SATS,
            "bid_open_interest_sats": tier_sum(
                market["bid_open_interest_units"]
            )
            * SUPPLY_UNIT_SATS,
            "rate_or_channel_type_fields_present": False,
        },
        "latest_finalized_batch": {
            "batch_id": batch["batch_id"],
            "batch_tx_id": batch["batch_tx_id"],
            "created_at_utc": batch_at.isoformat(),
            "staleness_days_at_acquisition": round(staleness_days, 6),
            "fee_rate_sat_per_kw": int(
                batch["batch_tx_fee_rate_sat_per_kw"]
            ),
            "matched_2016_orders": len(matched_orders),
            "matched_2016_sats": sum(
                int(order["total_sats_cleared"])
                for order in matched_orders
            ),
            "clearing_price_rate": (
                None
                if matched_market is None
                else int(matched_market["clearing_price_rate"])
            ),
            "ask_channel_types": sorted(
                {order["ask"]["chan_type"] for order in matched_orders}
            ),
            "bid_channel_types": sorted(
                {order["bid"]["chan_type"] for order in matched_orders}
            ),
        },
        "reference_fill_economics_using_current_terms_only": {
            "notional_sats": REFERENCE_NOTIONAL_SATS,
            "duration_blocks": REFERENCE_DURATION_BLOCKS,
            "premium_percent_requested": REFERENCE_PREMIUM_PERCENT,
            "rate_fixed_after_floor": rate_fixed,
            "premium_sats": premium_sats,
            "execution_fee_sats": execution_fee,
            "current_one_channel_batch_fee_sats": current_batch_chain_fee,
            "current_direct_net_before_all_other_costs_sats": (
                premium_sats - execution_fee - current_batch_chain_fee
            ),
            "default_max_one_channel_batch_fee_sats": (
                default_max_batch_chain_fee
            ),
            "default_max_direct_net_before_all_other_costs_sats": (
                premium_sats - execution_fee - default_max_batch_chain_fee
            ),
            "excluded": [
                "account open/modify/close",
                "channel close or force-close",
                "node, internet, hardware, power, and backup",
                "idle time and failed batches",
                "operational, security, peer, and recovery loss",
                "routing fees",
            ],
            "interpretation": (
                "CURRENT QUOTE SCALE ONLY; NOT HISTORICAL OR EXPECTED RETURN"
            ),
        },
        "source_gates": {
            "official_public_json_reachable": True,
            "latest_matched_batch_fields_available": True,
            "historical_execution_fee_in_snapshot": (
                "execution_fee" in batch
            ),
            "historical_participant_chain_fee_in_snapshot": False,
            "historical_account_and_close_costs_available": False,
            "historical_unmatched_orders_available": False,
            "historical_online_priority_and_failed_batches_available": False,
            "hypothetical_ask_fill_replayable": False,
        },
    }
    (STUDY_DIR / "results.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
