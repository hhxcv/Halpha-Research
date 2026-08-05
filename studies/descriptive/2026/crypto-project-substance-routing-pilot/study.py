"""Fixed-sample descriptive pilot for crypto project-substance research routing."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Iterable


STUDY_DIR = Path(__file__).resolve().parent
REPO_ROOT = STUDY_DIR.parents[3]
RESEARCH_ROOT = REPO_ROOT
sys.path.insert(0, str(RESEARCH_ROOT))

from halpha_research_data import (  # noqa: E402
    RawDataRef,
    data_root,
    resolve_raw,
    sha256_file,
    store_verified_bytes,
)


STUDY_SLUG = "crypto-project-substance-routing-pilot"
UNIVERSE_PATH = RESEARCH_ROOT / "market-universe" / "universe.csv"
UNIVERSE_SUMMARY_PATH = RESEARCH_ROOT / "market-universe" / "summary.json"
SAMPLE_PATH = STUDY_DIR / "sample.csv"
PREFLIGHT_PATH = STUDY_DIR / "preflight.json"
SOURCE_MANIFEST_PATH = STUDY_DIR / "source_manifest.json"
MAPPING_CANDIDATES_PATH = STUDY_DIR / "mapping_candidates.json"
MAPPING_PATH = STUDY_DIR / "mapping.json"
MANUAL_REVIEW_PATH = STUDY_DIR / "manual_review.csv"
CLASSIFICATIONS_PATH = STUDY_DIR / "classifications.csv"
RESULTS_PATH = STUDY_DIR / "results.json"
VALIDATION_PATH = STUDY_DIR / "validation.json"
GITHUB_FAILURES_PATH = STUDY_DIR / "github_fetch_failures.json"

EXPECTED_UNIVERSE_SHA256 = (
    "1f24adfb64b7a52a170b730ee7517916b2da8ab45785779dee6be991762186cc"
)
EXPECTED_SNAPSHOT_ID = "2026-07-21T064230Z"
SAMPLE_SIZE = 48
STRATUM_QUOTAS = (
    ("MEME", 10),
    ("AI", 8),
    ("DEFI", 8),
    ("NETWORK_INFRA", 8),
    ("CONSUMER_PAYMENT", 6),
    ("NEW_EVENT", 4),
    ("UNTYPED", 4),
)
TIER_CYCLE = ("A1", "A2", "A3", "A4", "UNRATED")
FEASIBILITY_GATES = {
    "identity_mapping_coverage_min": 0.75,
    "project_kind_coverage_min": 0.75,
    "project_substance_route_coverage_min": 0.60,
    "integrity_route_coverage_min": 0.80,
}
DOLLAR_LIKE_QUOTES = frozenset(
    {"USDT", "USDC", "FDUSD", "USD1", "USDS", "BFUSD", "TUSD", "DAI"}
)

COINGECKO_LIST_URL = (
    "https://api.coingecko.com/api/v3/coins/list"
    "?include_platform=true&status=active"
)
COINGECKO_DETAIL_URL = "https://api.coingecko.com/api/v3/coins/{coin_id}"
DEFILLAMA_PROTOCOLS_URL = "https://api.llama.fi/protocols"
GITHUB_REPO_URL = "https://api.github.com/repos/{owner}/{repo}"
GOPLUS_TOKEN_URL = (
    "https://api.gopluslabs.io/api/v1/token_security/{chain_id}"
    "?contract_addresses={addresses}"
)

GOPLUS_CHAIN_IDS = {
    "ethereum": "1",
    "binance-smart-chain": "56",
    "polygon-pos": "137",
    "arbitrum-one": "42161",
    "optimistic-ethereum": "10",
    "avalanche": "43114",
    "base": "8453",
    "fantom": "250",
    "linea": "59144",
    "zksync": "324",
}
PLATFORM_PRIORITY = tuple(GOPLUS_CHAIN_IDS)


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def json_bytes(value: Any) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")


def write_json(path: Path, value: Any) -> None:
    path.write_bytes(json_bytes(value))


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_bool(value: str) -> bool:
    return value.strip().casefold() == "true"


def parse_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def split_pipe(value: str) -> set[str]:
    return {item for item in value.split("|") if item}


def activity_group(value: str) -> str:
    for prefix in ("A1", "A2", "A3", "A4"):
        if value.startswith(prefix):
            return prefix
    return "UNRATED"


def representative_priority(row: dict[str, str]) -> tuple[int, float, str]:
    market = row["market"]
    quote = row["quote_asset"]
    contract = row["contract_type"]
    if market == "BINANCE_SPOT" and quote == "USDT":
        priority = 0
    elif (
        market == "BINANCE_USD_M"
        and quote == "USDT"
        and contract == "PERPETUAL"
    ):
        priority = 1
    elif market == "BINANCE_SPOT" and quote in DOLLAR_LIKE_QUOTES:
        priority = 2
    elif market == "BINANCE_USD_M":
        priority = 3
    else:
        priority = 4
    notional = parse_float(row["activity_notional_24h_usd_proxy"]) or -1.0
    return priority, -notional, row["symbol"]


def known_bstock_false_crypto(row: dict[str, str]) -> bool:
    return (
        row["economic_exposure_source"]
        == "DEFAULT_CRYPTO_NATIVE_AFTER_EXPLICIT_EXCLUSIONS"
        and not row["classification_subtypes"]
        and row["base_asset"].endswith("B")
        and row["base_asset"] != "DGB"
    )


def load_assets() -> dict[str, dict[str, Any]]:
    actual_sha = sha256_file(UNIVERSE_PATH)
    if actual_sha != EXPECTED_UNIVERSE_SHA256:
        raise RuntimeError(
            f"universe SHA-256 changed: expected {EXPECTED_UNIVERSE_SHA256}, "
            f"got {actual_sha}"
        )
    summary = read_json(UNIVERSE_SUMMARY_PATH)
    if summary["snapshot_id"] != EXPECTED_SNAPSHOT_ID:
        raise RuntimeError(
            f"snapshot changed: expected {EXPECTED_SNAPSHOT_ID}, "
            f"got {summary['snapshot_id']}"
        )

    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    with UNIVERSE_PATH.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not normalize_bool(row["currently_trading"]):
                continue
            if row["economic_exposure"] != "CRYPTO_NATIVE":
                continue
            if known_bstock_false_crypto(row):
                continue
            grouped[row["base_asset"]].append(row)

    assets: dict[str, dict[str, Any]] = {}
    for base_asset, rows in grouped.items():
        representative = min(rows, key=representative_priority)
        subtypes: set[str] = set()
        risk_flags: set[str] = set()
        for row in rows:
            subtypes.update(split_pipe(row["classification_subtypes"]))
            risk_flags.update(split_pipe(row["risk_flags"]))
        assets[base_asset] = {
            "base_asset": base_asset,
            "representative_market": representative["market"],
            "representative_symbol": representative["symbol"],
            "representative_quote_asset": representative["quote_asset"],
            "representative_contract_type": representative["contract_type"],
            "activity_tier_24h": representative["activity_tier_24h"],
            "activity_group": activity_group(representative["activity_tier_24h"]),
            "activity_notional_24h_usd_proxy": representative[
                "activity_notional_24h_usd_proxy"
            ],
            "classification_subtypes": sorted(subtypes),
            "risk_flags": sorted(risk_flags),
            "instrument_count": len(rows),
        }
    return assets


def stratum_match(name: str, asset: dict[str, Any]) -> bool:
    subtypes = set(asset["classification_subtypes"])
    risks = set(asset["risk_flags"])
    if name == "MEME":
        return "Meme" in subtypes
    if name == "AI":
        return "AI" in subtypes
    if name == "DEFI":
        return "DeFi" in subtypes
    if name == "NETWORK_INFRA":
        return bool(
            subtypes
            & {"Layer-1", "Layer-2", "Infrastructure", "PoW", "Storage"}
        )
    if name == "CONSUMER_PAYMENT":
        return bool(subtypes & {"Gaming", "NFT", "Metaverse", "Payment"})
    if name == "NEW_EVENT":
        return "NEW_LT_180D" in risks
    if name == "UNTYPED":
        return not subtypes
    raise ValueError(name)


def deterministic_key(stratum: str, tier: str, base_asset: str) -> str:
    value = f"{EXPECTED_SNAPSHOT_ID}|{stratum}|{tier}|{base_asset}".encode("utf-8")
    return hashlib.sha256(value).hexdigest()


def select_sample_rows() -> list[dict[str, Any]]:
    assets = load_assets()
    selected: list[dict[str, Any]] = []
    selected_assets: set[str] = set()

    for stratum, quota in STRATUM_QUOTAS:
        candidates = [
            asset
            for asset in assets.values()
            if asset["base_asset"] not in selected_assets
            and stratum_match(stratum, asset)
        ]
        if len(candidates) < quota:
            raise RuntimeError(
                f"stratum {stratum} has only {len(candidates)} candidates for "
                f"quota {quota}"
            )
        buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for asset in candidates:
            buckets[asset["activity_group"]].append(asset)
        for tier, values in buckets.items():
            values.sort(
                key=lambda item: deterministic_key(
                    stratum, tier, item["base_asset"]
                )
            )

        stratum_selected: list[dict[str, Any]] = []
        while len(stratum_selected) < quota:
            progressed = False
            for tier in TIER_CYCLE:
                if buckets[tier] and len(stratum_selected) < quota:
                    stratum_selected.append(buckets[tier].pop(0))
                    progressed = True
            if not progressed:
                break
        if len(stratum_selected) < quota:
            raise RuntimeError(
                f"stratum {stratum} could only select {len(stratum_selected)}"
            )

        for asset in stratum_selected:
            selected_assets.add(asset["base_asset"])
            row = dict(asset)
            row["stratum"] = stratum
            row["selection_hash"] = deterministic_key(
                stratum, asset["activity_group"], asset["base_asset"]
            )
            selected.append(row)

    if len(selected) != SAMPLE_SIZE or len(selected_assets) != SAMPLE_SIZE:
        raise RuntimeError("sample size or uniqueness invariant failed")
    for index, row in enumerate(selected, start=1):
        row["sample_order"] = index
    return selected


SAMPLE_FIELDS = (
    "sample_order",
    "stratum",
    "base_asset",
    "representative_market",
    "representative_symbol",
    "representative_quote_asset",
    "representative_contract_type",
    "activity_tier_24h",
    "activity_group",
    "activity_notional_24h_usd_proxy",
    "classification_subtypes",
    "risk_flags",
    "instrument_count",
    "selection_hash",
)


def serialize_sample(rows: Iterable[dict[str, Any]]) -> bytes:
    import io

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=SAMPLE_FIELDS, lineterminator="\n")
    writer.writeheader()
    for raw_row in rows:
        row = dict(raw_row)
        row["classification_subtypes"] = "|".join(row["classification_subtypes"])
        row["risk_flags"] = "|".join(row["risk_flags"])
        writer.writerow({field: row.get(field, "") for field in SAMPLE_FIELDS})
    return output.getvalue().encode("utf-8")


def command_select() -> None:
    if SOURCE_MANIFEST_PATH.exists():
        raise RuntimeError("external sources already exist; selection is sealed")
    rows = select_sample_rows()
    sample_bytes = serialize_sample(rows)
    SAMPLE_PATH.write_bytes(sample_bytes)
    study_sha = sha256_file(Path(__file__))
    preflight = {
        "created_at_utc": utc_now(),
        "primary_research_kind": "DESCRIPTIVE",
        "strongest_claim": "fixed-sample discovery and research routing only",
        "question": (
            "Can a deterministic 48-asset current Binance sample be mapped into "
            "bounded project-kind, project-substance, token-link and integrity "
            "routes with public evidence and proportionate manual review?"
        ),
        "falsifier": (
            "Any fixed coverage gate fails, critical conflicts remain silently "
            "resolved, or automated security flags are treated as fraud findings."
        ),
        "baseline": "current Halpha Binance market-universe classifications",
        "universe": {
            "path": UNIVERSE_PATH.relative_to(REPO_ROOT).as_posix(),
            "snapshot_id": EXPECTED_SNAPSHOT_ID,
            "sha256": EXPECTED_UNIVERSE_SHA256,
        },
        "sample": {
            "path": SAMPLE_PATH.relative_to(REPO_ROOT).as_posix(),
            "rows": len(rows),
            "sha256": sha256_bytes(sample_bytes),
            "base_assets": [row["base_asset"] for row in rows],
            "stratum_counts": dict(Counter(row["stratum"] for row in rows)),
            "activity_group_counts": dict(
                Counter(row["activity_group"] for row in rows)
            ),
        },
        "method": {
            "study_py_sha256": study_sha,
            "stratum_quotas": dict(STRATUM_QUOTAS),
            "tier_cycle": list(TIER_CYCLE),
            "known_exposure": [
                "current Binance subtype distribution already inspected",
                "current bStock taxonomy issue already inspected",
                "public-source capability and limitation pages already inspected",
            ],
        },
        "feasibility_gates": FEASIBILITY_GATES,
        "allowed_fixes_after_external_open": (
            "Only source retrieval, parsing, identity, serialization, validation "
            "or documentation fixes that preserve the sample, claim, field "
            "semantics and gates; record each fix in attempts.md."
        ),
        "not_claimed": [
            "fraud or manipulation finding",
            "asset quality score",
            "predictability",
            "strategy profitability",
            "product eligibility",
        ],
    }
    write_json(PREFLIGHT_PATH, preflight)
    print(
        json.dumps(
            {
                "sample_rows": len(rows),
                "sample_sha256": preflight["sample"]["sha256"],
                "study_py_sha256": study_sha,
                "stratum_counts": preflight["sample"]["stratum_counts"],
                "activity_group_counts": preflight["sample"][
                    "activity_group_counts"
                ],
            },
            indent=2,
        )
    )


def load_sample() -> list[dict[str, str]]:
    preflight = read_json(PREFLIGHT_PATH)
    actual = sha256_file(SAMPLE_PATH)
    if actual != preflight["sample"]["sha256"]:
        raise RuntimeError(
            f"sample identity mismatch: expected {preflight['sample']['sha256']}, "
            f"got {actual}"
        )
    with SAMPLE_PATH.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def load_source_manifest() -> dict[str, Any]:
    if not SOURCE_MANIFEST_PATH.exists():
        return {
            "study_slug": STUDY_SLUG,
            "data_root_rule": (
                "HALPHA_RESEARCH_DATA_ROOT or documented compatible default"
            ),
            "sources": {},
        }
    return read_json(SOURCE_MANIFEST_PATH)


def save_source_manifest(manifest: dict[str, Any]) -> None:
    write_json(SOURCE_MANIFEST_PATH, manifest)


def source_period() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")


def fetch_url(url: str, *, attempts: int = 5) -> bytes:
    headers = {
        "Accept": "application/json",
        "User-Agent": "Halpha-research-project-substance-pilot/1.0",
    }
    request = urllib.request.Request(url, headers=headers)
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                value = response.read()
            json.loads(value)
            return value
        except urllib.error.HTTPError as exc:
            retryable = exc.code in {429, 500, 502, 503, 504}
            if not retryable or attempt == attempts:
                raise
            retry_after = parse_float(exc.headers.get("Retry-After"))
            delay = max(5.0, retry_after or 0.0, float(attempt * 5))
            time.sleep(min(delay, 45.0))
        except (urllib.error.URLError, TimeoutError):
            if attempt == attempts:
                raise
            time.sleep(float(attempt * 3))
    raise AssertionError("unreachable")


def record_raw(
    key: str,
    *,
    value: bytes,
    source: str,
    venue: str,
    instrument: str,
    family: str,
    url: str,
    manifest: dict[str, Any],
) -> None:
    if key in manifest["sources"]:
        raise RuntimeError(f"manifest key already exists: {key}")
    ref = RawDataRef(
        source=source,
        venue=venue,
        instrument=instrument,
        family=family,
        interval="snapshot",
        period=source_period(),
        sha256=sha256_bytes(value),
        suffix=".json",
        bytes=len(value),
        url=url,
    )
    installed = store_verified_bytes(ref, value)
    manifest["sources"][key] = {
        **ref.manifest_value(),
        "acquired_at_utc": utc_now(),
        "materialization": installed.materialization,
    }
    save_source_manifest(manifest)


def load_source(key: str) -> Any:
    manifest = load_source_manifest()
    value = manifest["sources"].get(key)
    if value is None:
        raise KeyError(f"source not fetched: {key}")
    ref = RawDataRef.from_manifest_value(value)
    resolved = resolve_raw(ref)
    return json.loads(resolved.path.read_bytes())


def fetch_once(
    key: str,
    *,
    source: str,
    venue: str,
    instrument: str,
    family: str,
    url: str,
) -> bool:
    manifest = load_source_manifest()
    if key in manifest["sources"]:
        return False
    value = fetch_url(url)
    record_raw(
        key,
        value=value,
        source=source,
        venue=venue,
        instrument=instrument,
        family=family,
        url=url,
        manifest=manifest,
    )
    return True


def command_fetch_index() -> None:
    load_sample()
    fetched: list[str] = []
    if fetch_once(
        "coingecko_coins_list",
        source="coingecko",
        venue="global",
        instrument="ALL",
        family="coins-list",
        url=COINGECKO_LIST_URL,
    ):
        fetched.append("coingecko_coins_list")
    if fetch_once(
        "defillama_protocols",
        source="defillama",
        venue="global",
        instrument="ALL",
        family="protocols-list",
        url=DEFILLAMA_PROTOCOLS_URL,
    ):
        fetched.append("defillama_protocols")
    print(json.dumps({"fetched": fetched, "existing": not bool(fetched)}, indent=2))


def load_manual_reviews() -> dict[str, dict[str, str]]:
    if not MANUAL_REVIEW_PATH.exists():
        return {}
    with MANUAL_REVIEW_PATH.open("r", encoding="utf-8", newline="") as handle:
        return {
            row["base_asset"]: row
            for row in csv.DictReader(handle)
            if row["base_asset"]
        }


def choose_coin_candidate(
    base_asset: str,
    candidates: list[dict[str, Any]],
    override: str,
    all_coin_ids: set[str],
) -> tuple[str | None, str]:
    if override:
        if override not in all_coin_ids:
            raise RuntimeError(
                f"manual CoinGecko override {override!r} for {base_asset} is "
                "not present in the frozen CoinGecko coin index"
            )
        if any(item["id"] == override for item in candidates):
            return override, "MANUAL_EXACT_SYMBOL_OVERRIDE_FROM_REVIEW"
        return override, "MANUAL_EXCHANGE_ALIAS_OVERRIDE_FROM_REVIEW"
    if len(candidates) == 1:
        return candidates[0]["id"], "UNIQUE_EXACT_SYMBOL_TENTATIVE"
    exact_id = [
        item for item in candidates if item["id"].casefold() == base_asset.casefold()
    ]
    if len(exact_id) == 1:
        return exact_id[0]["id"], "EXACT_ID_AMONG_SYMBOL_COLLISIONS_TENTATIVE"
    exact_name = [
        item
        for item in candidates
        if str(item.get("name", "")).casefold() == base_asset.casefold()
    ]
    if len(exact_name) == 1:
        return exact_name[0]["id"], "EXACT_NAME_AMONG_SYMBOL_COLLISIONS_TENTATIVE"
    return None, "UNRESOLVED_SYMBOL_COLLISION_OR_ABSENCE"


def command_resolve() -> None:
    sample = load_sample()
    coins = load_source("coingecko_coins_list")
    all_coin_ids = {str(coin["id"]) for coin in coins}
    by_symbol: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for coin in coins:
        symbol = str(coin.get("symbol", "")).upper()
        if symbol:
            by_symbol[symbol].append(coin)
    reviews = load_manual_reviews()

    candidate_output: dict[str, Any] = {}
    mapping_output: dict[str, Any] = {}
    for row in sample:
        base_asset = row["base_asset"]
        candidates = sorted(
            by_symbol.get(base_asset, []), key=lambda item: item["id"]
        )
        override = reviews.get(base_asset, {}).get("coingecko_id_override", "")
        selected, status = choose_coin_candidate(
            base_asset,
            candidates,
            override,
            all_coin_ids,
        )
        candidate_output[base_asset] = {
            "candidate_count": len(candidates),
            "candidates": [
                {
                    "id": item["id"],
                    "symbol": item.get("symbol"),
                    "name": item.get("name"),
                    "platforms": item.get("platforms", {}),
                }
                for item in candidates
            ],
        }
        mapping_output[base_asset] = {
            "coingecko_id": selected,
            "mapping_status": status,
            "candidate_count": len(candidates),
        }

    write_json(MAPPING_CANDIDATES_PATH, candidate_output)
    write_json(MAPPING_PATH, mapping_output)
    print(
        json.dumps(
            {
                "mapped": sum(
                    bool(value["coingecko_id"])
                    for value in mapping_output.values()
                ),
                "unresolved": [
                    key
                    for key, value in mapping_output.items()
                    if not value["coingecko_id"]
                ],
                "status_counts": dict(
                    Counter(
                        value["mapping_status"]
                        for value in mapping_output.values()
                    )
                ),
            },
            indent=2,
        )
    )


def command_fetch_details(limit: int, delay_seconds: float) -> None:
    load_sample()
    mapping = read_json(MAPPING_PATH)
    manifest = load_source_manifest()
    missing = [
        (base_asset, value["coingecko_id"])
        for base_asset, value in mapping.items()
        if value["coingecko_id"]
        and f"coingecko_coin_{value['coingecko_id']}" not in manifest["sources"]
    ]
    selected = missing[:limit]
    fetched: list[str] = []
    for index, (_, coin_id) in enumerate(selected):
        encoded = urllib.parse.quote(coin_id, safe="")
        url = COINGECKO_DETAIL_URL.format(coin_id=encoded)
        query = urllib.parse.urlencode(
            {
                "localization": "false",
                "tickers": "false",
                "market_data": "true",
                "community_data": "false",
                "developer_data": "true",
                "sparkline": "false",
            }
        )
        key = f"coingecko_coin_{coin_id}"
        if fetch_once(
            key,
            source="coingecko",
            venue="global",
            instrument=coin_id,
            family="coin-details",
            url=f"{url}?{query}",
        ):
            fetched.append(coin_id)
        if index + 1 < len(selected):
            time.sleep(delay_seconds)
    print(
        json.dumps(
            {
                "fetched": fetched,
                "remaining_before_fetch": len(missing),
                "remaining_after_fetch": len(missing) - len(fetched),
            },
            indent=2,
        )
    )


def parse_github_repo(details: dict[str, Any]) -> tuple[str, str] | None:
    links = details.get("links") or {}
    repos = (links.get("repos_url") or {}).get("github") or []
    for url in repos:
        try:
            parsed = urllib.parse.urlparse(url)
        except ValueError:
            continue
        if parsed.netloc.casefold() not in {"github.com", "www.github.com"}:
            continue
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) < 2:
            continue
        owner = parts[0]
        repo = parts[1].removesuffix(".git")
        if owner and repo:
            return owner, repo
    return None


def github_key(owner: str, repo: str) -> str:
    safe = f"{owner}_{repo}".replace(".", "_").replace("-", "_")
    return f"github_repo_{safe}"


def command_fetch_github(limit: int) -> None:
    mapping = read_json(MAPPING_PATH)
    manifest = load_source_manifest()
    failure_output = (
        read_json(GITHUB_FAILURES_PATH)
        if GITHUB_FAILURES_PATH.exists()
        else {"failures": []}
    )
    failed_keys = {
        str(item["source_key"]) for item in failure_output["failures"]
    }
    missing: list[tuple[str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    for value in mapping.values():
        coin_id = value["coingecko_id"]
        if not coin_id:
            continue
        detail_key = f"coingecko_coin_{coin_id}"
        if detail_key not in manifest["sources"]:
            continue
        details = load_source(detail_key)
        repo_identity = parse_github_repo(details)
        if not repo_identity or repo_identity in seen:
            continue
        seen.add(repo_identity)
        owner, repo = repo_identity
        key = github_key(owner, repo)
        if key not in manifest["sources"] and key not in failed_keys:
            missing.append((owner, repo, key))

    fetched: list[str] = []
    not_found: list[str] = []
    for owner, repo, key in missing[:limit]:
        url = GITHUB_REPO_URL.format(
            owner=urllib.parse.quote(owner, safe=""),
            repo=urllib.parse.quote(repo, safe=""),
        )
        try:
            if fetch_once(
                key,
                source="github",
                venue="global",
                instrument=f"{owner}+{repo}",
                family="repository",
                url=url,
            ):
                fetched.append(f"{owner}/{repo}")
        except urllib.error.HTTPError as exc:
            if exc.code != 404:
                raise
            failure_output["failures"].append(
                {
                    "source_key": key,
                    "repository": f"{owner}/{repo}",
                    "url": url,
                    "http_status": exc.code,
                    "observed_at_utc": utc_now(),
                    "interpretation": (
                        "STALE_OR_INACCESSIBLE_AGGREGATOR_LINK_NOT_PROJECT_INACTIVITY"
                    ),
                }
            )
            failed_keys.add(key)
            write_json(GITHUB_FAILURES_PATH, failure_output)
            not_found.append(f"{owner}/{repo}")
    print(
        json.dumps(
            {
                "fetched": fetched,
                "not_found": not_found,
                "remaining_after_fetch": (
                    len(missing) - len(fetched) - len(not_found)
                ),
            },
            indent=2,
        )
    )


def select_evm_contract(
    details: dict[str, Any],
) -> tuple[str, str, str] | None:
    platforms = details.get("platforms") or {}
    for platform in PLATFORM_PRIORITY:
        contract = str(platforms.get(platform) or "").strip()
        if contract and contract != "0x0000000000000000000000000000000000000000":
            return platform, GOPLUS_CHAIN_IDS[platform], contract.lower()
    return None


def next_source_key(base_key: str, manifest: dict[str, Any]) -> str:
    if base_key not in manifest["sources"]:
        return base_key
    retry = 1
    while f"{base_key}_retry_{retry}" in manifest["sources"]:
        retry += 1
    return f"{base_key}_retry_{retry}"


def command_fetch_goplus(limit: int, delay_seconds: float) -> None:
    mapping = read_json(MAPPING_PATH)
    manifest = load_source_manifest()
    already_returned = load_goplus_results()
    contracts: set[tuple[str, str]] = set()
    for base_asset, value in mapping.items():
        coin_id = value["coingecko_id"]
        if not coin_id:
            continue
        detail_key = f"coingecko_coin_{coin_id}"
        if detail_key not in manifest["sources"]:
            continue
        selected = select_evm_contract(load_source(detail_key))
        if selected:
            _, chain_id, contract = selected
            if contract.casefold() not in already_returned:
                contracts.add((chain_id, contract))

    fetched: list[str] = []
    application_failures: list[dict[str, Any]] = []
    selected_contracts = sorted(contracts)[:limit]
    for index, (chain_id, contract) in enumerate(selected_contracts):
        identity_hash = hashlib.sha256(contract.encode("utf-8")).hexdigest()[:16]
        base_key = f"goplus_chain_{chain_id}_{identity_hash}"
        key = next_source_key(base_key, load_source_manifest())
        address = urllib.parse.quote(contract, safe="")
        url = GOPLUS_TOKEN_URL.format(chain_id=chain_id, addresses=address)
        raw = fetch_url(url)
        payload = json.loads(raw)
        current_manifest = load_source_manifest()
        record_raw(
            key,
            value=raw,
            source="goplus",
            venue=f"chain-{chain_id}",
            instrument=f"TOKEN-{identity_hash}",
            family="token-security",
            url=url,
            manifest=current_manifest,
        )
        if payload.get("code") == 1:
            fetched.append(key)
        else:
            application_failures.append(
                {
                    "source_key": key,
                    "code": payload.get("code"),
                    "message": payload.get("message"),
                }
            )
            if payload.get("code") == 4029:
                break
        if index + 1 < len(selected_contracts):
            time.sleep(delay_seconds)
    print(
        json.dumps(
            {
                "fetched": fetched,
                "application_failures": application_failures,
                "remaining_before_fetch": len(contracts),
                "remaining_after_successes": len(contracts) - len(fetched),
            },
            indent=2,
        )
    )


def parse_iso8601(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def days_since(value: str | None, cutoff: datetime) -> int | None:
    parsed = parse_iso8601(value)
    if parsed is None:
        return None
    return (cutoff - parsed.astimezone(UTC)).days


def evidence_cutoff(manifest: dict[str, Any]) -> datetime:
    acquired = [
        parse_iso8601(str(value.get("acquired_at_utc") or ""))
        for value in manifest["sources"].values()
    ]
    valid = [value for value in acquired if value is not None]
    if not valid:
        raise RuntimeError("source manifest has no valid acquisition cutoff")
    return max(value.astimezone(UTC) for value in valid)


def project_kind(
    current_subtypes: set[str], categories: list[str]
) -> str:
    text = " | ".join(sorted(current_subtypes) + categories).casefold()
    meme = "meme" in text
    project_markers = (
        "defi",
        "layer 1",
        "layer-1",
        "layer 2",
        "layer-2",
        "infrastructure",
        "artificial intelligence",
        "ai ",
        "gaming",
        "storage",
        "oracle",
        "exchange",
        "payment",
        "privacy",
    )
    if meme and any(marker in text for marker in project_markers):
        return "HYBRID_MEME_WITH_PROJECT_CLAIM"
    if meme:
        return "MEME_COMMUNITY_FIRST"
    if any(
        marker in text
        for marker in ("layer 1", "layer-1", "layer 2", "layer-2", "pow")
    ):
        return "NATIVE_NETWORK"
    if "defi" in text or any(
        marker in text
        for marker in (
            "decentralized exchange",
            "lending",
            "yield",
            "liquid staking",
            "derivatives",
        )
    ):
        return "DEFI_PROTOCOL_OR_APP"
    if any(
        marker in text
        for marker in (
            "infrastructure",
            "oracle",
            "storage",
            "interoperability",
            "data availability",
        )
    ):
        return "INFRASTRUCTURE_OR_MIDDLEWARE"
    if any(
        marker in text
        for marker in (
            "gaming",
            "metaverse",
            "nft",
            "social",
            "payment",
            "marketplace",
        )
    ):
        return "CONSUMER_GAMING_OR_PAYMENT_APP"
    if any(
        marker in text
        for marker in ("exchange-based", "centralized exchange", "launchpad")
    ):
        return "EXCHANGE_OR_PLATFORM_TOKEN"
    if any(
        marker in text
        for marker in ("stablecoin", "real world asset", "rwa", "wrapped")
    ):
        return "ISSUER_BACKED_WRAPPED_OR_RWA"
    if categories or current_subtypes:
        return "OTHER_PROJECT_OR_ASSET_CLAIM"
    return "UNKNOWN"


def description_text(details: dict[str, Any]) -> str:
    description = details.get("description") or {}
    if isinstance(description, dict):
        return str(description.get("en") or "")
    return str(description)


def token_link(kind: str, details: dict[str, Any]) -> str:
    text = description_text(details).casefold()
    if kind == "MEME_COMMUNITY_FIRST":
        return "NO_PRODUCT_VALUE_LINK_EXPECTED"
    if kind == "NATIVE_NETWORK":
        return "NATIVE_NETWORK_ASSET"
    if kind == "ISSUER_BACKED_WRAPPED_OR_RWA":
        return "ISSUER_OR_REFERENCE_BACKING_CLAIM_REQUIRES_REVIEW"
    if "governance token" in text or "used to govern" in text:
        return "GOVERNANCE_LINK_CLAIM_UNVERIFIED"
    if any(
        phrase in text
        for phrase in (
            "pay transaction fees",
            "used to pay fees",
            "fee sharing",
            "revenue sharing",
            "token burn",
            "staking rewards",
        )
    ):
        return "FEE_STAKING_OR_BURN_LINK_CLAIM_UNVERIFIED"
    if kind == "HYBRID_MEME_WITH_PROJECT_CLAIM":
        return "PROJECT_LINK_REQUIRES_MANUAL_REVIEW"
    return "UNRESOLVED_REQUIRES_PROJECT_REVIEW"


def match_defillama(
    base_asset: str, coin_name: str, protocols: list[dict[str, Any]]
) -> tuple[dict[str, Any] | None, str]:
    candidates = [
        item
        for item in protocols
        if str(item.get("symbol") or "").upper() == base_asset
    ]
    exact_name = [
        item
        for item in candidates
        if str(item.get("name") or "").casefold() == coin_name.casefold()
    ]
    if len(exact_name) == 1:
        return exact_name[0], "EXACT_NAME_AMONG_SYMBOL_COLLISIONS_TENTATIVE"
    if len(candidates) == 1:
        return None, "UNIQUE_SYMBOL_NAME_CONFLICT_UNRESOLVED"
    return None, (
        "UNRESOLVED_COLLISION" if candidates else "NO_PROTOCOL_SYMBOL_MATCH"
    )


def github_metadata(details: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    identity = parse_github_repo(details)
    if not identity:
        return {
            "github_repo": None,
            "github_status": "NO_CANONICAL_REPO_FROM_COINGECKO",
            "github_pushed_at": None,
            "github_pushed_age_days": None,
            "github_archived": None,
        }
    owner, repo = identity
    key = github_key(owner, repo)
    if key not in manifest["sources"]:
        failed_keys: set[str] = set()
        if GITHUB_FAILURES_PATH.exists():
            failed_keys = {
                str(item["source_key"])
                for item in read_json(GITHUB_FAILURES_PATH)["failures"]
            }
        return {
            "github_repo": f"{owner}/{repo}",
            "github_status": (
                "STALE_OR_INACCESSIBLE_AGGREGATOR_LINK"
                if key in failed_keys
                else "NOT_FETCHED"
            ),
            "github_pushed_at": None,
            "github_pushed_age_days": None,
            "github_archived": None,
        }
    value = load_source(key)
    cutoff = evidence_cutoff(manifest)
    return {
        "github_repo": f"{owner}/{repo}",
        "github_status": "FETCHED",
        "github_pushed_at": value.get("pushed_at"),
        "github_pushed_age_days": days_since(value.get("pushed_at"), cutoff),
        "github_archived": bool(value.get("archived")),
    }


def project_substance_route(
    kind: str,
    llama: dict[str, Any] | None,
    github: dict[str, Any],
    details: dict[str, Any],
) -> str:
    if kind == "MEME_COMMUNITY_FIRST":
        return "COMMUNITY_FIRST_NO_PRODUCT_EXPECTATION"
    tvl = parse_float((llama or {}).get("tvl")) or 0.0
    github_age = github.get("github_pushed_age_days")
    recent_github = (
        github["github_status"] == "FETCHED"
        and github_age is not None
        and github_age <= 180
        and not github.get("github_archived")
    )
    if tvl > 0 and recent_github:
        return "OPERATING_MULTI_SOURCE_ACTIVITY_OBSERVED"
    if tvl > 0:
        return "OPERATING_ONCHAIN_ACTIVITY_OBSERVED"
    if recent_github:
        return "RECENT_PUBLIC_DELIVERY_OBSERVED"
    if (
        github["github_status"] == "FETCHED"
        and github_age is not None
        and github_age > 730
    ) or github.get("github_archived"):
        return "DORMANT_OR_LIMITED_PUBLIC_DELIVERY_SIGNAL"
    links = details.get("links") or {}
    homepages = [item for item in links.get("homepage", []) if item]
    if homepages or description_text(details):
        return "PROJECT_IDENTITY_ONLY_NO_PILOT_ACTIVITY_EVIDENCE"
    return "UNKNOWN_INSUFFICIENT_EVIDENCE"


def load_goplus_results() -> dict[str, dict[str, Any]]:
    manifest = load_source_manifest()
    combined: dict[str, dict[str, Any]] = {}
    for key in manifest["sources"]:
        if not key.startswith("goplus_chain_"):
            continue
        payload = load_source(key)
        result = payload.get("result") or {}
        for address, value in result.items():
            combined[address.casefold()] = value
    return combined


def numeric_flag(value: Any, threshold: float) -> bool:
    parsed = parse_float(value)
    return parsed is not None and parsed >= threshold


def integrity_route(
    details: dict[str, Any],
    goplus: dict[str, dict[str, Any]],
) -> tuple[str, list[str], str | None, str | None]:
    selected = select_evm_contract(details)
    if not selected:
        return (
            "NATIVE_OR_UNSUPPORTED_CHAIN_NOT_AUTOMATICALLY_ASSESSED",
            [],
            None,
            None,
        )
    platform, _, contract = selected
    value = goplus.get(contract.casefold())
    if value is None:
        return (
            "EVM_CONTRACT_SECURITY_RESULT_MISSING",
            [],
            platform,
            contract,
        )

    material: list[str] = []
    enhanced: list[str] = []
    fake_token = value.get("fake_token") or {}
    if str(value.get("is_honeypot") or "") == "1":
        material.append("AUTOMATED_HONEYPOT_FLAG")
    if str(value.get("cannot_sell_all") or "") == "1":
        material.append("AUTOMATED_CANNOT_SELL_ALL_FLAG")
    if numeric_flag(value.get("sell_tax"), 0.5):
        material.append("AUTOMATED_SELL_TAX_GE_50PCT")
    if str(fake_token.get("value") or "") == "1":
        material.append("AUTOMATED_FAKE_TOKEN_FLAG")

    enhanced_fields = {
        "is_open_source": ("0", "CONTRACT_NOT_OPEN_SOURCE_TO_PROVIDER"),
        "is_proxy": ("1", "UPGRADEABLE_PROXY"),
        "is_mintable": ("1", "MINT_FUNCTION_PRESENT"),
        "transfer_pausable": ("1", "TRANSFER_PAUSABLE"),
        "is_blacklisted": ("1", "BLACKLIST_FUNCTION_PRESENT"),
        "hidden_owner": ("1", "HIDDEN_OWNER_SIGNAL"),
        "owner_change_balance": ("1", "OWNER_CAN_CHANGE_BALANCE"),
        "slippage_modifiable": ("1", "SLIPPAGE_MODIFIABLE"),
        "selfdestruct": ("1", "SELFDESTRUCT_PRESENT"),
        "external_call": ("1", "EXTERNAL_CALL_PRESENT"),
    }
    for field, (trigger, label) in enhanced_fields.items():
        if str(value.get(field) or "") == trigger:
            enhanced.append(label)
    holders = value.get("holders") or []
    concentration = sum(
        parse_float(item.get("percent")) or 0.0
        for item in holders
        if str(item.get("is_locked") or "") != "1"
        and "burn" not in str(item.get("tag") or "").casefold()
    )
    if concentration >= 0.50:
        enhanced.append("TOP10_UNLOCKED_NONBURN_SHARE_GE_50PCT")

    if material:
        route = "MATERIAL_AUTOMATED_TECHNICAL_FLAG_REQUIRES_REVIEW"
    elif enhanced:
        route = "ENHANCED_TECHNICAL_DUE_DILIGENCE"
    else:
        route = "STANDARD_REVIEW_NO_MATERIAL_AUTOMATED_FLAG_OBSERVED"
    return route, material + enhanced, platform, contract


def apply_override(
    automatic: str, review: dict[str, str], field: str
) -> str:
    value = review.get(field, "")
    return value or automatic


CLASSIFICATION_FIELDS = (
    "sample_order",
    "stratum",
    "base_asset",
    "representative_symbol",
    "activity_group",
    "current_subtypes",
    "coingecko_id",
    "mapping_status",
    "coingecko_name",
    "coingecko_categories",
    "project_kind",
    "defillama_match_status",
    "defillama_slug",
    "defillama_category",
    "defillama_tvl",
    "github_repo",
    "github_status",
    "github_pushed_at",
    "github_pushed_age_days",
    "github_archived",
    "project_substance",
    "token_project_link",
    "evm_platform",
    "evm_contract",
    "integrity_route",
    "integrity_flags",
    "manual_review_status",
    "manual_review_notes",
    "manual_review_sources",
)


def command_analyze() -> None:
    sample = load_sample()
    mapping = read_json(MAPPING_PATH)
    manifest = load_source_manifest()
    protocols = load_source("defillama_protocols")
    reviews = load_manual_reviews()
    goplus = load_goplus_results()
    rows: list[dict[str, Any]] = []

    for sample_row in sample:
        base_asset = sample_row["base_asset"]
        map_value = mapping[base_asset]
        coin_id = map_value["coingecko_id"]
        review = reviews.get(base_asset, {})
        if not coin_id:
            rows.append(
                {
                    "sample_order": sample_row["sample_order"],
                    "stratum": sample_row["stratum"],
                    "base_asset": base_asset,
                    "representative_symbol": sample_row["representative_symbol"],
                    "activity_group": sample_row["activity_group"],
                    "current_subtypes": sample_row["classification_subtypes"],
                    "coingecko_id": "",
                    "mapping_status": map_value["mapping_status"],
                    "coingecko_name": "",
                    "coingecko_categories": "",
                    "project_kind": apply_override(
                        "UNKNOWN", review, "project_kind_override"
                    ),
                    "defillama_match_status": "NOT_ATTEMPTED_IDENTITY_UNRESOLVED",
                    "defillama_slug": "",
                    "defillama_category": "",
                    "defillama_tvl": "",
                    "github_repo": "",
                    "github_status": "NOT_ATTEMPTED_IDENTITY_UNRESOLVED",
                    "github_pushed_at": "",
                    "github_pushed_age_days": "",
                    "github_archived": "",
                    "project_substance": apply_override(
                        "UNKNOWN_INSUFFICIENT_EVIDENCE",
                        review,
                        "project_substance_override",
                    ),
                    "token_project_link": apply_override(
                        "UNRESOLVED_REQUIRES_PROJECT_REVIEW",
                        review,
                        "token_project_link_override",
                    ),
                    "evm_platform": "",
                    "evm_contract": "",
                    "integrity_route": apply_override(
                        "IDENTITY_UNRESOLVED_NOT_ASSESSED",
                        review,
                        "integrity_route_override",
                    ),
                    "integrity_flags": "",
                    "manual_review_status": review.get("review_status", ""),
                    "manual_review_notes": review.get("review_notes", ""),
                    "manual_review_sources": review.get("review_sources", ""),
                }
            )
            continue

        detail_key = f"coingecko_coin_{coin_id}"
        if detail_key not in manifest["sources"]:
            raise RuntimeError(f"missing CoinGecko detail for {coin_id}")
        details = load_source(detail_key)
        categories = [str(item) for item in details.get("categories") or []]
        current_subtypes = split_pipe(sample_row["classification_subtypes"])
        automatic_kind = project_kind(current_subtypes, categories)
        llama, llama_status = match_defillama(
            base_asset, str(details.get("name") or ""), protocols
        )
        github = github_metadata(details, manifest)
        automatic_substance = project_substance_route(
            automatic_kind, llama, github, details
        )
        automatic_link = token_link(automatic_kind, details)
        automatic_integrity, flags, platform, contract = integrity_route(
            details, goplus
        )
        rows.append(
            {
                "sample_order": sample_row["sample_order"],
                "stratum": sample_row["stratum"],
                "base_asset": base_asset,
                "representative_symbol": sample_row["representative_symbol"],
                "activity_group": sample_row["activity_group"],
                "current_subtypes": sample_row["classification_subtypes"],
                "coingecko_id": coin_id,
                "mapping_status": map_value["mapping_status"],
                "coingecko_name": details.get("name") or "",
                "coingecko_categories": "|".join(categories),
                "project_kind": apply_override(
                    automatic_kind, review, "project_kind_override"
                ),
                "defillama_match_status": llama_status,
                "defillama_slug": (llama or {}).get("slug") or "",
                "defillama_category": (llama or {}).get("category") or "",
                "defillama_tvl": (llama or {}).get("tvl") or "",
                **github,
                "project_substance": apply_override(
                    automatic_substance,
                    review,
                    "project_substance_override",
                ),
                "token_project_link": apply_override(
                    automatic_link, review, "token_project_link_override"
                ),
                "evm_platform": platform or "",
                "evm_contract": contract or "",
                "integrity_route": apply_override(
                    automatic_integrity,
                    review,
                    "integrity_route_override",
                ),
                "integrity_flags": "|".join(flags),
                "manual_review_status": review.get("review_status", ""),
                "manual_review_notes": review.get("review_notes", ""),
                "manual_review_sources": review.get("review_sources", ""),
            }
        )

    with CLASSIFICATIONS_PATH.open(
        "w", encoding="utf-8", newline=""
    ) as handle:
        writer = csv.DictWriter(
            handle, fieldnames=CLASSIFICATION_FIELDS, lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)

    sample_count = len(rows)
    mapped = sum(bool(row["coingecko_id"]) for row in rows)
    kind_known = sum(row["project_kind"] != "UNKNOWN" for row in rows)
    substance_known = sum(
        row["project_substance"] != "UNKNOWN_INSUFFICIENT_EVIDENCE"
        for row in rows
    )
    integrity_known = sum(
        row["integrity_route"]
        not in {
            "IDENTITY_UNRESOLVED_NOT_ASSESSED",
            "EVM_CONTRACT_SECURITY_RESULT_MISSING",
        }
        for row in rows
    )
    required_review_assets = sorted(
        row["base_asset"]
        for row in rows
        if (
            not row["coingecko_id"]
            or row["integrity_route"]
            == "MATERIAL_AUTOMATED_TECHNICAL_FLAG_REQUIRES_REVIEW"
        )
    )
    reviewed_required_assets = sorted(
        row["base_asset"]
        for row in rows
        if row["base_asset"] in required_review_assets
        and row["manual_review_status"] == "REVIEWED"
    )
    coverage = {
        "identity_mapping": mapped / sample_count,
        "project_kind": kind_known / sample_count,
        "project_substance_route": substance_known / sample_count,
        "integrity_route": integrity_known / sample_count,
    }
    gates = {
        "sample_exact_and_unique": (
            sample_count == SAMPLE_SIZE
            and len({row["base_asset"] for row in rows}) == SAMPLE_SIZE
        ),
        "identity_mapping_coverage": (
            coverage["identity_mapping"]
            >= FEASIBILITY_GATES["identity_mapping_coverage_min"]
        ),
        "project_kind_coverage": (
            coverage["project_kind"]
            >= FEASIBILITY_GATES["project_kind_coverage_min"]
        ),
        "project_substance_route_coverage": (
            coverage["project_substance_route"]
            >= FEASIBILITY_GATES["project_substance_route_coverage_min"]
        ),
        "integrity_route_coverage": (
            coverage["integrity_route"]
            >= FEASIBILITY_GATES["integrity_route_coverage_min"]
        ),
        "required_manual_reviews_complete": (
            required_review_assets == reviewed_required_assets
        ),
    }
    if all(gates.values()):
        conclusion = "SUPPORTS_WITHIN_SCOPE"
    elif gates["identity_mapping_coverage"] and gates["project_kind_coverage"]:
        conclusion = "INSUFFICIENT_EVIDENCE"
    else:
        conclusion = "DOES_NOT_SUPPORT"
    results = {
        "conclusion": conclusion,
        "scope": (
            "fixed 48-asset current Binance sample; discovery and research "
            "routing only"
        ),
        "evidence_cutoff_utc": evidence_cutoff(manifest)
        .isoformat()
        .replace("+00:00", "Z"),
        "sample_rows": sample_count,
        "coverage": coverage,
        "gates": gates,
        "required_review_assets": required_review_assets,
        "reviewed_required_assets": reviewed_required_assets,
        "distributions": {
            "stratum": dict(Counter(row["stratum"] for row in rows)),
            "mapping_status": dict(
                Counter(row["mapping_status"] for row in rows)
            ),
            "project_kind": dict(
                Counter(row["project_kind"] for row in rows)
            ),
            "project_substance": dict(
                Counter(row["project_substance"] for row in rows)
            ),
            "token_project_link": dict(
                Counter(row["token_project_link"] for row in rows)
            ),
            "integrity_route": dict(
                Counter(row["integrity_route"] for row in rows)
            ),
        },
        "artifacts": {
            "sample_sha256": sha256_file(SAMPLE_PATH),
            "classifications_sha256": sha256_file(CLASSIFICATIONS_PATH),
            "source_manifest_sha256": sha256_file(SOURCE_MANIFEST_PATH),
            "study_py_sha256": sha256_file(Path(__file__)),
        },
        "not_claimed": [
            "fraud or manipulation finding",
            "asset safety",
            "project quality ranking",
            "predictability",
            "strategy profitability",
            "product eligibility",
        ],
    }
    write_json(RESULTS_PATH, results)
    print(json.dumps(results, indent=2))


def command_validate() -> None:
    errors: list[str] = []
    preflight = read_json(PREFLIGHT_PATH)
    regenerated = serialize_sample(select_sample_rows())
    if sha256_bytes(regenerated) != preflight["sample"]["sha256"]:
        errors.append("deterministic sample regeneration mismatch")
    if sha256_file(SAMPLE_PATH) != preflight["sample"]["sha256"]:
        errors.append("saved sample identity mismatch")

    manifest = load_source_manifest()
    checked_sources = 0
    for key, value in manifest["sources"].items():
        try:
            ref = RawDataRef.from_manifest_value(value)
            resolve_raw(ref)
            checked_sources += 1
        except Exception as exc:  # validation must report every source failure
            errors.append(f"{key}: {type(exc).__name__}: {exc}")

    if not RESULTS_PATH.exists() or not CLASSIFICATIONS_PATH.exists():
        errors.append("analysis artifacts missing")
    else:
        results = read_json(RESULTS_PATH)
        if sha256_file(CLASSIFICATIONS_PATH) != results["artifacts"][
            "classifications_sha256"
        ]:
            errors.append("classifications identity mismatch")
        if sha256_file(SOURCE_MANIFEST_PATH) != results["artifacts"][
            "source_manifest_sha256"
        ]:
            errors.append("source manifest identity mismatch")
        if sha256_file(Path(__file__)) != results["artifacts"]["study_py_sha256"]:
            errors.append("study implementation identity mismatch")
        with CLASSIFICATIONS_PATH.open(
            "r", encoding="utf-8", newline=""
        ) as handle:
            classification_rows = list(csv.DictReader(handle))
        if len(classification_rows) != SAMPLE_SIZE:
            errors.append("classification row count mismatch")
        if len({row["base_asset"] for row in classification_rows}) != SAMPLE_SIZE:
            errors.append("classification base assets not unique")

    validation = {
        "status": "PASS" if not errors else "FAIL",
        "checked_at_utc": utc_now(),
        "sources_checked": checked_sources,
        "sample_regeneration_valid": not any(
            "sample" in error for error in errors
        ),
        "errors": errors,
    }
    write_json(VALIDATION_PATH, validation)
    print(json.dumps(validation, indent=2))
    if errors:
        raise SystemExit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("select")
    subparsers.add_parser("fetch-index")
    subparsers.add_parser("resolve")
    details = subparsers.add_parser("fetch-details")
    details.add_argument("--limit", type=int, default=12)
    details.add_argument("--delay-seconds", type=float, default=8.0)
    github = subparsers.add_parser("fetch-github")
    github.add_argument("--limit", type=int, default=60)
    goplus = subparsers.add_parser("fetch-goplus")
    goplus.add_argument("--limit", type=int, default=5)
    goplus.add_argument("--delay-seconds", type=float, default=6.0)
    subparsers.add_parser("analyze")
    subparsers.add_parser("validate")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "select":
        command_select()
    elif args.command == "fetch-index":
        command_fetch_index()
    elif args.command == "resolve":
        command_resolve()
    elif args.command == "fetch-details":
        command_fetch_details(args.limit, args.delay_seconds)
    elif args.command == "fetch-github":
        command_fetch_github(args.limit)
    elif args.command == "fetch-goplus":
        command_fetch_goplus(args.limit, args.delay_seconds)
    elif args.command == "analyze":
        command_analyze()
    elif args.command == "validate":
        command_validate()
    else:
        raise AssertionError(args.command)


if __name__ == "__main__":
    main()
