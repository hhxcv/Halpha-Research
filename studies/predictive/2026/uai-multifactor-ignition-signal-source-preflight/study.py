from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
import json
import statistics
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "evidence" / "raw"
MANIFEST = ROOT / "evidence" / "manifest.json"
RESULT = ROOT / "result.json"
EVENT_MS = 1785305400000  # 2026-07-29 06:10 UTC; selected after viewing the event.
PRECURSOR_MS = 1785303600000  # 2026-07-29 05:40 UTC; exposed descriptive candidate.

ENDPOINTS = {
    "binance_5m": "https://fapi.binance.com/fapi/v1/klines?symbol=UAIUSDT&interval=5m&limit=1500",
    "binance_1h": "https://fapi.binance.com/fapi/v1/klines?symbol=UAIUSDT&interval=1h&limit=1500",
    "binance_4h": "https://fapi.binance.com/fapi/v1/klines?symbol=UAIUSDT&interval=4h&limit=1500",
    "binance_mark_5m": "https://fapi.binance.com/fapi/v1/markPriceKlines?symbol=UAIUSDT&interval=5m&limit=1500",
    "binance_index_5m": "https://fapi.binance.com/fapi/v1/indexPriceKlines?pair=UAIUSDT&interval=5m&limit=1500",
    "binance_ticker": "https://fapi.binance.com/fapi/v1/ticker/24hr?symbol=UAIUSDT",
    "binance_premium": "https://fapi.binance.com/fapi/v1/premiumIndex?symbol=UAIUSDT",
    "binance_oi_current": "https://fapi.binance.com/fapi/v1/openInterest?symbol=UAIUSDT",
    "binance_oi_hist": "https://fapi.binance.com/futures/data/openInterestHist?symbol=UAIUSDT&period=5m&limit=500",
    "binance_long_short": "https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol=UAIUSDT&period=5m&limit=500",
    "binance_taker_ratio": "https://fapi.binance.com/futures/data/takerlongshortRatio?symbol=UAIUSDT&period=5m&limit=500",
    "binance_funding": "https://fapi.binance.com/fapi/v1/fundingRate?symbol=UAIUSDT&limit=1000",
    "bitget_spot_5m": "https://api.bitget.com/api/v2/spot/market/candles?symbol=UAIUSDT&granularity=5min&limit=1000",
    "bitget_perp_5m": "https://api.bitget.com/api/v2/mix/market/candles?symbol=UAIUSDT&productType=USDT-FUTURES&granularity=5m&limit=1000",
    "bitget_spot_ticker": "https://api.bitget.com/api/v2/spot/market/tickers?symbol=UAIUSDT",
    "bitget_perp_ticker": "https://api.bitget.com/api/v2/mix/market/ticker?symbol=UAIUSDT&productType=USDT-FUTURES",
    "bitget_funding": "https://api.bitget.com/api/v2/mix/market/history-fund-rate?symbol=UAIUSDT&productType=USDT-FUTURES&pageSize=100",
    "bitget_oi_current": "https://api.bitget.com/api/v2/mix/market/open-interest?symbol=UAIUSDT&productType=USDT-FUTURES",
    "bitget_long_short": "https://api.bitget.com/api/v2/mix/market/account-long-short?symbol=UAIUSDT&productType=USDT-FUTURES&period=1h&limit=100",
    "dexscreener_pairs": "https://api.dexscreener.com/token-pairs/v1/bsc/0x3e5d4f8aee0d9b3082d5f6da5d6e225d17ba9ea0",
}


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "HalphaResearch/1.0"})
    with urllib.request.urlopen(req, timeout=45) as response:
        return response.read()


