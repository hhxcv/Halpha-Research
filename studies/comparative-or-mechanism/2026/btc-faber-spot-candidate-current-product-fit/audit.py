from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EVIDENCE = {
    "parent_result": (
        "research/studies/strategy-candidate/2026/"
        "btc-faber-10m-monthly-long-cash-v2/evidence/result.md",
        "1116b87d15b541ed3f922951ae8b14a6015cf3fb6617df1ddc7083736ea07944",
    ),
    "parent_preregistration": (
        "research/studies/strategy-candidate/2026/"
        "btc-faber-10m-monthly-long-cash-v2/preregistration.md",
        "bc3046622f3296007b35103b4a0f99199aef14442fe808f1014fba8d9729bca0",
    ),
}
EVIDENCE = {
    name: relative.removeprefix("research/")
    for name, (relative, _digest) in EVIDENCE.items()
}
PARENT_CANDIDATE = {
    "id": "FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V2",
    "conclusion": "SUPPORTS_WITHIN_SCOPE",
    "claim_limit": (
        "exposed-history support for separately authorized Demo or paper "
        "forward validation consideration only"
    ),
    "last_executed_target": {
        "instant": "2026-06-01T00:01:00Z",
        "signal_month": "2026-05",
        "target": "CASH",
    },
    "current_signal_known": False,
}


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical(value: Any) -> str:
    raw = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()
    return hashlib.sha256(raw).hexdigest()


def write_json(path: Path, value: dict[str, Any]) -> None:
    payload = dict(value)
    payload["content_digest"] = canonical(payload)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def require_text(path: Path, fragments: tuple[str, ...]) -> None:
    text = path.read_text(encoding="utf-8")
    missing = [fragment for fragment in fragments if fragment not in text]
    if missing:
        raise RuntimeError(f"semantic fragment missing: {path}: {missing}")


def command_audit(_args: argparse.Namespace) -> None:
    identities: list[dict[str, str]] = []
    for name, relative in EVIDENCE.items():
        path = ROOT / relative
        if not path.is_file():
            raise RuntimeError(f"research input missing: {name}: {path}")
        identities.append({"name": name, "path": relative})

    require_text(
        ROOT / EVIDENCE["parent_result"],
        (PARENT_CANDIDATE["id"], PARENT_CANDIDATE["conclusion"]),
    )
    require_text(
        ROOT / EVIDENCE["parent_preregistration"],
        (
            "Binance Spot BTCUSDT",
            "无借币、杠杆、做空、funding",
            "目标不变不交易",
        ),
    )
    mismatches = [
        {
            "dimension": "instrument",
            "candidate": "Binance Spot BTCUSDT",
            "product": "Binance USD-M BTCUSDT-PERP",
            "compatible": False,
        },
        {
            "dimension": "cash_flows_and_risk",
            "candidate": "unlevered 1x spot or zero-yield USDT; no funding",
            "product": "perpetual margin contract with funding, basis and liquidation path",
            "compatible": False,
        },
        {
            "dimension": "position_lifecycle",
            "candidate": "persistent monthly 1x/0x target; unchanged target does not trade",
            "product": "one activation owns one entry-to-exit cycle",
            "compatible": False,
        },
        {
            "dimension": "exit",
            "candidate": "exit only on a later completed-month target change",
            "product": "automatic take-profit, profit-lock or time exit is mandatory",
            "compatible": False,
        },
        {
            "dimension": "maximum_time_exit",
            "candidate": "may remain long for multiple calendar months",
            "product": "time exit is capped at 2592000 seconds (30 days)",
            "compatible": False,
        },
        {
            "dimension": "current_signal",
            "candidate": (
                "last executed frozen target is cash at 2026-06-01; "
                "2026-07-01 signal intentionally not executed"
            ),
            "product": "no bound current Faber signal identity",
            "compatible": False,
        },
    ]
    audit = {
        "as_of": "2026-07-31",
        "research_kind": "COMPARATIVE_OR_MECHANISM",
        "question": (
            "Can FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V2 be faithfully "
            "expressed by the Halpha BTCUSDT-PERP one-shot direct-plan contract "
            "captured on 2026-07-31 "
            "without changing instrument, signal, holding state, costs "
            "or exit behavior?"
        ),
        "product_contract_basis": "FROZEN_AT_AUDIT_DATE_NOT_CURRENT_PRODUCT_STATE",
        "parent_candidate": PARENT_CANDIDATE,
        "conclusion": "DOES_NOT_SUPPORT",
        "product_fit": False,
        "demo_plan_eligible": False,
        "mismatches": mismatches,
        "rule_change_allowed": False,
        "next_decision": (
            "Either separately authorize and qualify a persistent Spot monthly "
            "target-position product, or wait for an independently qualified "
            "BTCUSDT-PERP one-shot candidate. Do not create a current-product "
            "Demo plan from this evidence."
        ),
        "product_effects": "NONE",
        "evidence_identities": identities,
    }
    write_json(HERE / "audit.json", audit)
    output = read_json(HERE / "audit.json")
    unsigned = {key: value for key, value in output.items() if key != "content_digest"}
    validation = {
        "status": "PASS",
        "audit_content_digest_valid": output["content_digest"] == canonical(unsigned),
        "evidence_files_checked": len(identities),
        "mismatch_count": len(mismatches),
        "all_dimensions_incompatible": all(
            not item["compatible"] for item in mismatches
        ),
        "demo_plan_eligible": output["demo_plan_eligible"],
        "product_effects": output["product_effects"],
    }
    if not all(
        (
            validation["audit_content_digest_valid"],
            validation["all_dimensions_incompatible"],
            not validation["demo_plan_eligible"],
            validation["product_effects"] == "NONE",
        )
    ):
        raise RuntimeError("product-fit validation failed")
    write_json(HERE / "validation.json", validation)
    print(
        json.dumps(
            {
                "conclusion": output["conclusion"],
                "product_fit": output["product_fit"],
                "demo_plan_eligible": output["demo_plan_eligible"],
                "mismatches": len(mismatches),
                "evidence": len(identities),
                "validation": "PASS",
            }
        )
    )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        description="Audit Faber Spot candidate fit to current Halpha product",
    )
    sub = root.add_subparsers(dest="command", required=True)
    sub.add_parser("audit").set_defaults(func=command_audit)
    return root


if __name__ == "__main__":
    arguments = parser().parse_args()
    arguments.func(arguments)
