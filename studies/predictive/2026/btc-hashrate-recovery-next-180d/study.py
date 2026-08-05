from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import statistics
from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
BASELINE_COMMIT = "60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92"
PARENT_CACHE = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-multifactor-valuation-range/2026-07-23-v3"
RAW_PATH = PARENT_CACHE / "raw" / "coinmetrics-btc.json"
PARENT_MANIFEST_PATH = PARENT_CACHE / "source-manifest.json"
EXPECTED_RAW_SHA = "a3db438f73d903d22a4260be36b85da784e2d3a5f5122b62ea21199b870f874d"
EXPECTED_PARENT_MANIFEST_SHA = "2cdd23b899ff2e9c8917a300a1a3cbe205e6e228a977f55dc874416d5fd72310"
EXPECTED_START = date(2010, 7, 18)
EXPECTED_END = date(2026, 7, 21)
HASH_SHORT = 30
HASH_LONG = 60
PRICE_SHORT = 10
PRICE_LONG = 20
TARGET_START_LAG = 2
TARGET_END_LAG = 182
TARGET_DAYS = 180
BOOTSTRAP_DRAWS = 5000
BOOTSTRAP_BLOCK_DAYS = 180
BOOTSTRAP_SEED = 20260723
PREDICTOR_ID = "RESEARCH_BTC_HASHRATE_SMA30_60_RECOVERY_NEXT180D_2026"

