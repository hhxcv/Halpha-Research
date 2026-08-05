from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.request
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
DEFAULT_RESULT = HERE / "result.json"
FIXED_REPLAY = HERE / "evidence" / "myx-replay.json"
RPC_URL = "https://bsc-dataseed.bnbchain.org"

MYX = "0xd82544bf0dfe8385ef8fa34d67e6e4940cc63e16"
WBNB = "0xbb4cdb9cbd36b01bd1cbaebf2de08d9173bc095c"
POOL = "0x6ec31af1bb9a72aacec12e4ded508861b05f4503"
RECIPIENT = "0x0303e4fe3d5a3d4f225e7690f038786648657b2b"
FROM_BLOCK = 56_407_313
TO_BLOCK = 56_522_503
TRANSFER_TOPIC = (
    "0xddf252ad1be2c89b69c2b068fc378daa"
    "952ba7f163c4a11628f55a4df523b3ef"
)
WALLETS = {
    "0x0e1b19fcb76165120ab6fa9bd8be9062849427f1",
    "0xe5ada4ffebdffe51c44389d79d61739d11a0b858",
    "0xcf7d3acab025eb35f958e29423624ca0cb7730c7",
    "0x90b8328962ba55e406fbbd52fda484201f60431b",
    "0x9e6deda3ed0dd5bc2fcec855726560f4e5ef23cb",
    "0x52d3d55a9c94282ddf08a0216dd890693ff5fc60",
}


def _post(payload: Any, retries: int = 5) -> Any:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        RPC_URL,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "halpha-research/1"},
    )
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read())
        except Exception:
            if attempt + 1 == retries:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise AssertionError("unreachable")