def capture() -> None:
    if RAW.exists() and any(RAW.iterdir()):
        raise SystemExit(f"refusing to overwrite fixed evidence: {RAW}")
    RAW.mkdir(parents=True, exist_ok=True)
    entries = []
    for name, url in ENDPOINTS.items():
        body = fetch(url)
        json.loads(body)
        path = RAW / f"{name}.json"
        path.write_bytes(body)
        entries.append(
            {
                "name": name,
                "url": url,
                "path": path.relative_to(ROOT).as_posix(),
                "bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
            }
        )
    manifest = {
        "schema_version": 1,
        "captured_at_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "instrument": "UAIUSDT",
        "token_contract_bsc": "0x3e5d4f8aee0d9b3082d5f6da5d6e225d17ba9ea0",
        "event_evidence_status": "EXPOSED_DEVELOPMENT_CASE_RECONSTRUCTION",
        "entries": entries,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def load(name: str) -> Any:
    return json.loads((RAW / f"{name}.json").read_bytes())


def binance_bars(name: str) -> list[dict[str, float | int]]:
    rows = []
    for x in load(name):
        rows.append(
            {
                "t": int(x[0]),
                "o": float(x[1]),
                "h": float(x[2]),
                "l": float(x[3]),
                "c": float(x[4]),
                "base": float(x[5]),
                "quote": float(x[7]),
                "trades": int(x[8]),
                "taker_quote": float(x[10]),
            }
        )
    return sorted(rows, key=lambda x: x["t"])


def bitget_bars(name: str) -> list[dict[str, float | int]]:
    rows = []
    for x in load(name)["data"]:
        rows.append(
            {
                "t": int(x[0]),
                "o": float(x[1]),
                "h": float(x[2]),
                "l": float(x[3]),
                "c": float(x[4]),
                "base": float(x[5]),
                "quote": float(x[6]),
            }
        )
    return sorted(rows, key=lambda x: x["t"])


def at(rows: list[dict[str, Any]], timestamp: int) -> dict[str, Any]:
    return next(x for x in rows if x["t"] == timestamp)


def trailing_volume_ratio(rows: list[dict[str, Any]], timestamp: int, window: int = 288) -> float:
    i = next(i for i, x in enumerate(rows) if x["t"] == timestamp)
    return rows[i]["quote"] / statistics.median(x["quote"] for x in rows[i - window : i])


def percentile(values: list[float], value: float) -> float:
    ordered = sorted(values)
    return bisect.bisect_right(ordered, value) / len(ordered)


def universe_row() -> dict[str, str] | None:
    repo = ROOT.parents[3]
    path = repo / "market-universe" / "universe.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("market") == "BINANCE_USD_M" and row.get("symbol") == "UAIUSDT":
                return row
    return None


def analyze() -> dict[str, Any]:
    b5 = binance_bars("binance_5m")
    b4 = binance_bars("binance_4h")
    bg = bitget_bars("bitget_perp_5m")
    onset_b = at(b5, EVENT_MS)
    pre_b = at(b5, PRECURSOR_MS)
    onset_bg = at(bg, EVENT_MS)
    pre_bg = at(bg, PRECURSOR_MS)

    mark = {x["t"]: x["c"] for x in binance_bars("binance_mark_5m")}
    index = {x["t"]: x["c"] for x in binance_bars("binance_index_5m")}
    basis = {t: (mark[t] / index[t] - 1) * 10000 for t in mark.keys() & index.keys()}
    prior_basis = [v for t, v in basis.items() if PRECURSOR_MS - 5 * 86400000 <= t < PRECURSOR_MS]

    oi = {int(x["timestamp"]): x for x in load("binance_oi_hist")}
    long_short = {int(x["timestamp"]): x for x in load("binance_long_short")}
    taker = {int(x["timestamp"]): x for x in load("binance_taker_ratio")}
    oi_pre = float(oi[PRECURSOR_MS]["sumOpenInterest"])
    oi_onset = float(oi[EVENT_MS]["sumOpenInterest"])

    funding = sorted(load("binance_funding"), key=lambda x: int(x["fundingTime"]))
    funding_before = max((x for x in funding if int(x["fundingTime"]) <= EVENT_MS), key=lambda x: int(x["fundingTime"]))
    funding_after = min((x for x in funding if int(x["fundingTime"]) > EVENT_MS), key=lambda x: int(x["fundingTime"]))

    forward = [x for x in b5 if EVENT_MS <= x["t"] <= EVENT_MS + 24 * 3600000]
    forward_high_bar = max(forward, key=lambda x: x["h"])

    pre_context = {}
    for days in (1, 3, 5):
        subset = [x for x in b5 if EVENT_MS - days * 86400000 <= x["t"] < EVENT_MS]
        pre_context[f"{days}d"] = {
            "open_to_last_close_return_pct": (subset[-1]["c"] / subset[0]["o"] - 1) * 100,
            "high_low_range_pct": (max(x["h"] for x in subset) / min(x["l"] for x in subset) - 1) * 100,
            "close_range_pct": (max(x["c"] for x in subset) / min(x["c"] for x in subset) - 1) * 100,
        }

    recurrent = []
    i = 0
    while i < len(b4) - 6:
        window = b4[i : i + 6]
        high = max(x["h"] for x in window)
        gain = high / b4[i]["o"] - 1
        if gain >= 0.20:
            recurrent.append({"anchor_utc": iso(b4[i]["t"]), "max_24h_gain_pct": gain * 100})
            i += 6
        else:
            i += 1

    bitget_spot = load("bitget_spot_ticker")["data"][0]
    bitget_perp = load("bitget_perp_ticker")["data"][0]
    dex_pairs = load("dexscreener_pairs")
    main_dex = max(dex_pairs, key=lambda x: float((x.get("liquidity") or {}).get("usd") or 0))
    dex_volume = float((main_dex.get("volume") or {}).get("h24") or 0)
    bitget_cex_volume = float(bitget_spot["quoteVolume"]) + float(bitget_perp["quoteVolume"])
    bitget_funding = load("bitget_funding")["data"]

    result = {
        "schema_version": 1,
        "bounded_research_conclusion": "INSUFFICIENT_EVIDENCE",
        "research_kind": "PREDICTIVE",
        "claim_strength": "EXPOSED_CASE_RECONSTRUCTION_AND_SOURCE_FEASIBILITY_ONLY",
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "venue_identity": universe_row(),
        "event": {
            "selected_onset_utc": iso(EVENT_MS),
            "selection_status": "POST_EVENT_EXPOSED_DESCRIPTIVE_THRESHOLD",
            "precursor_candidate_utc": iso(PRECURSOR_MS),
            "precursor_lead_minutes": (EVENT_MS - PRECURSOR_MS) / 60000,
            "binance_precursor": {
                "bar_return_pct": (pre_b["c"] / pre_b["o"] - 1) * 100,
                "quote_volume_prior_24h_median_multiple": trailing_volume_ratio(b5, PRECURSOR_MS),
                "taker_buy_sell_ratio": float(taker[PRECURSOR_MS]["buySellRatio"]),
                "mark_index_basis_bp": basis[PRECURSOR_MS],
                "basis_percentile_prior_5d": percentile(prior_basis, basis[PRECURSOR_MS]),
            },
            "bitget_precursor": {
                "bar_return_pct": (pre_bg["c"] / pre_bg["o"] - 1) * 100,
                "quote_volume_prior_24h_median_multiple": trailing_volume_ratio(bg, PRECURSOR_MS),
            },
            "binance_onset": {
                "bar_return_pct": (onset_b["c"] / onset_b["o"] - 1) * 100,
                "quote_volume_prior_24h_median_multiple": trailing_volume_ratio(b5, EVENT_MS),
                "taker_buy_sell_ratio": float(taker[EVENT_MS]["buySellRatio"]),
                "mark_index_basis_bp": basis[EVENT_MS],
            },
            "bitget_onset": {
                "bar_return_pct": (onset_bg["c"] / onset_bg["o"] - 1) * 100,
                "quote_volume_prior_24h_median_multiple": trailing_volume_ratio(bg, EVENT_MS),
            },
            "oi_change_precursor_to_onset_pct": (oi_onset / oi_pre - 1) * 100,
            "global_long_short_ratio_precursor": float(long_short[PRECURSOR_MS]["longShortRatio"]),
            "global_long_short_ratio_onset": float(long_short[EVENT_MS]["longShortRatio"]),
            "funding_before": {
                "time_utc": iso(int(funding_before["fundingTime"])),
                "rate": float(funding_before["fundingRate"]),
            },
            "funding_after": {
                "time_utc": iso(int(funding_after["fundingTime"])),
                "rate": float(funding_after["fundingRate"]),
            },
            "forward_observed_hours": (b5[-1]["t"] - EVENT_MS) / 3600000,
            "forward_high_utc": iso(forward_high_bar["t"]),
            "forward_high": forward_high_bar["h"],
            "gain_onset_close_to_observed_high_pct": (forward_high_bar["h"] / onset_b["c"] - 1) * 100,
        },
        "pre_event_context": pre_context,
        "recurrent_large_move_diagnostic": {
            "method": "Greedy non-overlapping 24h windows anchored on 4h bars whose maximum high is at least 20% above anchor open; descriptive, not manipulation labels.",
            "sample_start_utc": iso(b4[0]["t"]),
            "sample_end_utc": iso(b4[-1]["t"]),
            "count": len(recurrent),
            "events": recurrent,
        },
        "funding_and_chain_context": {
            "bitget_last_100_funding_distinct_rates": sorted({float(x["fundingRate"]) for x in bitget_funding}),
            "main_dex": {
                "dex_id": main_dex.get("dexId"),
                "pair_address": main_dex.get("pairAddress"),
                "liquidity_usd": float((main_dex.get("liquidity") or {}).get("usd") or 0),
                "volume_24h_usd": dex_volume,
            },
            "bitget_spot_plus_perp_volume_24h_usd": bitget_cex_volume,
            "dex_to_bitget_cex_volume_pct": dex_volume / bitget_cex_volume * 100,
            "interpretation": "DEX activity is context/risk data, not the primary price-discovery trigger in this snapshot.",
        },
        "limitations": [
            "The event and candidate thresholds were viewed before the checkpoint.",
            "No false-positive denominator or untouched forward period exists.",
            "No synchronized historical liquidation, order-book, social, event or exchange-flow archive was available.",
            "Official BNB Chain public RPC disables eth_getLogs and BscScan history required an API key, so historical token transfers were not reconstructed.",
            "Repeated >=20% windows are volatility diagnostics, not labels of manipulation or independent events.",
            "No trading cost, fill, latency or actionable strategy result was evaluated.",
        ],
    }
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["capture", "analyze"])
    args = parser.parse_args()
    if args.command == "capture":
        capture()
        print(f"captured {len(ENDPOINTS)} endpoints to {RAW}")
    else:
        result = analyze()
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
