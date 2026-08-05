"""Capture and summarize the current Predict.fun category surface.

The script uses only public category pages. It does not authenticate, connect a
wallet, place an order, or call any exchange-changing endpoint.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import sys
import tempfile
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


STUDY_DIR = Path(__file__).resolve().parent
RESEARCH_ROOT = STUDY_DIR.parents[3]
if str(RESEARCH_ROOT) not in sys.path:
    sys.path.insert(0, str(RESEARCH_ROOT))

from halpha_research_data import RawDataRef, install_raw, resolve_raw  # noqa: E402


CATEGORIES = (
    "sports",
    "politics",
    "crypto",
    "esports",
    "finance",
    "economy",
    "culture",
)
BASE_URL = "https://predict.fun/markets/{category}"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/138.0 Safari/537.36"
)
FLIGHT_PATTERN = re.compile(
    r"<script[^>]*>(.*?)</script>",
    flags=re.DOTALL,
)
PUSH_PATTERN = re.compile(r"self\.__next_f\.push\((.*)\)", flags=re.DOTALL)
STATE_DATA_NEEDLE = '"state":{"data":'


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=STUDY_DIR / "evidence",
    )
    parser.add_argument("--data-root", type=Path, default=None)
    parser.add_argument(
        "--source-manifest",
        type=Path,
        default=None,
        help="Replay verified raw HTML instead of fetching a new snapshot.",
    )
    return parser.parse_args()


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=45) as response:
        if response.status != 200:
            raise RuntimeError(f"{url} returned HTTP {response.status}")
        return response.read()


def decode_flight_text(raw_html: bytes) -> str:
    html = raw_html.decode("utf-8")
    chunks: list[str] = []
    for body in FLIGHT_PATTERN.findall(html):
        match = PUSH_PATTERN.fullmatch(body)
        if match is None:
            continue
        try:
            payload = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        if (
            isinstance(payload, list)
            and len(payload) > 1
            and isinstance(payload[1], str)
        ):
            chunks.append(payload[1])
    if not chunks:
        raise ValueError("no React Flight data chunks found")
    return "".join(chunks)


def iter_query_data(flight_text: str) -> Iterable[Any]:
    decoder = json.JSONDecoder()
    position = 0
    while True:
        position = flight_text.find(STATE_DATA_NEEDLE, position)
        if position < 0:
            return
        state_start = position + len('"state":')
        try:
            state, consumed = decoder.raw_decode(flight_text[state_start:])
        except json.JSONDecodeError:
            position += len(STATE_DATA_NEEDLE)
            continue
        if isinstance(state, dict) and "data" in state:
            yield state["data"]
        position = state_start + consumed


def find_category_page_data(flight_text: str) -> dict[str, Any]:
    candidates: list[dict[str, Any]] = []
    for value in iter_query_data(flight_text):
        if not isinstance(value, dict) or "pages" not in value:
            continue
        pages = value.get("pages")
        if not isinstance(pages, list):
            continue
        edges = [
            edge
            for page in pages
            if isinstance(page, dict)
            for edge in page.get("edges", [])
            if isinstance(edge, dict)
        ]
        if edges and all(
            isinstance(edge.get("node"), dict)
            and "title" in edge["node"]
            and "markets" in edge["node"]
            for edge in edges
        ):
            candidates.append(value)
    if len(candidates) != 1:
        raise ValueError(
            f"expected exactly one category market query, found {len(candidates)}"
        )
    return candidates[0]


def iso_to_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def number(value: Any) -> float:
    if value in (None, ""):
        return 0.0
    return float(value)


def integer(value: Any) -> int:
    if value in (None, ""):
        return 0
    return int(value)


def is_reward_active(market: dict[str, Any], acquired_at: datetime) -> bool:
    for timing in market.get("rewardTimings") or []:
        start = iso_to_datetime(timing.get("startTime"))
        end = iso_to_datetime(timing.get("endTime"))
        rate = number(timing.get("hourlyRate"))
        if (
            start is not None
            and end is not None
            and start <= acquired_at < end
            and rate > 0
        ):
            return True
    return False


def market_row(
    category: str,
    node: dict[str, Any],
    acquired_at: datetime,
) -> dict[str, Any]:
    submarkets = [
        edge["node"]
        for edge in (node.get("markets") or {}).get("edges", [])
        if isinstance(edge, dict) and isinstance(edge.get("node"), dict)
    ]
    chances = [
        integer(market.get("chancePercentage"))
        for market in submarkets
        if market.get("chancePercentage") is not None
    ]
    maker_fees = [
        integer(market.get("makerFeeBps"))
        for market in submarkets
        if market.get("makerFeeBps") is not None
    ]
    taker_fees = [
        integer(market.get("takerFeeBps"))
        for market in submarkets
        if market.get("takerFeeBps") is not None
    ]
    ends_at = iso_to_datetime(node.get("endsAt"))
    stats = node.get("statistics") or {}
    active_reward_contracts = sum(
        is_reward_active(market, acquired_at) for market in submarkets
    )
    return {
        "surface_category": category,
        "market_id": node.get("id"),
        "slug": node.get("slug"),
        "title": node.get("title"),
        "starts_at_utc": node.get("startsAt"),
        "ends_at_utc": node.get("endsAt"),
        "status": node.get("status"),
        "resolution_provider": node.get("resolutionProvider"),
        "is_neg_risk": bool(node.get("isNegRisk")),
        "is_yield_bearing": bool(node.get("isYieldBearing")),
        "holders_count": integer(node.get("holdersCount")),
        "volume_total_usd": number(stats.get("volumeTotalUsd")),
        "volume_24h_usd": number(stats.get("volume24hUsd")),
        "top_win_usd": number(stats.get("topWinUsd")),
        "submarket_count": len(submarkets),
        "chance_sum_pct": sum(chances) if chances else None,
        "chance_min_pct": min(chances) if chances else None,
        "chance_max_pct": max(chances) if chances else None,
        "maker_fee_bps_min": min(maker_fees) if maker_fees else None,
        "maker_fee_bps_max": max(maker_fees) if maker_fees else None,
        "taker_fee_bps_min": min(taker_fees) if taker_fees else None,
        "taker_fee_bps_max": max(taker_fees) if taker_fees else None,
        "active_reward_contracts": active_reward_contracts,
        "has_active_rewards": active_reward_contracts > 0,
        "past_end_unresolved_surface": bool(
            ends_at is not None
            and ends_at <= acquired_at
            and node.get("status") == "OPEN"
        ),
        "contract_titles_json": json.dumps(
            [market.get("title") for market in submarkets],
            ensure_ascii=False,
            separators=(",", ":"),
        ),
        "chance_percentages_json": json.dumps(
            chances,
            ensure_ascii=False,
            separators=(",", ":"),
        ),
    }


def percentile(values: list[float], probability: float) -> float:
    if not values:
        return math.nan
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def summarize_category(rows: list[dict[str, Any]]) -> dict[str, Any]:
    volumes = [row["volume_total_usd"] for row in rows]
    volume_24h = [row["volume_24h_usd"] for row in rows]
    total_volume = sum(volumes)
    descending_volumes = sorted(volumes, reverse=True)
    return {
        "visible_cards": len(rows),
        "submarkets": sum(row["submarket_count"] for row in rows),
        "total_volume_usd": round(sum(volumes), 2),
        "top_card_volume_share": (
            round(descending_volumes[0] / total_volume, 6)
            if total_volume > 0
            else None
        ),
        "top_3_card_volume_share": (
            round(sum(descending_volumes[:3]) / total_volume, 6)
            if total_volume > 0
            else None
        ),
        "median_card_volume_usd": round(statistics.median(volumes), 2),
        "p25_card_volume_usd": round(percentile(volumes, 0.25), 2),
        "p75_card_volume_usd": round(percentile(volumes, 0.75), 2),
        "total_24h_volume_usd": round(sum(volume_24h), 2),
        "cards_below_1000_usd_total_volume": sum(value < 1_000 for value in volumes),
        "cards_below_10000_usd_total_volume": sum(value < 10_000 for value in volumes),
        "zero_volume_cards": sum(value == 0 for value in volumes),
        "past_end_unresolved_surface_cards": sum(
            row["past_end_unresolved_surface"] for row in rows
        ),
        "cards_with_active_rewards": sum(row["has_active_rewards"] for row in rows),
        "resolution_providers": dict(
            sorted(Counter(row["resolution_provider"] for row in rows).items())
        ),
        "yield_bearing_cards": sum(row["is_yield_bearing"] for row in rows),
        "neg_risk_cards": sum(row["is_neg_risk"] for row in rows),
        "maker_fee_bps_values": sorted(
            {
                fee
                for row in rows
                for fee in (row["maker_fee_bps_min"], row["maker_fee_bps_max"])
                if fee is not None
            }
        ),
        "taker_fee_bps_values": sorted(
            {
                fee
                for row in rows
                for fee in (row["taker_fee_bps_min"], row["taker_fee_bps_max"])
                if fee is not None
            }
        ),
    }


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main() -> int:
    args = parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    replay_sources: dict[str, tuple[RawDataRef, dict[str, Any]]] = {}
    if args.source_manifest is not None:
        manifest = json.loads(
            args.source_manifest.resolve().read_text(encoding="utf-8")
        )
        acquired_at = iso_to_datetime(manifest["acquired_at_utc"])
        if acquired_at is None:
            raise ValueError("source manifest has no acquisition time")
        for value in manifest["sources"]:
            ref = RawDataRef.from_manifest_value(value)
            category = ref.instrument.lower()
            replay_sources[category] = (ref, value)
        missing = sorted(set(CATEGORIES) - set(replay_sources))
        extra = sorted(set(replay_sources) - set(CATEGORIES))
        if missing or extra:
            raise ValueError(
                f"source manifest category mismatch: missing={missing}, extra={extra}"
            )
    else:
        acquired_at = datetime.now(timezone.utc).replace(microsecond=0)
    snapshot_period = acquired_at.strftime("%Y-%m-%dT%H%M%SZ")

    rows: list[dict[str, Any]] = []
    raw_sources: list[dict[str, Any]] = []
    for category in CATEGORIES:
        url = BASE_URL.format(category=category)
        if replay_sources:
            ref, original_value = replay_sources[category]
            resolved = resolve_raw(ref, root=args.data_root)
            raw_html = resolved.path.read_bytes()
            raw_sources.append(
                {
                    **ref.manifest_value(),
                    "materialization": f"replay-{resolved.origin}",
                }
            )
            if original_value.get("url") != url:
                raise ValueError(
                    f"manifest URL mismatch for {category}: "
                    f"{original_value.get('url')} != {url}"
                )
        else:
            raw_html = fetch(url)
            digest = hashlib.sha256(raw_html).hexdigest()
            ref = RawDataRef(
                source="predict-fun",
                venue="bnb-chain",
                instrument=category,
                family="category-html",
                interval="snapshot",
                period=snapshot_period,
                sha256=digest,
                suffix=".html",
                bytes=len(raw_html),
                url=url,
            )
            temporary_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    delete=False,
                    suffix=".html",
                ) as handle:
                    handle.write(raw_html)
                    temporary_path = Path(handle.name)
                installed = install_raw(
                    ref,
                    temporary_path,
                    root=args.data_root,
                )
            finally:
                if temporary_path is not None:
                    temporary_path.unlink(missing_ok=True)

            raw_sources.append(
                {
                    **ref.manifest_value(),
                    "materialization": installed.materialization,
                }
            )
        data = find_category_page_data(decode_flight_text(raw_html))
        for page in data["pages"]:
            for edge in page.get("edges", []):
                rows.append(market_row(category, edge["node"], acquired_at))

    rows.sort(key=lambda row: (row["surface_category"], row["market_id"]))
    if not rows:
        raise RuntimeError("no market cards extracted")

    csv_path = output_dir / "markets.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    grouped = {
        category: [row for row in rows if row["surface_category"] == category]
        for category in CATEGORIES
    }
    ids = Counter(row["market_id"] for row in rows)
    summary = {
        "acquired_at_utc": acquired_at.isoformat().replace("+00:00", "Z"),
        "scope": {
            "surface": "Public Predict.fun category pages",
            "binance_role": "Third-party access layer; no Binance account used",
            "categories": list(CATEGORIES),
            "price_field_warning": (
                "chancePercentage is a displayed probability proxy, not an "
                "executable bid or ask"
            ),
        },
        "overall": {
            "surface_listings": len(rows),
            "unique_market_ids": len(ids),
            "cross_category_duplicate_listings": sum(count - 1 for count in ids.values()),
            "duplicate_market_ids": sorted(
                market_id for market_id, count in ids.items() if count > 1
            ),
            "submarkets": sum(row["submarket_count"] for row in rows),
            "cards_with_active_rewards": sum(row["has_active_rewards"] for row in rows),
            "past_end_unresolved_surface_cards": sum(
                row["past_end_unresolved_surface"] for row in rows
            ),
            "resolution_providers": dict(
                sorted(Counter(row["resolution_provider"] for row in rows).items())
            ),
        },
        "by_category": {
            category: summarize_category(grouped[category])
            for category in CATEGORIES
        },
        "limitations": [
            "Only the server-rendered first category result set was captured.",
            "Displayed cumulative volume is not order-book depth and may be influenced by points, rebates, or repeated turnover.",
            "No authenticated mainnet API key was used, so executable bid/ask spread, depth, fills, and full historical timeseries were not measured.",
            "No resolved-outcome history or predictive model was tested.",
            "Current category labels are presentation metadata; a market can appear in more than one category.",
        ],
    }

    results_path = output_dir / "results.json"
    manifest_path = output_dir / "source_manifest.json"
    write_json(results_path, summary)
    write_json(
        manifest_path,
        {
            "acquired_at_utc": summary["acquired_at_utc"],
            "sources": raw_sources,
        },
    )

    validation = {
        "row_count": len(rows),
        "category_counts": {
            category: len(grouped[category]) for category in CATEGORIES
        },
        "all_categories_nonempty": all(grouped.values()),
        "all_rows_have_market_id": all(row["market_id"] for row in rows),
        "all_rows_have_resolution_provider": all(
            row["resolution_provider"] for row in rows
        ),
        "files": {
            path.name: {
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
            }
            for path in (csv_path, results_path, manifest_path)
        },
    }
    write_json(output_dir / "validation.json", validation)

    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