PUBLICATION_DATE = date(2019, 10, 30)
PRE_PUBLICATION_PHASE = "pre_publication_replay"
POST_PUBLICATION_PHASE = "post_publication_replay"
PHASES = {
    PRE_PUBLICATION_PHASE: (date(2010, 9, 16), PUBLICATION_DATE),
    POST_PUBLICATION_PHASE: (PUBLICATION_DATE, date(2026, 1, 21)),
}
PRIOR_PHASE = {POST_PUBLICATION_PHASE: PRE_PUBLICATION_PHASE}
PHASE_SEED_OFFSET = {PRE_PUBLICATION_PHASE: 0, POST_PUBLICATION_PHASE: 100_000}
PHASE_ERAS = {
    PRE_PUBLICATION_PHASE: (
        ("pre_2012_halving", date(2010, 9, 16), date(2012, 11, 28)),
        ("2012_to_2016_halving", date(2012, 11, 28), date(2016, 7, 9)),
        ("2016_halving_to_publication", date(2016, 7, 9), PUBLICATION_DATE),
    ),
    POST_PUBLICATION_PHASE: (
        ("publication_to_2024_halving", PUBLICATION_DATE, date(2024, 4, 20)),
        ("post_2024_halving", date(2024, 4, 20), date(2026, 1, 21)),
    ),
}
GATES = {
    PRE_PUBLICATION_PHASE: {
        "minimum_hash_events": 12,
        "minimum_hash_clusters": 6,
        "minimum_hash_clusters_per_era": 2,
        "minimum_price_clusters_per_era": 2,
        "minimum_hit_rate": 0.60,
        "minimum_mean_simple_excess": 0.10,
        "minimum_bootstrap_vs_each": 0.80,
    },
    POST_PUBLICATION_PHASE: {
        "minimum_hash_clusters": 4,
        "minimum_hash_clusters_per_era": 2,
        "minimum_price_clusters_per_era": 2,
        "minimum_hit_rate": 0.60,
        "minimum_mean_simple_excess": 0.10,
        "minimum_bootstrap_vs_each": 0.80,
    },
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_path(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_digest(value: object) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def stable_payload(value: dict[str, Any]) -> dict[str, Any]:
    return {key: item for key, item in value.items() if key not in {"generated_at_utc", "content_digest"}}


def write_json(path: Path, value: dict[str, Any]) -> None:
    payload = dict(value)
    payload["content_digest"] = canonical_digest(stable_payload(payload))
    path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(
        payload, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False
    ) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(serialized)


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def verify_self_digest(value: dict[str, Any], label: str) -> None:
    if value.get("content_digest") != canonical_digest(stable_payload(value)):
        raise RuntimeError(f"{label} content digest mismatch")


def requirements_path() -> Path:
    return HERE.parents[3] / "requirements.txt"


def command_checkpoint(_args: argparse.Namespace) -> None:
    output = HERE / "checkpoint.json"
    evidence_names = [
        output,
        *[
            HERE / name
            for phase in PHASES
            for name in (
                f"source_manifest_{phase}.json",
                f"preflight_{phase}.json",
                f"pre_result_lock_{phase}.json",
                f"{phase}.json",
                f"{phase}_replay.json",
                f"{phase}_gate.json",
            )
        ],
    ]
    if any(path.exists() for path in evidence_names):
        raise RuntimeError("checkpoint or phase evidence already exists; refusing overwrite")
    frozen = ["README.md", "sources.md", "preregistration.md", "study.py"]
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "baseline_commit": BASELINE_COMMIT,
        "research_kind": "PREDICTIVE",
        "predictor_id": PREDICTOR_ID,
        "question": (
            "Does a daily BTC HashRate SMA30 upward cross of SMA60 predict a superior "
            "next-180-day BTC return versus PriceUSD SMA10/20 recovery events and "
            "unconditional 180-day holding?"
        ),
        "primary_hypothesis": (
            "HashRate SMA30(t) > SMA60(t) after SMA30(t-1) <= SMA60(t-1), using only "
            "complete, contiguous UTC daily windows without interpolation"
        ),
        "comparators": [
            "PriceUSD SMA10/20 upward-cross event baseline only; not an H-to-P test",
            "every eligible reference day unconditional 180-day return",
        ],
        "target": {
            "availability": "complete day t is conservatively evaluable on date t+2",
            "anchor": "PriceUSD at t+2",
            "end": "PriceUSD at t+182",
            "horizon_days": TARGET_DAYS,
            "outputs": ["simple_return", "log_return"],
            "interpretation": "predictive reference-price label, never executable PnL",
        },
        "publication_date": PUBLICATION_DATE.isoformat(),
        "phases": {name: [start.isoformat(), end.isoformat()] for name, (start, end) in PHASES.items()},
        "phase_eras": {
            phase: [
                {"name": name, "start": start.isoformat(), "end_exclusive": end.isoformat()}
                for name, start, end in eras
            ]
            for phase, eras in PHASE_ERAS.items()
        },
        "statistics": {
            "event_clusters": (
                "connected components of overlapping [t+2,t+182] target intervals; "
                "fixed-horizon equivalence is consecutive reference-date gap <=180 days"
            ),
            "cluster_era_assignment": "era containing the cluster's first reference date",
            "cluster_outcome": "arithmetic mean of member event outcomes",
            "point_weighting": "fixed eras equal-weighted; clusters equal-weighted within era",
            "weighted_median": "lower weighted median (first value reaching cumulative weight 0.5)",
            "hit_rate": "era-equal weighted share of clusters with positive mean simple return",
            "baseline_era_match": "price and unconditional baselines use candidate-covered fixed eras",
            "bootstrap_draws": BOOTSTRAP_DRAWS,
            "bootstrap_seed": BOOTSTRAP_SEED,
            "phase_seed_offsets": PHASE_SEED_OFFSET,
            "candidate_price_bootstrap": "resample clusters independently within each fixed era",
            "unconditional_block_days": BOOTSTRAP_BLOCK_DAYS,
            "unconditional_bootstrap": (
                "resample circular 180-day blocks independently within each fixed era"
            ),
            "best_cluster_removal": (
                "remove the highest-simple-return candidate cluster, delete price clusters and "
                "unconditional labels whose full target intervals overlap it, then rematch eras"
            ),
        },
        "gates": GATES,
        "source": {
            "raw_path": str(RAW_PATH),
            "raw_sha256": EXPECTED_RAW_SHA,
            "parent_manifest_path": str(PARENT_MANIFEST_PATH),
            "parent_manifest_sha256": EXPECTED_PARENT_MANIFEST_SHA,
            "vintage": "CURRENT_VINTAGE_NOT_POINT_IN_TIME",
        },
        "frozen_file_sha256": {name: sha256_path(HERE / name) for name in frozen},
        "pre_checkpoint_attempts_sha256": sha256_path(HERE / "attempts.md"),
        "research_requirements_sha256": sha256_path(requirements_path()),
        "environment": {"python": platform.python_version()},
        "framework_decision": (
            "standard-library rolling means, event grouping and deterministic bootstrap are "
            "small and auditable; no new third-party dependency is introduced"
        ),
        "stage_open_rule": (
            "post_publication_replay can open only after pre_publication_replay gate PASS"
        ),
        "known_exposure": (
            "all history is current-vintage and broadly exposed; phases are sequential replays, "
            "not untouched holdouts, and sealing only prevents within-question tuning"
        ),
        "claim_limit": (
            "even two PASS gates support only a historical predictive screen; a separately "
            "frozen, sufficient set of future untouched events is required before any "
            "stronger claim"
        ),
        "product_effects": "NONE",
    }
    write_json(output, payload)
    print(json.dumps({"content_digest": read_json(output)["content_digest"]}))


def assert_checkpoint() -> dict[str, Any]:
    checkpoint = read_json(HERE / "checkpoint.json")
    verify_self_digest(checkpoint, "checkpoint")
    expected_rules = {
        "baseline_commit": BASELINE_COMMIT,
        "research_kind": "PREDICTIVE",
        "predictor_id": PREDICTOR_ID,
        "publication_date": PUBLICATION_DATE.isoformat(),
        "phases": {
            name: [start.isoformat(), end.isoformat()]
            for name, (start, end) in PHASES.items()
        },
        "gates": GATES,
        "product_effects": "NONE",
    }
    if any(checkpoint.get(key) != value for key, value in expected_rules.items()):
        raise RuntimeError("checkpoint rule identity mismatch")
    if checkpoint.get("target") != {
        "availability": "complete day t is conservatively evaluable on date t+2",
        "anchor": "PriceUSD at t+2",
        "end": "PriceUSD at t+182",
        "horizon_days": TARGET_DAYS,
        "outputs": ["simple_return", "log_return"],
        "interpretation": "predictive reference-price label, never executable PnL",
    }:
        raise RuntimeError("checkpoint target identity mismatch")
    statistics_rules = checkpoint.get("statistics", {})
    if (
        statistics_rules.get("bootstrap_draws") != BOOTSTRAP_DRAWS
        or statistics_rules.get("bootstrap_seed") != BOOTSTRAP_SEED
        or statistics_rules.get("phase_seed_offsets") != PHASE_SEED_OFFSET
        or statistics_rules.get("unconditional_block_days") != BOOTSTRAP_BLOCK_DAYS
    ):
        raise RuntimeError("checkpoint statistical identity mismatch")
    source = checkpoint.get("source", {})
    if (
        source.get("raw_path") != str(RAW_PATH)
        or source.get("raw_sha256") != EXPECTED_RAW_SHA
        or source.get("parent_manifest_path") != str(PARENT_MANIFEST_PATH)
        or source.get("parent_manifest_sha256") != EXPECTED_PARENT_MANIFEST_SHA
        or source.get("vintage") != "CURRENT_VINTAGE_NOT_POINT_IN_TIME"
    ):
        raise RuntimeError("checkpoint source identity mismatch")
    frozen = checkpoint.get("frozen_file_sha256")
    expected_frozen_names = {"README.md", "sources.md", "preregistration.md", "study.py"}
    if not isinstance(frozen, dict) or set(frozen) != expected_frozen_names:
        raise RuntimeError("checkpoint frozen-file set mismatch")
    for name, expected in frozen.items():
        if sha256_path(HERE / name) != expected:
            raise RuntimeError(f"frozen file changed: {name}")
    if checkpoint.get("research_requirements_sha256") != sha256_path(requirements_path()):
        raise RuntimeError("research requirements identity mismatch")
    return checkpoint


def prior_bundle(phase: str) -> dict[str, Any] | None:
    prior = PRIOR_PHASE.get(phase)
    if prior is None:
        return None
    checkpoint = assert_checkpoint()
    paths = {
        "result": HERE / f"{prior}.json",
        "replay": HERE / f"{prior}_replay.json",
        "gate": HERE / f"{prior}_gate.json",
        "manifest": HERE / f"source_manifest_{prior}.json",
        "preflight": HERE / f"preflight_{prior}.json",
        "lock": HERE / f"pre_result_lock_{prior}.json",
    }
    if not all(path.exists() for path in paths.values()):
        raise RuntimeError(f"{phase} remains sealed: incomplete {prior} bundle")
    values = {name: read_json(path) for name, path in paths.items()}
    for name, value in values.items():
        verify_self_digest(value, f"{prior} {name}")
        if value.get("phase") != prior:
            raise RuntimeError(f"{prior} {name} phase mismatch")

    expected_checkpoint_sha = sha256_path(HERE / "checkpoint.json")
    expected_study_sha = sha256_path(Path(__file__))
    common = {
        "checkpoint_sha256": expected_checkpoint_sha,
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": expected_study_sha,
        "prior_phase_bundle": None,
    }
    for name, value in values.items():
        for key, expected in common.items():
            if value.get(key) != expected:
                raise RuntimeError(f"{prior} {name} identity mismatch for {key}")

    manifest_path = paths["manifest"]
    manifest = values["manifest"]
    expected_boundary = {
        "start": PHASES[prior][0].isoformat(),
        "end_exclusive": PHASES[prior][1].isoformat(),
    }
    if manifest.get("phase_boundary") != expected_boundary:
        raise RuntimeError(f"{prior} manifest phase boundary mismatch")
    entry = parent_source_entry()
    if manifest.get("source") != expected_manifest_source(entry):
        raise RuntimeError(f"{prior} manifest source mismatch")
    if manifest.get("source_identity_digest") != source_identity_digest(entry, prior):
        raise RuntimeError(f"{prior} manifest source digest mismatch")
    if manifest.get("evidence_design") != "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT":
        raise RuntimeError(f"{prior} manifest evidence-design mismatch")

    preflight_path = paths["preflight"]
    preflight = values["preflight"]
    if (
        preflight.get("manifest_sha256") != sha256_path(manifest_path)
        or preflight.get("manifest_content_digest") != manifest["content_digest"]
        or preflight.get("source_identity_digest") != manifest.get("source_identity_digest")
        or preflight.get("product_effects") != "NONE"
    ):
        raise RuntimeError(f"{prior} preflight/manifest binding mismatch")

    lock_path = paths["lock"]
    lock = values["lock"]
    if (
        lock.get("manifest_sha256") != sha256_path(manifest_path)
        or lock.get("manifest_content_digest") != manifest["content_digest"]
        or lock.get("preflight_sha256") != sha256_path(preflight_path)
        or lock.get("preflight_content_digest") != preflight["content_digest"]
        or lock.get("source_identity_digest") != manifest.get("source_identity_digest")
        or lock.get("rule_state") != "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION"
    ):
        raise RuntimeError(f"{prior} lock internal binding mismatch")

    result = values["result"]
    replay = values["replay"]
    expected_evidence = {
        "manifest_sha256": sha256_path(manifest_path),
        "manifest_content_digest": manifest["content_digest"],
        "preflight_sha256": sha256_path(preflight_path),
        "preflight_content_digest": preflight["content_digest"],
        "pre_result_lock_sha256": sha256_path(lock_path),
        "pre_result_lock_content_digest": lock["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
    }
    for name, value in (("result", result), ("replay", replay)):
        for key, expected in expected_evidence.items():
            if value.get(key) != expected:
                raise RuntimeError(f"{prior} {name} internal binding mismatch for {key}")
        if (
            value.get("research_kind") != "PREDICTIVE"
            or value.get("predictor_id") != PREDICTOR_ID
            or value.get("publication_date") != PUBLICATION_DATE.isoformat()
            or value.get("evidence_design") != "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT"
            or value.get("data_vintage") != "CURRENT_VINTAGE_NOT_POINT_IN_TIME"
            or value.get("product_effects") != "NONE"
        ):
            raise RuntimeError(f"{prior} {name} rule identity mismatch")
    if result.get("content_digest") != replay.get("content_digest"):
        raise RuntimeError(f"{prior} replay semantic mismatch")
    if result.get("observations_digest") != replay.get("observations_digest"):
        raise RuntimeError(f"{prior} replay observation mismatch")

    gate = values["gate"]
    for key, expected in expected_evidence.items():
        if gate.get(key) != expected:
            raise RuntimeError(f"{prior} gate internal binding mismatch for {key}")
    if gate.get("input_sha256") != sha256_path(paths["result"]) or gate.get(
        "input_content_digest"
    ) != result.get("content_digest"):
        raise RuntimeError(f"{prior} result/gate binding mismatch")
    if gate.get("replay_sha256") != sha256_path(paths["replay"]) or gate.get(
        "replay_content_digest"
    ) != replay.get("content_digest"):
        raise RuntimeError(f"{prior} replay/gate binding mismatch")
    if gate.get("observations_digest") != result.get("observations_digest"):
        raise RuntimeError(f"{prior} gate observation binding mismatch")
    sufficiency = gate.get("sufficiency_checks")
    evidence = gate.get("evidence_checks")
    if (
        gate.get("status") != "PASS"
        or gate.get("qualification_status") != "PASSED_PRE_PUBLICATION_REPLAY_GATE"
        or not gate.get("next_phase_authorized")
        or gate.get("thresholds") != GATES[prior]
        or not isinstance(sufficiency, dict)
        or not sufficiency
        or not all(value is True for value in sufficiency.values())
        or not isinstance(evidence, dict)
        or not evidence
        or not all(value is True for value in evidence.values())
        or gate.get("failed_sufficiency_checks") != []
        or gate.get("failed_evidence_checks") != []
        or gate.get("historical_screen_only") is not True
        or gate.get("future_untouched_evidence_required") is not True
        or gate.get("live_candidate") is not False
        or gate.get("product_effects") != "NONE"
    ):
        raise RuntimeError(f"{phase} remains sealed: {prior} gate did not pass")

    artifacts = {
        name: {
            "sha256": sha256_path(paths[name]),
            "content_digest": values[name]["content_digest"],
        }
        for name in sorted(paths)
    }
    return {"phase": prior, "artifacts": artifacts}


def parent_source_entry() -> dict[str, Any]:
    if sha256_path(PARENT_MANIFEST_PATH) != EXPECTED_PARENT_MANIFEST_SHA:
        raise RuntimeError("parent source manifest identity mismatch")
    parent = json.loads(PARENT_MANIFEST_PATH.read_text(encoding="utf-8"))
    entries = [item for item in parent.get("files", []) if item.get("filename") == "coinmetrics-btc.json"]
    if len(entries) != 1 or entries[0].get("sha256") != EXPECTED_RAW_SHA:
        raise RuntimeError("parent source manifest lacks the expected raw object")
    if sha256_path(RAW_PATH) != EXPECTED_RAW_SHA:
        raise RuntimeError("Coin Metrics raw source identity mismatch")
    return entries[0]


def expected_manifest_source(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": "Coin Metrics Community API current-vintage cache reuse",
        "url": entry["url"],
        "path": str(RAW_PATH),
        "sha256": EXPECTED_RAW_SHA,
        "bytes": RAW_PATH.stat().st_size,
        "acquired_at_utc": entry["acquired_at_utc"],
        "parent_manifest_path": str(PARENT_MANIFEST_PATH),
        "parent_manifest_sha256": EXPECTED_PARENT_MANIFEST_SHA,
    }


def source_identity_digest(entry: dict[str, Any], phase: str) -> str:
    start, end = PHASES[phase]
    return canonical_digest(
        {
            "entry": entry,
            "raw_sha256": EXPECTED_RAW_SHA,
            "parent_manifest_sha256": EXPECTED_PARENT_MANIFEST_SHA,
            "phase": phase,
            "phase_boundary": [start.isoformat(), end.isoformat()],
            "vintage": "CURRENT_VINTAGE_NOT_POINT_IN_TIME",
        }
    )


def command_manifest(args: argparse.Namespace) -> None:
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    output = HERE / f"source_manifest_{args.phase}.json"
    downstream = (
        f"preflight_{args.phase}.json",
        f"pre_result_lock_{args.phase}.json",
        f"{args.phase}.json",
        f"{args.phase}_replay.json",
        f"{args.phase}_gate.json",
    )
    if output.exists() or any((HERE / name).exists() for name in downstream):
        raise RuntimeError("phase source/evidence already exists; refusing overwrite")
    entry = parent_source_entry()
    start, end = PHASES[args.phase]
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior,
        "phase_boundary": {"start": start.isoformat(), "end_exclusive": end.isoformat()},
        "source": expected_manifest_source(entry),
        "source_identity_digest": source_identity_digest(entry, args.phase),
        "evidence_design": "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT",
        "product_effects": "NONE",
    }
    write_json(output, payload)
    print(json.dumps({"phase": args.phase, "content_digest": read_json(output)["content_digest"]}))


def verify_manifest(phase: str) -> dict[str, Any]:
    manifest = read_json(HERE / f"source_manifest_{phase}.json")
    verify_self_digest(manifest, f"{phase} manifest")
    checkpoint = assert_checkpoint()
    expected = {
        "phase": phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior_bundle(phase),
    }
    for key, value in expected.items():
        if manifest.get(key) != value:
            raise RuntimeError(f"manifest mismatch for {key}")
    entry = parent_source_entry()
    start, end = PHASES[phase]
    if manifest.get("phase_boundary") != {
        "start": start.isoformat(),
        "end_exclusive": end.isoformat(),
    }:
        raise RuntimeError("manifest phase boundary mismatch")
    if manifest.get("source") != expected_manifest_source(entry):
        raise RuntimeError("manifest source identity mismatch")
    if manifest.get("source_identity_digest") != source_identity_digest(entry, phase):
        raise RuntimeError("manifest source digest mismatch")
    if manifest.get("evidence_design") != "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT":
        raise RuntimeError("manifest evidence-design mismatch")
    return manifest


def parse_source() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    payload = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    raw_rows = payload.get("data")
    if not isinstance(raw_rows, list):
        raise RuntimeError("Coin Metrics source lacks data rows")
    rows: list[dict[str, Any]] = []
    invalid = 0
    for raw in raw_rows:
        try:
            when = date.fromisoformat(str(raw["time"])[:10])
            hash_rate = float(raw["HashRate"])
            price = float(raw["PriceUSD"])
        except (KeyError, TypeError, ValueError):
            invalid += 1
            continue
        if not math.isfinite(hash_rate) or not math.isfinite(price) or hash_rate <= 0 or price <= 0:
            invalid += 1
            continue
        rows.append({"date": when, "hash_rate": hash_rate, "price": price})
    rows.sort(key=lambda item: item["date"])
    duplicate_dates = len(rows) - len({item["date"] for item in rows})
    missing: list[date] = []
    if rows:
        cursor = rows[0]["date"]
        by_date = {item["date"] for item in rows}
        while cursor <= rows[-1]["date"]:
            if cursor not in by_date:
                missing.append(cursor)
            cursor += timedelta(days=1)
    quality = {
        "raw_rows": len(raw_rows),
        "valid_rows": len(rows),
        "invalid_rows": invalid,
        "duplicate_dates": duplicate_dates,
        "missing_calendar_days": len(missing),
        "coverage_matches_expected": bool(
            rows and rows[0]["date"] == EXPECTED_START and rows[-1]["date"] == EXPECTED_END
        ),
        "source_sha256": sha256_path(RAW_PATH),
    }
    quality["status"] = "PASS" if (
        invalid == 0
        and duplicate_dates == 0
        and not missing
        and len(rows) == 5848
        and rows[0]["date"] == EXPECTED_START
        and rows[-1]["date"] == EXPECTED_END
    ) else "FAIL"
    return rows, quality


def rolling_mean(values: list[float], window: int) -> list[float | None]:
    output: list[float | None] = [None] * len(values)
    total = 0.0
    for index, value in enumerate(values):
        total += value
        if index >= window:
            total -= values[index - window]
        if index + 1 >= window:
            output[index] = total / window
    return output


def upward_crosses(short: list[float | None], long: list[float | None]) -> list[int]:
    indices: list[int] = []
    for index in range(1, len(short)):
        current_short, current_long = short[index], long[index]
        prior_short, prior_long = short[index - 1], long[index - 1]
        if None in (current_short, current_long, prior_short, prior_long):
            continue
        if float(prior_short) <= float(prior_long) and float(current_short) > float(current_long):
            indices.append(index)
    return indices


def phase_indices(rows: list[dict[str, Any]], phase: str) -> tuple[list[int], list[int], list[int]]:
    if phase not in PHASES:
        raise RuntimeError(f"unknown phase: {phase}")
    hashes = [float(item["hash_rate"]) for item in rows]
    prices = [float(item["price"]) for item in rows]
    hash_events = upward_crosses(rolling_mean(hashes, HASH_SHORT), rolling_mean(hashes, HASH_LONG))
    price_events = upward_crosses(rolling_mean(prices, PRICE_SHORT), rolling_mean(prices, PRICE_LONG))
    start, end = PHASES[phase]

    def eligible(index: int) -> bool:
        reference = rows[index]["date"]
        return (
            start <= reference < end
            and index >= HASH_LONG - 1
            and rows[index - HASH_LONG + 1]["date"]
            == reference - timedelta(days=HASH_LONG - 1)
            and index + TARGET_END_LAG < len(rows)
            and rows[index + TARGET_END_LAG]["date"] == reference + timedelta(days=TARGET_END_LAG)
        )

    candidate = [index for index in hash_events if eligible(index)]
    price = [index for index in price_events if eligible(index)]
    unconditional = [
        index for index in range(max(HASH_LONG, PRICE_LONG), len(rows)) if eligible(index)
    ]
    return candidate, price, unconditional


def cluster_indices(indices: list[int], rows: list[dict[str, Any]]) -> list[list[int]]:
    clusters: list[list[int]] = []
    for index in indices:
        if not clusters:
            clusters.append([index])
            continue
        prior_date = rows[clusters[-1][-1]]["date"]
        if (rows[index]["date"] - prior_date).days <= TARGET_DAYS:
            clusters[-1].append(index)
        else:
            clusters.append([index])
    return clusters


def era_name(when: date, phase: str) -> str:
    if phase not in PHASE_ERAS:
        raise RuntimeError(f"unknown phase: {phase}")
    matches = [name for name, start, end in PHASE_ERAS[phase] if start <= when < end]
    if len(matches) != 1:
        raise RuntimeError(f"date does not map to exactly one fixed era: {when} ({phase})")
    return matches[0]


def phase_era_names(phase: str) -> list[str]:
    return [name for name, _start, _end in PHASE_ERAS[phase]]


def cluster_count_by_era(indices: list[int], rows: list[dict[str, Any]], phase: str) -> dict[str, int]:
    counts = {name: 0 for name in phase_era_names(phase)}
    for cluster in cluster_indices(indices, rows):
        counts[era_name(rows[cluster[0]]["date"], phase)] += 1
    return counts


def event_count_by_era(indices: list[int], rows: list[dict[str, Any]], phase: str) -> dict[str, int]:
    counts = {name: 0 for name in phase_era_names(phase)}
    for index in indices:
        counts[era_name(rows[index]["date"], phase)] += 1
    return counts


def command_preflight(args: argparse.Namespace) -> None:
    if any((HERE / name).exists() for name in (
        f"preflight_{args.phase}.json",
        f"pre_result_lock_{args.phase}.json",
        f"{args.phase}.json",
        f"{args.phase}_replay.json",
        f"{args.phase}_gate.json",
    )):
        raise RuntimeError("phase already locked or scored; refusing preflight overwrite")
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    manifest = verify_manifest(args.phase)
    rows, quality = parse_source()
    candidate, price, unconditional = phase_indices(rows, args.phase)
    diagnostics = {
        "hash_event_count": len(candidate),
        "hash_overlap_clusters": len(cluster_indices(candidate, rows)),
        "hash_event_count_by_fixed_era": event_count_by_era(candidate, rows, args.phase),
        "hash_cluster_count_by_fixed_era": cluster_count_by_era(candidate, rows, args.phase),
        "price_event_count": len(price),
        "price_overlap_clusters": len(cluster_indices(price, rows)),
        "price_event_count_by_fixed_era": event_count_by_era(price, rows, args.phase),
        "price_cluster_count_by_fixed_era": cluster_count_by_era(price, rows, args.phase),
        "unconditional_reference_days": len(unconditional),
        "unconditional_reference_count_by_fixed_era": event_count_by_era(
            unconditional, rows, args.phase
        ),
        "contains_event_dates": False,
        "contains_outcome_summary": False,
    }
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{args.phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior,
        "data_quality": quality,
        "predictor_only_diagnostics": diagnostics,
        "product_effects": "NONE",
    }
    write_json(HERE / f"preflight_{args.phase}.json", payload)
    print(json.dumps({"quality": quality, "diagnostics": diagnostics}))
    if quality["status"] != "PASS":
        raise RuntimeError("source data quality failed")


def command_lock(args: argparse.Namespace) -> None:
    output = HERE / f"pre_result_lock_{args.phase}.json"
    if output.exists() or any(
        (HERE / name).exists()
        for name in (f"{args.phase}.json", f"{args.phase}_replay.json", f"{args.phase}_gate.json")
    ):
        raise RuntimeError("phase evidence exists; refusing lock overwrite")
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    manifest = verify_manifest(args.phase)
    preflight_path = HERE / f"preflight_{args.phase}.json"
    preflight = read_json(preflight_path)
    verify_self_digest(preflight, f"{args.phase} preflight")
    expected = {
        "phase": args.phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{args.phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior,
    }
    for key, value in expected.items():
        if preflight.get(key) != value:
            raise RuntimeError(f"preflight mismatch for {key}")
    if preflight.get("data_quality", {}).get("status") != "PASS":
        raise RuntimeError("cannot lock failed data")
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        **expected,
        "preflight_sha256": sha256_path(preflight_path),
        "preflight_content_digest": preflight["content_digest"],
        "rule_state": "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION",
        "product_effects": "NONE",
    }
    write_json(output, payload)
    print(json.dumps({"phase": args.phase, "content_digest": read_json(output)["content_digest"]}))


def verify_preflight(phase: str, manifest: dict[str, Any]) -> dict[str, Any]:
    checkpoint = assert_checkpoint()
    path = HERE / f"preflight_{phase}.json"
    preflight = read_json(path)
    verify_self_digest(preflight, f"{phase} preflight")
    expected = {
        "phase": phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior_bundle(phase),
    }
    for key, value in expected.items():
        if preflight.get(key) != value:
            raise RuntimeError(f"preflight mismatch for {key}")
    if preflight.get("product_effects") != "NONE":
        raise RuntimeError("preflight product-effect mismatch")
    return preflight


def validate_lock(phase: str, manifest: dict[str, Any]) -> dict[str, Any]:
    checkpoint = assert_checkpoint()
    path = HERE / f"pre_result_lock_{phase}.json"
    lock = read_json(path)
    verify_self_digest(lock, f"{phase} lock")
    expected = {
        "phase": phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior_bundle(phase),
        "source_identity_digest": manifest["source_identity_digest"],
    }
    for key, value in expected.items():
        if lock.get(key) != value:
            raise RuntimeError(f"lock mismatch for {key}")
    preflight_path = HERE / f"preflight_{phase}.json"
    preflight = verify_preflight(phase, manifest)
    if lock.get("preflight_sha256") != sha256_path(preflight_path) or lock.get("preflight_content_digest") != preflight["content_digest"]:
        raise RuntimeError("lock/preflight binding mismatch")
    if lock.get("rule_state") != "FROZEN_BEFORE_TARGET_RETURN_COMPUTATION":
        raise RuntimeError("lock rule state mismatch")
    return lock


def outcome_row(index: int, rows: list[dict[str, Any]], phase: str) -> dict[str, Any]:
    reference = rows[index]["date"]
    start_index = index + TARGET_START_LAG
    end_index = index + TARGET_END_LAG
    start_price = float(rows[start_index]["price"])
    end_price = float(rows[end_index]["price"])
    ratio = end_price / start_price
    return {
        "reference_date": reference.isoformat(),
        "era": era_name(reference, phase),
        "forecast_available_date": (reference + timedelta(days=2)).isoformat(),
        "target_start_date": rows[start_index]["date"].isoformat(),
        "target_end_date": rows[end_index]["date"].isoformat(),
        "start_price": start_price,
        "end_price": end_price,
        "simple_return": ratio - 1.0,
        "log_return": math.log(ratio),
    }


def mean(values: list[float]) -> float:
    if not values:
        raise RuntimeError("mean requires at least one value")
    return float(sum(values) / len(values))


def rows_to_clusters(event_rows: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    ordered = sorted(event_rows, key=lambda item: item["reference_date"])
    clusters: list[list[dict[str, Any]]] = []
    component_end: date | None = None
    for item in ordered:
        target_start = date.fromisoformat(item["target_start_date"])
        target_end = date.fromisoformat(item["target_end_date"])
        if not clusters or component_end is None or target_start > component_end:
            clusters.append([item])
            component_end = target_end
            continue
        clusters[-1].append(item)
        component_end = max(component_end, target_end)
    return clusters


def materialize_clusters(
    event_rows: list[dict[str, Any]], phase: str, prefix: str
) -> list[dict[str, Any]]:
    materialized: list[dict[str, Any]] = []
    for number, members in enumerate(rows_to_clusters(event_rows), start=1):
        reference_dates = [date.fromisoformat(item["reference_date"]) for item in members]
        target_starts = [date.fromisoformat(item["target_start_date"]) for item in members]
        target_ends = [date.fromisoformat(item["target_end_date"]) for item in members]
        first_reference = min(reference_dates)
        member_eras = sorted({str(item["era"]) for item in members})
        materialized.append(
            {
                "cluster_id": f"{prefix}-{number:03d}",
                "era": era_name(first_reference, phase),
                "member_eras": member_eras,
                "spans_fixed_era_boundary": len(member_eras) > 1,
                "member_count": len(members),
                "reference_start_date": min(reference_dates).isoformat(),
                "reference_end_date": max(reference_dates).isoformat(),
                "target_interval_start_date": min(target_starts).isoformat(),
                "target_interval_end_date": max(target_ends).isoformat(),
                "simple_return": mean([float(item["simple_return"]) for item in members]),
                "log_return": mean([float(item["log_return"]) for item in members]),
                "members": members,
            }
        )
    return materialized


def weighted_lower_median(values_and_weights: list[tuple[float, float]]) -> float:
    if not values_and_weights:
        raise RuntimeError("weighted median requires observations")
    ordered = sorted(values_and_weights, key=lambda item: item[0])
    total = sum(weight for _value, weight in ordered)
    threshold = total * 0.5
    cumulative = 0.0
    for value, weight in ordered:
        cumulative += weight
        if cumulative >= threshold:
            return float(value)
    return float(ordered[-1][0])


def group_by_era(
    items: list[dict[str, Any]], era_names: list[str]
) -> dict[str, list[dict[str, Any]]]:
    allowed = set(era_names)
    groups = {name: [] for name in era_names}
    for item in items:
        item_era = str(item["era"])
        if item_era in allowed:
            groups[item_era].append(item)
    return groups


def weighted_summary(items: list[dict[str, Any]], era_names: list[str]) -> dict[str, Any]:
    groups = group_by_era(items, era_names)
    missing = [name for name, values in groups.items() if not values]
    era_summaries: dict[str, dict[str, Any]] = {}
    for name, values in groups.items():
        if not values:
            era_summaries[name] = {"observations": 0}
            continue
        simple = [float(item["simple_return"]) for item in values]
        logs = [float(item["log_return"]) for item in values]
        era_summaries[name] = {
            "observations": len(values),
            "mean_simple_return": mean(simple),
            "median_simple_return": float(statistics.median(simple)),
            "mean_log_return": mean(logs),
            "median_log_return": float(statistics.median(logs)),
            "positive_hit_rate": sum(value > 0 for value in simple) / len(simple),
        }
    if not era_names or missing:
        return {
            "complete_era_match": False,
            "requested_eras": era_names,
            "missing_eras": missing,
            "observations": sum(len(values) for values in groups.values()),
            "era_summaries": era_summaries,
            "weighted_mean_simple_return": None,
            "weighted_median_simple_return": None,
            "weighted_mean_log_return": None,
            "weighted_median_log_return": None,
            "weighted_positive_hit_rate": None,
        }

    era_weight = 1.0 / len(era_names)
    simple_weighted: list[tuple[float, float]] = []
    log_weighted: list[tuple[float, float]] = []
    for name in era_names:
        values = groups[name]
        item_weight = era_weight / len(values)
        simple_weighted.extend(
            (float(item["simple_return"]), item_weight) for item in values
        )
        log_weighted.extend((float(item["log_return"]), item_weight) for item in values)
    return {
        "complete_era_match": True,
        "requested_eras": era_names,
        "missing_eras": [],
        "observations": sum(len(values) for values in groups.values()),
        "era_summaries": era_summaries,
        "weighted_mean_simple_return": sum(value * weight for value, weight in simple_weighted),
        "weighted_median_simple_return": weighted_lower_median(simple_weighted),
        "weighted_mean_log_return": sum(value * weight for value, weight in log_weighted),
        "weighted_median_log_return": weighted_lower_median(log_weighted),
        "weighted_positive_hit_rate": sum(
            weight for value, weight in simple_weighted if value > 0
        ),
    }


def subtract(left: Any, right: Any) -> float | None:
    if not isinstance(left, (int, float)) or isinstance(left, bool):
        return None
    if not isinstance(right, (int, float)) or isinstance(right, bool):
        return None
    return float(left - right)


def matched_metrics(
    candidate_clusters: list[dict[str, Any]],
    price_clusters: list[dict[str, Any]],
    unconditional_rows: list[dict[str, Any]],
    phase: str,
) -> dict[str, Any]:
    covered_eras = [
        name
        for name in phase_era_names(phase)
        if any(item["era"] == name for item in candidate_clusters)
    ]
    candidate = weighted_summary(candidate_clusters, covered_eras)
    price = weighted_summary(price_clusters, covered_eras)
    unconditional = weighted_summary(unconditional_rows, covered_eras)
    return {
        "candidate_covered_fixed_eras": covered_eras,
        "candidate": candidate,
        "price_cross_baseline": price,
        "unconditional_baseline": unconditional,
        "candidate_mean_simple_excess_vs_price": subtract(
            candidate["weighted_mean_simple_return"], price["weighted_mean_simple_return"]
        ),
        "candidate_mean_simple_excess_vs_unconditional": subtract(
            candidate["weighted_mean_simple_return"],
            unconditional["weighted_mean_simple_return"],
        ),
        "candidate_mean_log_excess_vs_price": subtract(
            candidate["weighted_mean_log_return"], price["weighted_mean_log_return"]
        ),
        "candidate_mean_log_excess_vs_unconditional": subtract(
            candidate["weighted_mean_log_return"],
            unconditional["weighted_mean_log_return"],
        ),
    }


def percentile(values: list[float], probability: float) -> float:
    if not values:
        raise RuntimeError("percentile requires observations")
    ordered = sorted(values)
    position = (len(ordered) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    fraction = position - lower
    return float(ordered[lower] * (1.0 - fraction) + ordered[upper] * fraction)


def strict_pair_probability(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        raise RuntimeError("paired probability requires equal non-empty draws")
    return sum(
        left_value > right_value
        for left_value, right_value in zip(left, right, strict=True)
    ) / len(left)


def bootstrap_cluster_mean(
    groups: dict[str, list[dict[str, Any]]], era_names: list[str], rng: random.Random
) -> tuple[float, float]:
    era_simple: list[float] = []
    era_log: list[float] = []
    for name in era_names:
        source = groups[name]
        sampled = [source[rng.randrange(len(source))] for _ in range(len(source))]
        era_simple.append(mean([float(item["simple_return"]) for item in sampled]))
        era_log.append(mean([float(item["log_return"]) for item in sampled]))
    return mean(era_simple), mean(era_log)


def circular_context(items: list[dict[str, Any]]) -> dict[str, Any]:
    ordered = sorted(items, key=lambda item: item["reference_date"])
    simple = [float(item["simple_return"]) for item in ordered]
    logs = [float(item["log_return"]) for item in ordered]
    doubled_simple = simple + simple
    doubled_log = logs + logs
    simple_prefix = [0.0]
    log_prefix = [0.0]
    for value in doubled_simple:
        simple_prefix.append(simple_prefix[-1] + value)
    for value in doubled_log:
        log_prefix.append(log_prefix[-1] + value)
    return {
        "size": len(simple),
        "simple_prefix": simple_prefix,
        "log_prefix": log_prefix,
    }


def bootstrap_circular_block_mean(context: dict[str, Any], rng: random.Random) -> tuple[float, float]:
    size = int(context["size"])
    if size <= 0:
        raise RuntimeError("circular block bootstrap requires observations")
    simple_prefix = context["simple_prefix"]
    log_prefix = context["log_prefix"]
    remaining = size
    simple_total = 0.0
    log_total = 0.0
    while remaining:
        length = min(BOOTSTRAP_BLOCK_DAYS, remaining)
        start = rng.randrange(size)
        simple_total += simple_prefix[start + length] - simple_prefix[start]
        log_total += log_prefix[start + length] - log_prefix[start]
        remaining -= length
    return simple_total / size, log_total / size


def bootstrap_metrics(
    candidate_clusters: list[dict[str, Any]],
    price_clusters: list[dict[str, Any]],
    unconditional_rows: list[dict[str, Any]],
    phase: str,
    covered_eras: list[str],
) -> dict[str, Any]:
    candidate_groups = group_by_era(candidate_clusters, covered_eras)
    price_groups = group_by_era(price_clusters, covered_eras)
    unconditional_groups = group_by_era(unconditional_rows, covered_eras)
    missing = {
        "candidate": [name for name, values in candidate_groups.items() if not values],
        "price": [name for name, values in price_groups.items() if not values],
        "unconditional": [name for name, values in unconditional_groups.items() if not values],
    }
    if not covered_eras or any(missing.values()):
        return {
            "status": "INCOMPLETE_ERA_MATCH",
            "draws": BOOTSTRAP_DRAWS,
            "seed": BOOTSTRAP_SEED + PHASE_SEED_OFFSET[phase],
            "missing_eras": missing,
            "probability_candidate_simple_gt_price": None,
            "probability_candidate_simple_gt_unconditional": None,
            "probability_candidate_log_gt_price": None,
            "probability_candidate_log_gt_unconditional": None,
        }

    rng = random.Random(BOOTSTRAP_SEED + PHASE_SEED_OFFSET[phase])
    unconditional_contexts = {
        name: circular_context(unconditional_groups[name]) for name in covered_eras
    }
    candidate_simple_draws: list[float] = []
    candidate_log_draws: list[float] = []
    price_simple_draws: list[float] = []
    price_log_draws: list[float] = []
    unconditional_simple_draws: list[float] = []
    unconditional_log_draws: list[float] = []
    for _draw in range(BOOTSTRAP_DRAWS):
        candidate_simple, candidate_log = bootstrap_cluster_mean(
            candidate_groups, covered_eras, rng
        )
        price_simple, price_log = bootstrap_cluster_mean(price_groups, covered_eras, rng)
        unconditional_era_draws = [
            bootstrap_circular_block_mean(unconditional_contexts[name], rng)
            for name in covered_eras
        ]
        unconditional_simple = mean([item[0] for item in unconditional_era_draws])
        unconditional_log = mean([item[1] for item in unconditional_era_draws])
        candidate_simple_draws.append(candidate_simple)
        candidate_log_draws.append(candidate_log)
        price_simple_draws.append(price_simple)
        price_log_draws.append(price_log)
        unconditional_simple_draws.append(unconditional_simple)
        unconditional_log_draws.append(unconditional_log)

    return {
        "status": "COMPLETE",
        "draws": BOOTSTRAP_DRAWS,
        "seed": BOOTSTRAP_SEED + PHASE_SEED_OFFSET[phase],
        "candidate_cluster_resampling": "independent within fixed era",
        "price_cluster_resampling": "independent within fixed era",
        "unconditional_resampling": "circular 180-day blocks within fixed era",
        "candidate_weighted_mean_simple_95_interval": [
            percentile(candidate_simple_draws, 0.025),
            percentile(candidate_simple_draws, 0.975),
        ],
        "candidate_weighted_mean_log_95_interval": [
            percentile(candidate_log_draws, 0.025),
            percentile(candidate_log_draws, 0.975),
        ],
        "probability_candidate_simple_gt_price": strict_pair_probability(
            candidate_simple_draws, price_simple_draws
        ),
        "probability_candidate_simple_gt_unconditional": strict_pair_probability(
            candidate_simple_draws, unconditional_simple_draws
        ),
        "probability_candidate_log_gt_price": strict_pair_probability(
            candidate_log_draws, price_log_draws
        ),
        "probability_candidate_log_gt_unconditional": strict_pair_probability(
            candidate_log_draws, unconditional_log_draws
        ),
    }


def target_intervals_overlap(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_start = date.fromisoformat(
        str(left.get("target_interval_start_date", left.get("target_start_date")))
    )
    left_end = date.fromisoformat(
        str(left.get("target_interval_end_date", left.get("target_end_date")))
    )
    right_start = date.fromisoformat(
        str(right.get("target_interval_start_date", right.get("target_start_date")))
    )
    right_end = date.fromisoformat(
        str(right.get("target_interval_end_date", right.get("target_end_date")))
    )
    return max(left_start, right_start) <= min(left_end, right_end)


def leave_best_cluster_out(
    candidate_clusters: list[dict[str, Any]],
    price_clusters: list[dict[str, Any]],
    unconditional_rows: list[dict[str, Any]],
    phase: str,
) -> dict[str, Any]:
    if not candidate_clusters:
        return {
            "status": "NO_CANDIDATE_CLUSTER",
            "removed_candidate_cluster": None,
            "matched_metrics": matched_metrics([], price_clusters, unconditional_rows, phase),
        }
    best_index = max(
        range(len(candidate_clusters)),
        key=lambda index: (float(candidate_clusters[index]["simple_return"]), -index),
    )
    best = candidate_clusters[best_index]
    remaining_candidate = [
        item for index, item in enumerate(candidate_clusters) if index != best_index
    ]
    remaining_price = [
        item for item in price_clusters if not target_intervals_overlap(item, best)
    ]
    remaining_unconditional = [
        item for item in unconditional_rows if not target_intervals_overlap(item, best)
    ]
    return {
        "status": "COMPLETE" if remaining_candidate else "NO_REMAINING_CANDIDATE_CLUSTER",
        "removed_candidate_cluster": {
            "cluster_id": best["cluster_id"],
            "era": best["era"],
            "simple_return": best["simple_return"],
            "log_return": best["log_return"],
            "target_interval_start_date": best["target_interval_start_date"],
            "target_interval_end_date": best["target_interval_end_date"],
        },
        "removed_price_clusters_due_to_overlap": len(price_clusters) - len(remaining_price),
        "removed_unconditional_labels_due_to_overlap": (
            len(unconditional_rows) - len(remaining_unconditional)
        ),
        "matched_metrics": matched_metrics(
            remaining_candidate, remaining_price, remaining_unconditional, phase
        ),
    }


def calculate_phase_evidence(
    rows: list[dict[str, Any]], phase: str
) -> tuple[dict[str, Any], dict[str, Any], str]:
    candidate_indices, price_indices, unconditional_indices = phase_indices(rows, phase)
    candidate_events = [outcome_row(index, rows, phase) for index in candidate_indices]
    price_events = [outcome_row(index, rows, phase) for index in price_indices]
    unconditional_rows = [outcome_row(index, rows, phase) for index in unconditional_indices]
    candidate_clusters = materialize_clusters(candidate_events, phase, "hash")
    price_clusters = materialize_clusters(price_events, phase, "price")
    matched = matched_metrics(candidate_clusters, price_clusters, unconditional_rows, phase)
    bootstrap = bootstrap_metrics(
        candidate_clusters,
        price_clusters,
        unconditional_rows,
        phase,
        matched["candidate_covered_fixed_eras"],
    )
    leave_best = leave_best_cluster_out(
        candidate_clusters, price_clusters, unconditional_rows, phase
    )
    counts = {
        "hash_events": len(candidate_events),
        "hash_clusters": len(candidate_clusters),
        "price_events": len(price_events),
        "price_clusters": len(price_clusters),
        "unconditional_reference_days": len(unconditional_rows),
        "hash_events_by_fixed_era": {
            name: sum(item["era"] == name for item in candidate_events)
            for name in phase_era_names(phase)
        },
        "hash_clusters_by_fixed_era": {
            name: sum(item["era"] == name for item in candidate_clusters)
            for name in phase_era_names(phase)
        },
        "price_events_by_fixed_era": {
            name: sum(item["era"] == name for item in price_events)
            for name in phase_era_names(phase)
        },
        "price_clusters_by_fixed_era": {
            name: sum(item["era"] == name for item in price_clusters)
            for name in phase_era_names(phase)
        },
        "unconditional_reference_days_by_fixed_era": {
            name: sum(item["era"] == name for item in unconditional_rows)
            for name in phase_era_names(phase)
        },
    }
    metrics = {
        "counts": counts,
        "matched_point_estimates": matched,
        "bootstrap": bootstrap,
        "leave_best_candidate_cluster_out": leave_best,
    }
    event_evidence = {
        "hash_events": candidate_events,
        "hash_overlap_clusters": candidate_clusters,
        "price_cross_events": price_events,
        "price_overlap_clusters": price_clusters,
        "unconditional_labels_retained_in_digest_only": len(unconditional_rows),
    }
    observations_digest = canonical_digest(
        {
            "hash_events": candidate_events,
            "price_cross_events": price_events,
            "unconditional_labels": unconditional_rows,
        }
    )
    return metrics, event_evidence, observations_digest


def expected_result_identity(
    phase: str,
    checkpoint: dict[str, Any],
    manifest: dict[str, Any],
    preflight: dict[str, Any],
    lock: dict[str, Any],
    prior: dict[str, Any] | None,
) -> dict[str, Any]:
    return {
        "phase": phase,
        "checkpoint_sha256": sha256_path(HERE / "checkpoint.json"),
        "checkpoint_content_digest": checkpoint["content_digest"],
        "manifest_sha256": sha256_path(HERE / f"source_manifest_{phase}.json"),
        "manifest_content_digest": manifest["content_digest"],
        "preflight_sha256": sha256_path(HERE / f"preflight_{phase}.json"),
        "preflight_content_digest": preflight["content_digest"],
        "pre_result_lock_sha256": sha256_path(HERE / f"pre_result_lock_{phase}.json"),
        "pre_result_lock_content_digest": lock["content_digest"],
        "source_identity_digest": manifest["source_identity_digest"],
        "study_sha256": sha256_path(Path(__file__)),
        "prior_phase_bundle": prior,
    }


def validate_analysis_output(phase: str, output_name: str) -> Path:
    main_name = f"{phase}.json"
    replay_name = f"{phase}_replay.json"
    if output_name not in {main_name, replay_name}:
        raise RuntimeError(f"output must be {main_name!r} or {replay_name!r}")
    output = HERE / output_name
    main_path = HERE / main_name
    replay_path = HERE / replay_name
    gate_path = HERE / f"{phase}_gate.json"
    if output.exists() or gate_path.exists():
        raise RuntimeError("result or gate already exists; refusing evidence overwrite")
    if output_name == main_name and replay_path.exists():
        raise RuntimeError("orphan replay exists; refusing main-result creation")
    if output_name == replay_name and not main_path.exists():
        raise RuntimeError("main result must exist before deterministic replay")
    return output


def command_analyze(args: argparse.Namespace) -> None:
    output = validate_analysis_output(args.phase, args.output)
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    manifest = verify_manifest(args.phase)
    preflight = verify_preflight(args.phase, manifest)
    lock = validate_lock(args.phase, manifest)
    if preflight.get("data_quality", {}).get("status") != "PASS":
        raise RuntimeError("preflight data quality did not pass")
    rows, quality = parse_source()
    if quality != preflight.get("data_quality") or quality.get("status") != "PASS":
        raise RuntimeError("current source quality differs from the sealed preflight")
    metrics, event_evidence, observations_digest = calculate_phase_evidence(rows, args.phase)
    payload = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        "research_kind": "PREDICTIVE",
        "predictor_id": checkpoint["predictor_id"],
        **expected_result_identity(args.phase, checkpoint, manifest, preflight, lock, prior),
        "publication_date": PUBLICATION_DATE.isoformat(),
        "evidence_design": "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT",
        "data_vintage": "CURRENT_VINTAGE_NOT_POINT_IN_TIME",
        "data_quality": quality,
        "target_interpretation": (
            "PriceUSD[t+2] to PriceUSD[t+182] predictive reference-price label; "
            "not executable PnL and not a trading backtest"
        ),
        "point_weighting": "fixed eras equal-weighted; clusters equal-weighted within era",
        "event_evidence": event_evidence,
        "observations_digest": observations_digest,
        "metrics": metrics,
        "claim_scope": (
            "historical predictive screen only; no tradability, future alpha, product, "
            "capital, or live-trading authorization"
        ),
        "product_effects": "NONE",
    }
    write_json(output, payload)
    written = read_json(output)
    print(
        json.dumps(
            {
                "phase": args.phase,
                "output": args.output,
                "content_digest": written["content_digest"],
                "observations_digest": observations_digest,
            }
        )
    )


def finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def greater(left: Any, right: Any) -> bool:
    return finite_number(left) and finite_number(right) and float(left) > float(right)


def at_least(left: Any, right: Any) -> bool:
    return finite_number(left) and finite_number(right) and float(left) >= float(right)


def result_identity_matches(
    label: str, result: dict[str, Any], expected: dict[str, Any]
) -> None:
    for key, value in expected.items():
        if result.get(key) != value:
            raise RuntimeError(f"{label} identity mismatch for {key}")


def command_qualify(args: argparse.Namespace) -> None:
    expected_input = f"{args.phase}.json"
    expected_replay = f"{args.phase}_replay.json"
    if args.input != expected_input or args.replay != expected_replay:
        raise RuntimeError(
            f"qualification requires --input {expected_input!r} --replay {expected_replay!r}"
        )
    gate_path = HERE / f"{args.phase}_gate.json"
    if gate_path.exists():
        raise RuntimeError("phase gate already exists; refusing evidence overwrite")
    checkpoint = assert_checkpoint()
    prior = prior_bundle(args.phase)
    manifest = verify_manifest(args.phase)
    preflight = verify_preflight(args.phase, manifest)
    lock = validate_lock(args.phase, manifest)
    result_path = HERE / args.input
    replay_path = HERE / args.replay
    result = read_json(result_path)
    replay = read_json(replay_path)
    verify_self_digest(result, f"{args.phase} result")
    verify_self_digest(replay, f"{args.phase} replay")
    if result.get("content_digest") != replay.get("content_digest"):
        raise RuntimeError("main/replay semantic content digests differ")
    if result.get("observations_digest") != replay.get("observations_digest"):
        raise RuntimeError("main/replay observation digests differ")
    expected_identity = expected_result_identity(
        args.phase, checkpoint, manifest, preflight, lock, prior
    )
    result_identity_matches("result", result, expected_identity)
    result_identity_matches("replay", replay, expected_identity)
    expected_result_rules = {
        "research_kind": "PREDICTIVE",
        "predictor_id": PREDICTOR_ID,
        "publication_date": PUBLICATION_DATE.isoformat(),
        "evidence_design": "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT",
        "data_vintage": "CURRENT_VINTAGE_NOT_POINT_IN_TIME",
        "product_effects": "NONE",
    }
    for label, value in (("result", result), ("replay", replay)):
        for key, expected in expected_result_rules.items():
            if value.get(key) != expected:
                raise RuntimeError(f"{label} rule mismatch for {key}")
    if result.get("data_quality") != preflight.get("data_quality"):
        raise RuntimeError("result/preflight data-quality binding mismatch")
    if result.get("evidence_design") != "SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT":
        raise RuntimeError("result evidence-design mismatch")
    if result.get("target_interpretation") != (
        "PriceUSD[t+2] to PriceUSD[t+182] predictive reference-price label; "
        "not executable PnL and not a trading backtest"
    ):
        raise RuntimeError("result target interpretation mismatch")

    threshold = GATES[args.phase]
    metrics = result["metrics"]
    counts = metrics["counts"]
    point = metrics["matched_point_estimates"]
    candidate = point["candidate"]
    price = point["price_cross_baseline"]
    unconditional = point["unconditional_baseline"]
    bootstrap = metrics["bootstrap"]
    fixed_eras = phase_era_names(args.phase)

    sufficiency_checks = {
        "data_quality": result.get("data_quality", {}).get("status") == "PASS",
        "all_fixed_eras_candidate_covered": (
            point.get("candidate_covered_fixed_eras") == fixed_eras
        ),
        "candidate_complete_era_match": candidate.get("complete_era_match") is True,
        "price_complete_era_match": price.get("complete_era_match") is True,
        "unconditional_complete_era_match": unconditional.get("complete_era_match") is True,
        "minimum_hash_clusters": counts["hash_clusters"]
        >= threshold["minimum_hash_clusters"],
        "minimum_hash_clusters_each_fixed_era": all(
            counts["hash_clusters_by_fixed_era"].get(name, 0)
            >= threshold["minimum_hash_clusters_per_era"]
            for name in fixed_eras
        ),
        "minimum_price_clusters_each_fixed_era": all(
            counts["price_clusters_by_fixed_era"].get(name, 0)
            >= threshold["minimum_price_clusters_per_era"]
            for name in fixed_eras
        ),
    }
    if "minimum_hash_events" in threshold:
        sufficiency_checks["minimum_hash_events"] = (
            counts["hash_events"] >= threshold["minimum_hash_events"]
        )

    leave_best = metrics["leave_best_candidate_cluster_out"]
    leave_point = leave_best["matched_metrics"]
    leave_candidate = leave_point["candidate"]
    leave_price = leave_point["price_cross_baseline"]
    leave_unconditional = leave_point["unconditional_baseline"]

    evidence_checks = {
        "leave_best_status_complete": leave_best.get("status") == "COMPLETE",
        "leave_best_retains_all_fixed_eras": (
            leave_point.get("candidate_covered_fixed_eras") == fixed_eras
        ),
        "leave_best_candidate_complete_era_match": (
            leave_candidate.get("complete_era_match") is True
        ),
        "leave_best_price_complete_era_match": (
            leave_price.get("complete_era_match") is True
        ),
        "leave_best_unconditional_complete_era_match": (
            leave_unconditional.get("complete_era_match") is True
        ),
        "candidate_weighted_mean_simple_positive": greater(
            candidate["weighted_mean_simple_return"], 0.0
        ),
        "candidate_weighted_median_simple_positive": greater(
            candidate["weighted_median_simple_return"], 0.0
        ),
        "candidate_weighted_hit_rate_at_least_threshold": at_least(
            candidate["weighted_positive_hit_rate"], threshold["minimum_hit_rate"]
        ),
        "candidate_weighted_hit_rate_strictly_above_price": greater(
            candidate["weighted_positive_hit_rate"], price["weighted_positive_hit_rate"]
        ),
        "candidate_weighted_hit_rate_strictly_above_unconditional": greater(
            candidate["weighted_positive_hit_rate"],
            unconditional["weighted_positive_hit_rate"],
        ),
        "candidate_mean_simple_excess_vs_price_at_least_10pp": at_least(
            point["candidate_mean_simple_excess_vs_price"],
            threshold["minimum_mean_simple_excess"],
        ),
        "candidate_mean_simple_excess_vs_unconditional_at_least_10pp": at_least(
            point["candidate_mean_simple_excess_vs_unconditional"],
            threshold["minimum_mean_simple_excess"],
        ),
        "candidate_weighted_median_simple_strictly_above_price": greater(
            candidate["weighted_median_simple_return"],
            price["weighted_median_simple_return"],
        ),
        "candidate_weighted_median_simple_strictly_above_unconditional": greater(
            candidate["weighted_median_simple_return"],
            unconditional["weighted_median_simple_return"],
        ),
        "candidate_weighted_mean_log_strictly_above_price": greater(
            candidate["weighted_mean_log_return"], price["weighted_mean_log_return"]
        ),
        "candidate_weighted_mean_log_strictly_above_unconditional": greater(
            candidate["weighted_mean_log_return"],
            unconditional["weighted_mean_log_return"],
        ),
        "bootstrap_simple_vs_price": at_least(
            bootstrap["probability_candidate_simple_gt_price"],
            threshold["minimum_bootstrap_vs_each"],
        ),
        "bootstrap_simple_vs_unconditional": at_least(
            bootstrap["probability_candidate_simple_gt_unconditional"],
            threshold["minimum_bootstrap_vs_each"],
        ),
        "bootstrap_log_vs_price": at_least(
            bootstrap["probability_candidate_log_gt_price"],
            threshold["minimum_bootstrap_vs_each"],
        ),
        "bootstrap_log_vs_unconditional": at_least(
            bootstrap["probability_candidate_log_gt_unconditional"],
            threshold["minimum_bootstrap_vs_each"],
        ),
        "leave_best_candidate_mean_simple_positive": greater(
            leave_candidate["weighted_mean_simple_return"], 0.0
        ),
        "leave_best_candidate_mean_log_positive": greater(
            leave_candidate["weighted_mean_log_return"], 0.0
        ),
        "leave_best_candidate_mean_simple_above_price": greater(
            leave_candidate["weighted_mean_simple_return"],
            leave_price["weighted_mean_simple_return"],
        ),
        "leave_best_candidate_mean_simple_above_unconditional": greater(
            leave_candidate["weighted_mean_simple_return"],
            leave_unconditional["weighted_mean_simple_return"],
        ),
        "leave_best_candidate_mean_log_above_price": greater(
            leave_candidate["weighted_mean_log_return"],
            leave_price["weighted_mean_log_return"],
        ),
        "leave_best_candidate_mean_log_above_unconditional": greater(
            leave_candidate["weighted_mean_log_return"],
            leave_unconditional["weighted_mean_log_return"],
        ),
    }
    sufficient = all(sufficiency_checks.values())
    supported = sufficient and all(evidence_checks.values())
    if not sufficient:
        status = "INSUFFICIENT_EVIDENCE_STOP"
    elif not supported:
        status = "DOES_NOT_SUPPORT_STOP"
    else:
        status = "PASS"
    if status == "PASS" and args.phase == POST_PUBLICATION_PHASE:
        qualification_status = "SUPPORTS_WITHIN_SCOPE"
    elif status == "PASS":
        qualification_status = "PASSED_PRE_PUBLICATION_REPLAY_GATE"
    else:
        qualification_status = status
    gate = {
        "schema_version": 1,
        "generated_at_utc": utc_now(),
        **expected_identity,
        "status": status,
        "qualification_status": qualification_status,
        "next_phase_authorized": status == "PASS" and args.phase == PRE_PUBLICATION_PHASE,
        "historical_screen_only": True,
        "future_untouched_evidence_required": True,
        "live_candidate": False,
        "thresholds": threshold,
        "sufficiency_checks": sufficiency_checks,
        "evidence_checks": evidence_checks,
        "failed_sufficiency_checks": [
            name for name, passed in sufficiency_checks.items() if not passed
        ],
        "failed_evidence_checks": [
            name for name, passed in evidence_checks.items() if not passed
        ],
        "ten_percentage_point_excess_interpretation": (
            "opportunity-cost screen, not a significance threshold"
        ),
        "input_sha256": sha256_path(result_path),
        "input_content_digest": result["content_digest"],
        "replay_sha256": sha256_path(replay_path),
        "replay_content_digest": replay["content_digest"],
        "observations_digest": result["observations_digest"],
        "claim_limit": (
            "PASS does not establish a live candidate; it supports only the fixed historical "
            "screen, and a separately frozen, sufficient set of future untouched events is "
            "still required"
        ),
        "product_effects": "NONE",
    }
    write_json(gate_path, gate)
    written = read_json(gate_path)
    print(
        json.dumps(
            {
                "phase": args.phase,
                "status": status,
                "qualification_status": qualification_status,
                "failed_sufficiency_checks": gate["failed_sufficiency_checks"],
                "failed_evidence_checks": gate["failed_evidence_checks"],
                "content_digest": written["content_digest"],
            }
        )
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Auditable sequential replay of the fixed BTC HashRate SMA30/60 recovery "
            "predictive question. Analysis outputs are labels, never executable PnL."
        )
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    checkpoint = subparsers.add_parser("checkpoint")
    checkpoint.set_defaults(func=command_checkpoint)
    for name, function in (
        ("manifest", command_manifest),
        ("preflight", command_preflight),
        ("lock", command_lock),
    ):
        command = subparsers.add_parser(name)
        command.add_argument("--phase", choices=sorted(PHASES), required=True)
        command.set_defaults(func=function)
    analyze = subparsers.add_parser("analyze")
    analyze.add_argument("--phase", choices=sorted(PHASES), required=True)
    analyze.add_argument("--output", required=True)
    analyze.set_defaults(func=command_analyze)
    qualify = subparsers.add_parser("qualify")
    qualify.add_argument("--phase", choices=sorted(PHASES), required=True)
    qualify.add_argument("--input", required=True)
    qualify.add_argument("--replay", required=True)
    qualify.set_defaults(func=command_qualify)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