def rpc(method: str, params: list[Any]) -> Any:
    response = _post(
        {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    )
    if "error" in response:
        raise RuntimeError(f"{method}: {response['error']}")
    return response["result"]


def rpc_batch(method: str, params_rows: list[list[Any]], size: int = 50) -> list[Any]:
    output: list[Any] = []
    for start in range(0, len(params_rows), size):
        part = params_rows[start : start + size]
        payload = [
            {"jsonrpc": "2.0", "id": index, "method": method, "params": params}
            for index, params in enumerate(part)
        ]
        response = _post(payload)
        by_id = {row["id"]: row for row in response}
        for index in range(len(part)):
            row = by_id[index]
            if "error" in row:
                raise RuntimeError(f"{method}: {row['error']}")
            output.append(row["result"])
    return output


def topic_address(address: str) -> str:
    return "0x" + address.removeprefix("0x").lower().rjust(64, "0")


def historical_transfer_logs() -> list[dict[str, Any]]:
    logs: list[dict[str, Any]] = []
    for start in range(FROM_BLOCK, TO_BLOCK + 1, 40_000):
        end = min(start + 39_999, TO_BLOCK)
        filter_id = rpc(
            "eth_newFilter",
            [
                {
                    "fromBlock": hex(start),
                    "toBlock": hex(end),
                    "address": MYX,
                    "topics": [TRANSFER_TOPIC, None, topic_address(RECIPIENT)],
                }
            ],
        )
        try:
            logs.extend(rpc("eth_getFilterLogs", [filter_id]))
        finally:
            rpc("eth_uninstallFilter", [filter_id])
    return logs


def token_amount(log: dict[str, Any], decimals: int = 18) -> Decimal:
    return Decimal(int(log["data"], 16)) / (Decimal(10) ** decimals)


def capture_myx(output: Path) -> None:
    logs = historical_transfer_logs()
    tx_hashes = sorted({row["transactionHash"].lower() for row in logs})
    txs = rpc_batch("eth_getTransactionByHash", [[tx] for tx in tx_hashes])
    tx_by_hash = {row["hash"].lower(): row for row in txs}
    selected_hashes = [
        tx_hash
        for tx_hash in tx_hashes
        if tx_by_hash[tx_hash]["from"].lower() in WALLETS
    ]
    receipts = rpc_batch(
        "eth_getTransactionReceipt", [[tx_hash] for tx_hash in selected_hashes]
    )
    receipt_by_hash = {row["transactionHash"].lower(): row for row in receipts}
    myx_by_tx: defaultdict[str, Decimal] = defaultdict(Decimal)
    for row in logs:
        myx_by_tx[row["transactionHash"].lower()] += token_amount(row)

    wallet_rows: dict[str, dict[str, Any]] = {
        wallet: {
            "wallet": wallet,
            "transactions": 0,
            "myx": Decimal(0),
            "wbnb": Decimal(0),
            "blocks": [],
            "nonces": [],
        }
        for wallet in sorted(WALLETS)
    }
    execution_contracts: set[str] = set()
    selectors: set[str] = set()
    source_addresses: set[str] = set()
    statuses: set[int] = set()

    for tx_hash in selected_hashes:
        tx = tx_by_hash[tx_hash]
        receipt = receipt_by_hash[tx_hash]
        wallet = tx["from"].lower()
        row = wallet_rows[wallet]
        row["transactions"] += 1
        row["myx"] += myx_by_tx[tx_hash]
        row["blocks"].append(int(tx["blockNumber"], 16))
        row["nonces"].append(int(tx["nonce"], 16))
        execution_contracts.add((tx.get("to") or "").lower())
        selectors.add(tx["input"][:10].lower())
        statuses.add(int(receipt["status"], 16))

        for event in receipt["logs"]:
            address = event["address"].lower()
            topics = [topic.lower() for topic in event["topics"]]
            if (
                address == MYX
                and len(topics) >= 3
                and topics[0] == TRANSFER_TOPIC
                and topics[2] == topic_address(RECIPIENT)
            ):
                source_addresses.add("0x" + topics[1][-40:])
            if (
                address == WBNB
                and len(topics) >= 3
                and topics[0] == TRANSFER_TOPIC
                and topics[2] == topic_address(POOL)
            ):
                row["wbnb"] += token_amount(event)

    aggregates = []
    for wallet in sorted(wallet_rows):
        row = wallet_rows[wallet]
        minimum_nonce = min(row["nonces"])
        maximum_nonce = max(row["nonces"])
        aggregates.append(
            {
                "wallet": wallet,
                "transactions": row["transactions"],
                "myx": format(row["myx"], "f"),
                "wbnb": format(row["wbnb"], "f"),
                "min_block": min(row["blocks"]),
                "max_block": max(row["blocks"]),
                "min_nonce": minimum_nonce,
                "max_nonce": maximum_nonce,
                "nonce_gaps": maximum_nonce
                - minimum_nonce
                + 1
                - row["transactions"],
            }
        )

    start_block, end_block = rpc_batch(
        "eth_getBlockByNumber",
        [[hex(FROM_BLOCK), False], [hex(TO_BLOCK), False]],
    )
    result = {
        "schema_version": 1,
        "rpc_url": RPC_URL,
        "capture_method": "eth_newFilter + eth_getFilterLogs; transaction/receipt batch replay",
        "from_block": {
            "number": FROM_BLOCK,
            "hash": start_block["hash"],
            "timestamp": int(start_block["timestamp"], 16),
        },
        "to_block": {
            "number": TO_BLOCK,
            "hash": end_block["hash"],
            "timestamp": int(end_block["timestamp"], 16),
        },
        "all_myx_transfer_logs_to_recipient": len(logs),
        "all_myx_amount_to_recipient": format(sum(map(token_amount, logs)), "f"),
        "published_wallet_unique_transactions": len(selected_hashes),
        "published_wallet_success_statuses": sorted(statuses),
        "published_wallet_myx_amount": format(
            sum(myx_by_tx[tx_hash] for tx_hash in selected_hashes), "f"
        ),
        "published_wallet_wbnb_to_pool": format(
            sum((row["wbnb"] for row in wallet_rows.values()), Decimal(0)), "f"
        ),
        "execution_contracts": sorted(execution_contracts),
        "method_selectors": sorted(selectors),
        "myx_transfer_source_addresses": sorted(source_addresses),
        "wallet_aggregates": aggregates,
        "sample_transaction_hashes": selected_hashes[:12],
    }
    output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


def analyze(path: Path) -> None:
    result = json.loads(path.read_text(encoding="utf-8"))
    myx = result["myx"]
    replay_bytes = FIXED_REPLAY.read_bytes()
    assert hashlib.sha256(replay_bytes).hexdigest() == result["fixed_replay_sha256"]
    replay = json.loads(replay_bytes)
    rows = myx["wallet_aggregates"]
    assert sum(row["transactions"] for row in rows) == myx[
        "published_wallet_unique_successful_transactions"
    ]
    assert abs(
        sum((Decimal(row["myx"]) for row in rows), Decimal(0))
        - Decimal(myx["published_wallet_myx_amount"])
    ) <= Decimal("0.0000001")
    assert abs(
        sum((Decimal(row["wbnb"]) for row in rows), Decimal(0))
        - Decimal(myx["published_wallet_wbnb_to_pool"])
    ) <= Decimal("0.0000001")
    for row in rows:
        assert (
            row["max_nonce"] - row["min_nonce"] + 1 - row["transactions"]
            == row["nonce_gaps"]
        )
    assert replay["from_block"]["number"] == myx["from_block"]
    assert replay["to_block"]["number"] == myx["to_block"]
    assert replay["all_myx_transfer_logs_to_recipient"] == myx[
        "all_myx_transfer_logs_to_recipient"
    ]
    assert replay["all_myx_amount_to_recipient"] == myx[
        "all_myx_amount_to_recipient"
    ]
    assert replay["published_wallet_unique_transactions"] == myx[
        "published_wallet_unique_successful_transactions"
    ]
    assert replay["published_wallet_success_statuses"] == [1]
    assert replay["published_wallet_myx_amount"] == myx[
        "published_wallet_myx_amount"
    ]
    assert replay["published_wallet_wbnb_to_pool"] == myx[
        "published_wallet_wbnb_to_pool"
    ]
    assert replay["execution_contracts"] == [myx["shared_execution_contract"]]
    assert replay["method_selectors"] == [myx["shared_method_selector"]]
    assert replay["myx_transfer_source_addresses"] == [myx["pool"]]
    assert result["bounded_research_conclusion"] == "INSUFFICIENT_EVIDENCE"
    print(
        json.dumps(
            {
                "status": "PASS",
                "wallets": len(rows),
                "transactions": myx[
                    "published_wallet_unique_successful_transactions"
                ],
                "myx": myx["published_wallet_myx_amount"],
                "wbnb": myx["published_wallet_wbnb_to_pool"],
                "bounded_research_conclusion": result[
                    "bounded_research_conclusion"
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze_parser = subparsers.add_parser("analyze")
    analyze_parser.add_argument("--input", type=Path, default=DEFAULT_RESULT)
    capture_parser = subparsers.add_parser("capture-myx")
    capture_parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "analyze":
        analyze(args.input)
    elif args.command == "capture-myx":
        capture_myx(args.output)


if __name__ == "__main__":
    main()
