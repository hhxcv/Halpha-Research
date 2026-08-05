from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pandas as pd


HERE = Path(__file__).resolve().parent
PARENT_PATH = (
    HERE.parent
    / "btc-binance-daily-taker-imbalance-next-session-return"
    / "study.py"
)
EXPECTED_PARENT_SHA256 = (
    "132edeca1ae1620bd38002b990b9f0f4a2f51d9e1572216d4b900951a167f53a"
)
QUESTION_ID = "BTC_BINANCE_DAILY_TAKER_FLOW_NEXT_SESSION_ENDPOINT_CONTRACT_V2"
MIN_ENDPOINT_RATIO = 0.99
MIN_YEAR_ROWS = 30


spec = importlib.util.spec_from_file_location("halpha_taker_flow_parent", PARENT_PATH)
if spec is None or spec.loader is None:
    raise RuntimeError("cannot load frozen parent study")
base = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = base
spec.loader.exec_module(base)

if base.sha256_path(PARENT_PATH) != EXPECTED_PARENT_SHA256:
    raise RuntimeError("frozen parent study SHA-256 mismatch")

base.HERE = HERE
base.CHECKPOINT_PATH = HERE / "checkpoint.json"
base.DATA_ROOT = Path(os.environ["HALPHA_RESEARCH_DATA_ROOT"]) / "btc-binance-daily-taker-imbalance-next-session-return/2026-07-23-v1"
base.RAW_ROOT = base.DATA_ROOT / "binance-spot-monthly"
base.QUESTION_ID = QUESTION_ID

_validate_checkpoint_contract = base.validate_checkpoint_contract
_validate_global_bars = base.validate_global_bars
_command_fetch = base.command_fetch
_command_prepare_phase = base.command_prepare_phase
_command_self_check = base.command_self_check
_outcome_paths = base.outcome_paths
_write_json = base.write_json


def validate_checkpoint_contract(
    checkpoint: dict[str, Any],
    require_sealed: bool,
) -> None:
    _validate_checkpoint_contract(checkpoint, require_sealed)
    expected_endpoint = {
        "coverage_failure_evidence": (
            "write_bound_source_preflight_failure_before_stop"
        ),
        "daily_feature_source": "official_1d_bar_only",
        "exact_grid_hour_row_close_semantics_required": True,
        "hourly_global_continuity_required": False,
        "minimum_calendar_year_expected_rows_for_gate": MIN_YEAR_ROWS,
        "minimum_complete_endpoint_ratio": MIN_ENDPOINT_RATIO,
        "missing_endpoint_action": (
            "exclude_origin_before_model_input_and_record_timestamp_no_fill"
        ),
        "required_entry": "d_plus_1_01_00_utc_hour_bar_open",
        "required_exit": "d_plus_1_23_00_utc_hour_bar_close",
        "scored_date_set": (
            "full_frozen_phase_calendar_minus_preflight_recorded_missing_endpoints"
        ),
        "source_off_grid_hour_rows": (
            "record_and_exclude_from_exact_endpoint_lookup"
        ),
        "stage_final_decision_required": True,
    }
    if checkpoint.get("endpoint_contract") != expected_endpoint:
        raise RuntimeError("checkpoint endpoint contract drift")
    parent = checkpoint.get("parent_study", {})
    if parent.get("sha256") != EXPECTED_PARENT_SHA256:
        raise RuntimeError("checkpoint parent-study identity drift")
    if base.sha256_path(PARENT_PATH) != EXPECTED_PARENT_SHA256:
        raise RuntimeError("parent study changed after checkpoint")


def validate_global_bars(
    bars: list[Any],
    interval: str,
    archive_end_month: str,
) -> dict[str, Any]:
    if interval == "1d":
        return _validate_global_bars(bars, interval, archive_end_month)
    if interval != "1h" or not bars:
        raise RuntimeError("unexpected or empty interval")
    ordered = sorted(bars, key=lambda item: item.open_time_ms)
    if bars != ordered:
        raise RuntimeError("1h bars are not globally ordered")
    opens = [item.open_time_ms for item in bars]
    if len(opens) != len(set(opens)):
        raise RuntimeError("duplicate 1h open time")
    off_grid = [
        item for item in bars if item.open_time_ms % base.HOUR_MS != 0
    ]
    malformed_grid_rows = [
        item
        for item in bars
        if item.open_time_ms % base.HOUR_MS == 0
        and item.close_time_ms != item.open_time_ms + base.HOUR_MS - 1
    ]
    if malformed_grid_rows:
        raise RuntimeError(
            "an exact-hour 1h row has invalid close_time semantics"
        )
    end_period = pd.Period(archive_end_month, freq="M")
    month_end = end_period.end_time.normalize().tz_localize("UTC")
    expected_last = int(
        (month_end + pd.Timedelta(hours=23)).timestamp() * 1000
    )
    if opens[-1] != expected_last:
        raise RuntimeError("1h archive does not end at the frozen stage boundary")
    first_grid_open = (
        (opens[0] + base.HOUR_MS - 1) // base.HOUR_MS
    ) * base.HOUR_MS
    exact_grid_opens = {
        value for value in opens if value % base.HOUR_MS == 0
    }
    missing_grid_opens = [
        value
        for value in range(first_grid_open, expected_last + 1, base.HOUR_MS)
        if value not in exact_grid_opens
    ]
    missing_intervals: list[dict[str, Any]] = []
    for value in missing_grid_opens:
        if (
            missing_intervals
            and value
            == missing_intervals[-1]["last_open_ms"] + base.HOUR_MS
        ):
            missing_intervals[-1]["last_open_ms"] = value
            missing_intervals[-1]["missing_hours"] += 1
        else:
            missing_intervals.append(
                {
                    "first_open_ms": value,
                    "last_open_ms": value,
                    "missing_hours": 1,
                }
            )
    gaps = [
        {
            "first_missing_open_utc": pd.Timestamp(
                item["first_open_ms"], unit="ms", tz="UTC"
            ).isoformat(),
            "last_missing_open_utc": pd.Timestamp(
                item["last_open_ms"], unit="ms", tz="UTC"
            ).isoformat(),
            "missing_hours": item["missing_hours"],
        }
        for item in missing_intervals
    ]
    irregular_off_grid_close = [
        item
        for item in off_grid
        if item.close_time_ms != item.open_time_ms + base.HOUR_MS - 1
    ]
    return {
        "rows": len(bars),
        "first_open_utc": pd.Timestamp(
            opens[0], unit="ms", tz="UTC"
        ).isoformat(),
        "last_open_utc": pd.Timestamp(
            opens[-1], unit="ms", tz="UTC"
        ).isoformat(),
        "global_continuity_required": False,
        "exact_grid_row_close_semantics_required": True,
        "off_grid_rows_ignored_by_endpoint_lookup": len(off_grid),
        "off_grid_open_timestamps": [
            pd.Timestamp(
                item.open_time_ms, unit="ms", tz="UTC"
            ).isoformat()
            for item in off_grid
        ],
        "off_grid_rows_with_irregular_close": len(irregular_off_grid_close),
        "gap_count": len(gaps),
        "missing_exact_grid_hours": len(missing_grid_opens),
        "gaps": gaps,
    }


class EndpointCoverageError(RuntimeError):
    def __init__(self, report: dict[str, Any]) -> None:
        self.report = report
        super().__init__(
            "target endpoint coverage gate failed before model input: "
            f"overall={report['complete_ratio']:.6f}, "
            f"failed_years={report['failed_years']}, "
            f"final_decision_pass={report['stage_final_decision_pass']}"
        )


def endpoint_coverage(daily: list[Any], hourly: list[Any]) -> dict[str, Any]:
    if not daily or not hourly:
        raise RuntimeError("endpoint coverage received empty source bars")
    hourly_by_open = {item.open_time_ms: item for item in hourly}
    stage_end = pd.Timestamp(
        hourly[-1].open_time_ms, unit="ms", tz="UTC"
    ).normalize()
    stage_end_ms = int(stage_end.timestamp() * 1000)
    rows: list[dict[str, Any]] = []
    excluded_after_stage = 0
    for current in daily[1:]:
        boundary = current.close_time_ms + 1
        if boundary > stage_end_ms:
            excluded_after_stage += 1
            continue
        entry_ms = boundary + base.HOUR_MS
        exit_ms = boundary + 23 * base.HOUR_MS
        complete = entry_ms in hourly_by_open and exit_ms in hourly_by_open
        decision = pd.Timestamp(
            boundary + base.FIVE_MINUTES_MS, unit="ms", tz="UTC"
        )
        missing: list[str] = []
        if entry_ms not in hourly_by_open:
            missing.append("entry_01_open")
        if exit_ms not in hourly_by_open:
            missing.append("exit_23_close")
        rows.append(
            {
                "decision_date": decision.strftime("%Y-%m-%d"),
                "decision_year": int(decision.year),
                "complete": complete,
                "missing": missing,
            }
        )
    expected = len(rows)
    if expected == 0:
        raise RuntimeError("endpoint coverage has no stage-bounded origins")
    complete = sum(int(item["complete"]) for item in rows)
    ratio = complete / expected if expected else 0.0
    by_year: dict[str, dict[str, Any]] = {}
    for year in sorted({item["decision_year"] for item in rows}):
        subset = [item for item in rows if item["decision_year"] == year]
        year_complete = sum(int(item["complete"]) for item in subset)
        year_ratio = year_complete / len(subset)
        gated = len(subset) >= MIN_YEAR_ROWS
        by_year[str(year)] = {
            "expected": len(subset),
            "complete": year_complete,
            "missing": len(subset) - year_complete,
            "ratio": base.rounded(year_ratio),
            "gated": gated,
            "pass": (not gated) or year_ratio >= MIN_ENDPOINT_RATIO,
        }
    missing_rows = [
        {
            "decision_date": item["decision_date"],
            "missing": item["missing"],
        }
        for item in rows
        if not item["complete"]
    ]
    failed_years = [
        year for year, result in by_year.items() if not result["pass"]
    ]
    final_rows = [
        item
        for item in rows
        if item["decision_date"] == stage_end.strftime("%Y-%m-%d")
    ]
    final_decision_pass = (
        len(final_rows) == 1 and bool(final_rows[0]["complete"])
    )
    passed = (
        ratio >= MIN_ENDPOINT_RATIO
        and not failed_years
        and final_decision_pass
    )
    report = {
        "contract": "TARGET_ENDPOINTS_ONLY_NO_DAILY_HOURLY_AGGREGATION",
        "expected_origins": expected,
        "complete_origins": complete,
        "missing_origins": expected - complete,
        "complete_ratio": base.rounded(ratio),
        "minimum_complete_ratio": MIN_ENDPOINT_RATIO,
        "minimum_year_rows": MIN_YEAR_ROWS,
        "stage_end_decision_date": stage_end.strftime("%Y-%m-%d"),
        "stage_final_decision_required": True,
        "stage_final_decision_pass": final_decision_pass,
        "daily_origins_excluded_after_stage_boundary": excluded_after_stage,
        "by_decision_year": by_year,
        "failed_years": failed_years,
        "missing_origin_timestamps": missing_rows,
        "fill_or_interpolation_count": 0,
        "status": "PASS" if passed else "FAIL_SOURCE_COVERAGE",
    }
    if not passed:
        raise EndpointCoverageError(report)
    return report


def source_failure_path(phase: str) -> Path:
    base.require_phase(phase)
    return HERE / f"source_preflight_failure_{phase}.json"


def outcome_paths() -> list[Path]:
    return _outcome_paths() + [
        source_failure_path(phase) for phase in base.PHASE_ORDER
    ]


def expected_shared_cache_files() -> set[str]:
    expected: set[str] = set()
    for month in base.month_range("2021-12"):
        for interval in ("1d", "1h"):
            spec = base.archive_spec(interval, month)
            archive = Path(spec["cache_path"])
            expected.add(
                archive.relative_to(base.DATA_ROOT).as_posix()
            )
            expected.add(
                archive.with_suffix(archive.suffix + ".CHECKSUM")
                .relative_to(base.DATA_ROOT)
                .as_posix()
            )
    return expected


def validate_shared_cache_boundary() -> None:
    if not base.DATA_ROOT.exists():
        return
    nodes = list(base.DATA_ROOT.rglob("*"))
    if any(path.is_symlink() for path in nodes):
        raise RuntimeError(
            "shared source cache contains a symbolic link; refusing checkpoint seal"
        )
    actual = {
        path.relative_to(base.DATA_ROOT).as_posix()
        for path in nodes
        if path.is_file()
    }
    unexpected = sorted(actual - expected_shared_cache_files())
    if unexpected:
        raise RuntimeError(
            "shared source cache exceeds disclosed parent phase-1 boundary: "
            + json.dumps(unexpected, ensure_ascii=False)
        )


def command_seal_checkpoint(_args: Any) -> None:
    if any(path.exists() for path in base.outcome_paths()):
        raise RuntimeError(
            "source or outcome artifacts already exist; refusing checkpoint seal"
        )
    partials = list(HERE.rglob("*.partial"))
    if base.DATA_ROOT.exists():
        partials.extend(base.DATA_ROOT.rglob("*.partial"))
    if partials:
        raise RuntimeError("partial source/evidence files exist; refusing checkpoint seal")
    validate_shared_cache_boundary()
    checkpoint = base.read_json(base.CHECKPOINT_PATH)
    if checkpoint.get("canonical_digest") != "PENDING":
        raise RuntimeError("checkpoint is already sealed")
    validate_checkpoint_contract(checkpoint, require_sealed=False)
    checkpoint["frozen_file_sha256"] = {
        name: base.sha256_path(HERE / name) for name in base.SEMANTIC_FILES
    }
    checkpoint["research_requirements_sha256"] = base.sha256_path(
        base.research_requirements_path()
    )
    attempts_raw = (HERE / "attempts.md").read_bytes()
    checkpoint["pre_checkpoint_attempts_bytes"] = len(attempts_raw)
    checkpoint["pre_checkpoint_attempts_sha256"] = base.sha256_bytes(attempts_raw)
    checkpoint["sealed_at_utc"] = base.utc_now()
    base.write_json(base.CHECKPOINT_PATH, checkpoint)
    sealed = base.assert_checkpoint()
    print(
        json.dumps(
            {"status": "SEALED", "canonical_digest": sealed["canonical_digest"]}
        )
    )


def command_fetch(args: Any) -> None:
    failure = source_failure_path(args.phase)
    failure_partial = failure.with_suffix(failure.suffix + ".partial")
    if failure.exists() or failure_partial.exists():
        raise RuntimeError(
            "phase has source-preflight failure evidence or an interrupted "
            "failure write; refusing fetch"
        )
    _command_fetch(args)


def prepare_artifact_paths(phase: str) -> list[Path]:
    return [
        base.phase_path(phase, kind)
        for kind in ("input", "preflight", "lock")
    ]


def prepare_partial_paths(phase: str) -> list[Path]:
    return [
        path.with_suffix(path.suffix + ".partial")
        for path in prepare_artifact_paths(phase)
    ]


def cleanup_incomplete_prepare(phase: str) -> None:
    for path in reversed(
        prepare_artifact_paths(phase) + prepare_partial_paths(phase)
    ):
        if path.exists():
            path.unlink()


def write_source_failure(
    phase: str,
    report: dict[str, Any],
) -> dict[str, Any]:
    checkpoint = base.assert_checkpoint()
    manifest_path = base.phase_path(phase, "manifest")
    manifest = base.read_json(manifest_path)
    base.verify_self_digest(manifest, f"{phase} source manifest")
    failure = {
        "artifact": "SOURCE_PREFLIGHT_FAILURE",
        "question_id": QUESTION_ID,
        "phase": phase,
        "phase_role": base.PHASES[phase]["role"],
        "status": "CANNOT_DETERMINE",
        "reason": "TARGET_ENDPOINT_COVERAGE_GATE_FAILED",
        "checkpoint_sha256": base.sha256_path(base.CHECKPOINT_PATH),
        "checkpoint_canonical_digest": checkpoint["canonical_digest"],
        "manifest_sha256": base.sha256_path(manifest_path),
        "manifest_canonical_digest": manifest["canonical_digest"],
        "code_sha256": base.sha256_path(HERE / "study.py"),
        "parent_study_sha256": EXPECTED_PARENT_SHA256,
        "endpoint_coverage": report,
        "feature_values_calculated": False,
        "target_values_calculated": False,
        "model_input_written": False,
        "outcome_metrics_calculated": False,
        "product_effects": "NONE",
        "generated_at_utc": base.utc_now(),
    }
    path = source_failure_path(phase)
    _write_json(path, failure)
    written = base.read_json(path)
    base.verify_self_digest(written, f"{phase} source-preflight failure")
    return written


def command_prepare_phase(args: Any) -> None:
    phase = args.phase
    base.require_phase(phase)
    failure_path = source_failure_path(phase)
    failure_partial = failure_path.with_suffix(
        failure_path.suffix + ".partial"
    )
    if failure_path.exists() or failure_partial.exists():
        raise RuntimeError(
            "phase has source-preflight failure evidence or an interrupted "
            "failure write; refusing prepare"
        )
    interrupted = [
        path for path in prepare_partial_paths(phase) if path.exists()
    ]
    if interrupted:
        raise RuntimeError(
            "phase has interrupted prepare artifacts; refusing automatic retry: "
            + json.dumps(
                [path.name for path in interrupted],
                ensure_ascii=False,
            )
        )
    if any(path.exists() for path in prepare_artifact_paths(phase)):
        raise RuntimeError(
            "phase has prepare artifacts; refusing non-atomic overwrite"
        )
    preflight_path = base.phase_path(args.phase, "preflight")
    lock_path = base.phase_path(args.phase, "lock")

    def finalizing_write_json(path: Path, value: dict[str, Any]) -> None:
        payload = dict(value)
        if path == preflight_path:
            payload["missing_policy"] = (
                "DROP_ONLY_PREFLIGHT_RECORDED_MISSING_TARGET_ENDPOINTS_NO_FILL_"
                "WITH_OVERALL_AND_YEARLY_99_PERCENT_GATE"
            )
            payload["source_contract"] = (
                "OFFICIAL_1D_FEATURES_PLUS_ONLY_01_OPEN_AND_23_CLOSE_1H_"
                "TARGET_ENDPOINTS"
            )
            payload["scored_date_contract"] = (
                "FROZEN_PHASE_CALENDAR_MINUS_PREFLIGHT_RECORDED_MISSING_ENDPOINTS"
            )
            payload["parent_study_sha256"] = EXPECTED_PARENT_SHA256
        elif path == lock_path:
            payload["parent_study_sha256"] = EXPECTED_PARENT_SHA256
            payload["allowed_post_lock_fixes"] = (
                "mechanical defects only; any change must preserve feature, target, "
                "endpoint-only source contract, preflight-recorded scored-date set, "
                "99 percent coverage gate, timing, monthly expanding fit, sign-lock, "
                "stages, losses, gates and no-rescue policy"
            )
        _write_json(path, payload)

    coverage_failure: EndpointCoverageError | None = None
    base.write_json = finalizing_write_json
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            _command_prepare_phase(args)
    except EndpointCoverageError as exc:
        coverage_failure = exc
    except Exception:
        cleanup_incomplete_prepare(phase)
        raise
    finally:
        base.write_json = _write_json

    if coverage_failure is not None:
        cleanup_incomplete_prepare(phase)
        written = write_source_failure(phase, coverage_failure.report)
        print(
            json.dumps(
                {
                    "status": "CANNOT_DETERMINE_SOURCE_COVERAGE",
                    "phase": phase,
                    "failure_artifact": failure_path.name,
                    "canonical_digest": written["canonical_digest"],
                }
            )
        )
        return

    try:
        lock, frame = base.read_phase_lock(phase)
        preflight = base.read_json(preflight_path)
        expected_fields = {
            "missing_policy": (
                "DROP_ONLY_PREFLIGHT_RECORDED_MISSING_TARGET_ENDPOINTS_NO_FILL_"
                "WITH_OVERALL_AND_YEARLY_99_PERCENT_GATE"
            ),
            "source_contract": (
                "OFFICIAL_1D_FEATURES_PLUS_ONLY_01_OPEN_AND_23_CLOSE_1H_"
                "TARGET_ENDPOINTS"
            ),
            "scored_date_contract": (
                "FROZEN_PHASE_CALENDAR_MINUS_PREFLIGHT_RECORDED_MISSING_ENDPOINTS"
            ),
            "parent_study_sha256": EXPECTED_PARENT_SHA256,
        }
        if any(preflight.get(key) != value for key, value in expected_fields.items()):
            raise RuntimeError("finalized preflight contract binding mismatch")
        if lock.get("parent_study_sha256") != EXPECTED_PARENT_SHA256:
            raise RuntimeError("finalized lock parent binding mismatch")
    except Exception:
        cleanup_incomplete_prepare(phase)
        raise

    print(
        json.dumps(
            {
                "status": "PREPARED_AND_LOCKED_NO_METRICS",
                "phase": phase,
                "input_rows": len(frame),
                "input_sha256": lock["input_sha256"],
            }
        )
    )


def preflight_missing_dates(phase: str) -> set[str]:
    path = base.phase_path(phase, "preflight")
    preflight = base.read_json(path)
    base.verify_self_digest(preflight, f"{phase} preflight")
    reconciliation = preflight.get("daily_hourly_reconciliation")
    if not isinstance(reconciliation, dict):
        raise RuntimeError("preflight endpoint coverage is missing")
    if (
        reconciliation.get("status") != "PASS"
        or reconciliation.get("contract")
        != "TARGET_ENDPOINTS_ONLY_NO_DAILY_HOURLY_AGGREGATION"
        or not reconciliation.get("stage_final_decision_pass")
        or reconciliation.get("complete_ratio", 0) < MIN_ENDPOINT_RATIO
        or reconciliation.get("failed_years") != []
    ):
        raise RuntimeError("preflight endpoint coverage is not a passing contract")
    expected_count = reconciliation.get("expected_origins")
    complete_count = reconciliation.get("complete_origins")
    missing_count = reconciliation.get("missing_origins")
    if (
        not isinstance(expected_count, int)
        or not isinstance(complete_count, int)
        or not isinstance(missing_count, int)
        or expected_count <= 0
        or min(complete_count, missing_count) < 0
        or complete_count + missing_count != expected_count
        or reconciliation.get("complete_ratio")
        != base.rounded(complete_count / expected_count)
        or reconciliation.get("fill_or_interpolation_count") != 0
    ):
        raise RuntimeError("preflight endpoint coverage arithmetic mismatch")
    raw = reconciliation.get("missing_origin_timestamps")
    if not isinstance(raw, list):
        raise RuntimeError("preflight missing endpoint timestamps are not a list")
    dates: list[str] = []
    allowed_reasons = {"entry_01_open", "exit_23_close"}
    for item in raw:
        if not isinstance(item, dict):
            raise RuntimeError("preflight missing endpoint record is malformed")
        date = item.get("decision_date")
        reasons = item.get("missing")
        if (
            not isinstance(date, str)
            or not isinstance(reasons, list)
            or not reasons
            or not set(reasons).issubset(allowed_reasons)
            or len(reasons) != len(set(reasons))
        ):
            raise RuntimeError("preflight missing endpoint identity is malformed")
        try:
            parsed_date = pd.Timestamp(date)
        except ValueError as exc:
            raise RuntimeError(
                "preflight missing endpoint date is invalid"
            ) from exc
        if parsed_date.strftime("%Y-%m-%d") != date:
            raise RuntimeError("preflight missing endpoint date is not canonical")
        dates.append(date)
    if len(dates) != len(set(dates)):
        raise RuntimeError("preflight missing endpoint dates are duplicated")
    if missing_count != len(dates):
        raise RuntimeError("preflight missing endpoint count mismatch")
    by_year = reconciliation.get("by_decision_year")
    if not isinstance(by_year, dict):
        raise RuntimeError("preflight yearly endpoint coverage is malformed")
    yearly_expected = 0
    yearly_complete = 0
    yearly_missing = 0
    for year, item in by_year.items():
        if not isinstance(item, dict):
            raise RuntimeError("preflight yearly endpoint row is malformed")
        year_expected = item.get("expected")
        year_complete = item.get("complete")
        year_missing = item.get("missing")
        if (
            not isinstance(year, str)
            or not isinstance(year_expected, int)
            or not isinstance(year_complete, int)
            or not isinstance(year_missing, int)
            or year_expected <= 0
            or min(year_complete, year_missing) < 0
            or year_complete + year_missing != year_expected
            or item.get("ratio")
            != base.rounded(year_complete / year_expected)
            or item.get("gated") != (year_expected >= MIN_YEAR_ROWS)
            or item.get("pass") is not True
            or year_missing
            != sum(date.startswith(year + "-") for date in dates)
        ):
            raise RuntimeError("preflight yearly endpoint coverage mismatch")
        yearly_expected += year_expected
        yearly_complete += year_complete
        yearly_missing += year_missing
    if (
        yearly_expected != expected_count
        or yearly_complete != complete_count
        or yearly_missing != missing_count
    ):
        raise RuntimeError("preflight yearly endpoint totals mismatch")
    return set(dates)


def expected_scored_dates(
    phase: str,
    missing_dates: set[str] | None = None,
) -> list[str]:
    config = base.require_phase(phase)
    missing = (
        preflight_missing_dates(phase)
        if missing_dates is None
        else missing_dates
    )
    full = pd.date_range(
        config["decision_start"],
        config["decision_end"],
        freq="D",
    ).strftime("%Y-%m-%d").tolist()
    return [date for date in full if date not in missing]


def fit_monthly_models(
    frame: pd.DataFrame,
    phase: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    config = base.require_phase(phase)
    decision_dates = pd.to_datetime(
        frame["decision_time_ms"], unit="ms", utc=True
    )
    start = pd.Timestamp(config["decision_start"], tz="UTC")
    end = pd.Timestamp(config["decision_end"], tz="UTC") + pd.Timedelta(days=1)
    evaluation = frame.loc[
        (decision_dates >= start) & (decision_dates < end)
    ].copy()
    if evaluation.empty:
        raise RuntimeError("phase has no evaluation origins")
    actual_dates = pd.to_datetime(
        evaluation["decision_time_ms"], unit="ms", utc=True
    ).dt.strftime("%Y-%m-%d").tolist()
    allowed_dates = expected_scored_dates(phase)
    if actual_dates != allowed_dates:
        raise RuntimeError(
            "phase evaluation origins differ from the frozen calendar minus "
            "preflight-recorded endpoint gaps"
        )

    observations: list[dict[str, Any]] = []
    refits: list[dict[str, Any]] = []
    active_month: str | None = None
    active: dict[str, Any] = {}
    for _, row in evaluation.iterrows():
        decision = pd.Timestamp(
            int(row["decision_time_ms"]), unit="ms", tz="UTC"
        )
        month = decision.strftime("%Y-%m")
        if month != active_month:
            mature = frame.loc[
                frame["target_available_ms"] <= int(row["decision_time_ms"])
            ].copy()
            if len(mature) < base.MIN_TRAINING_ROWS:
                raise RuntimeError(
                    f"{phase} monthly refit has {len(mature)} mature rows, "
                    f"below {base.MIN_TRAINING_ROWS}"
                )
            history = mature["target"].to_numpy(dtype=float)
            hist_mean = float(base.np.mean(history))
            hist_median = float(base.np.median(history))
            active = {
                "hist_mean": hist_mean,
                "hist_median": hist_median,
                "ols_base": base.fit_ols(mature, base.OLS_FEATURES),
                "ols_add": base.fit_ols(mature, base.ADD_FEATURES),
                "lad_base": base.fit_lad(mature, base.OLS_FEATURES),
                "lad_add": base.fit_lad(mature, base.ADD_FEATURES),
                "training_rows": len(mature),
                "refit_decision_utc": decision.isoformat(),
            }
            for method in ("ols", "lad"):
                base_fit = active[f"{method}_base"]
                if not base_fit.success:
                    active[f"{method}_add"] = base.FitOutcome(
                        False,
                        None,
                        "BASE_FAILED:" + str(base_fit.reason),
                    )
            refit_record: dict[str, Any] = {
                "month": month,
                "refit_decision_utc": active["refit_decision_utc"],
                "training_rows": active["training_rows"],
            }
            for method in ("ols", "lad"):
                base_fit = active[f"{method}_base"]
                add_fit = active[f"{method}_add"]
                refit_record[f"{method}_base_fit_success"] = base_fit.success
                refit_record[f"{method}_base_failure_reason"] = base_fit.reason
                refit_record[f"{method}_add_fit_success"] = bool(
                    base_fit.success and add_fit.success
                )
                refit_record[f"{method}_add_failure_reason"] = add_fit.reason
                refit_record[f"{method}_add_of_coefficient"] = (
                    float(add_fit.params[-1])
                    if (
                        base_fit.success
                        and add_fit.success
                        and add_fit.params is not None
                    )
                    else None
                )
            refits.append(refit_record)
            active_month = month

        record: dict[str, Any] = {
            "decision_date": decision.strftime("%Y-%m-%d"),
            "decision_time_utc": decision.isoformat(),
            "target_available_utc": pd.Timestamp(
                int(row["target_available_ms"]), unit="ms", tz="UTC"
            ).isoformat(),
            "target": float(row["target"]),
            "hist_mean_prediction": float(active["hist_mean"]),
            "hist_median_prediction": float(active["hist_median"]),
        }
        for method in ("ols", "lad"):
            base_fit = active[f"{method}_base"]
            add_fit = active[f"{method}_add"]
            fallback = (
                active["hist_mean"]
                if method == "ols"
                else active["hist_median"]
            )
            base_prediction, base_prediction_reason = base.predict_origin(
                base_fit, row, base.OLS_FEATURES
            )
            if base_prediction is None:
                base_prediction = fallback
            add_prediction, add_prediction_reason = base.predict_origin(
                add_fit, row, base.ADD_FEATURES
            )
            if add_prediction is None:
                add_prediction = base_prediction
            record[f"{method}_base_prediction"] = float(base_prediction)
            record[f"{method}_add_prediction"] = float(add_prediction)
            record[f"{method}_base_fit_success"] = base_fit.success
            record[f"{method}_add_fit_success"] = bool(
                base_fit.success and add_fit.success
            )
            record[f"{method}_base_prediction_fallback"] = (
                base_prediction_reason is not None
            )
            record[f"{method}_base_prediction_fallback_reason"] = (
                base_prediction_reason
            )
            record[f"{method}_add_prediction_fallback"] = (
                add_prediction_reason is not None
            )
            record[f"{method}_add_prediction_fallback_reason"] = (
                add_prediction_reason
            )
        observations.append(record)

    return observations, refits


def collect_pooled_inputs(
) -> tuple[
    int,
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    locked_sign, gates = base.all_phase_gates_pass()
    observations: list[dict[str, Any]] = []
    refits: list[dict[str, Any]] = []
    bindings: list[dict[str, Any]] = []
    expected_dates: list[str] = []
    for phase, gate in zip(base.PHASE_ORDER, gates, strict=True):
        result_path = base.phase_path(phase, "main")
        result = base.read_json(result_path)
        base.verify_self_digest(result, f"{phase} main")
        if result.get("observations_digest") != base.canonical_digest(
            result.get("observations")
        ):
            raise RuntimeError(f"{phase} main observation digest mismatch")
        phase_dates = [
            item["decision_date"] for item in result["observations"]
        ]
        phase_expected = expected_scored_dates(phase)
        if phase_dates != phase_expected:
            raise RuntimeError(
                f"{phase} observations differ from its bound endpoint-gap contract"
            )
        expected_dates.extend(phase_expected)
        observations.extend(result["observations"])
        refits.extend(result["refits"])
        bindings.append(
            {
                "phase": phase,
                "result_sha256": base.sha256_path(result_path),
                "result_canonical_digest": result["canonical_digest"],
                "result_observations_digest": result[
                    "observations_digest"
                ],
                "gate_sha256": base.sha256_path(
                    base.phase_path(phase, "gate")
                ),
                "gate_canonical_digest": gate["canonical_digest"],
            }
        )
    dates = [item["decision_date"] for item in observations]
    if dates != sorted(dates) or len(dates) != len(set(dates)):
        raise RuntimeError("pooled phase observations are not unique and ordered")
    if dates != expected_dates:
        raise RuntimeError(
            "pooled observations differ from the frozen calendars minus "
            "preflight-recorded endpoint gaps"
        )
    return locked_sign, observations, refits, bindings


def command_self_check(args: Any) -> None:
    parent_output = io.StringIO()
    with contextlib.redirect_stdout(parent_output):
        _command_self_check(args)
    parent_lines = [
        line for line in parent_output.getvalue().splitlines() if line.strip()
    ]
    if not parent_lines:
        raise RuntimeError("parent synthetic self-check emitted no result")
    parent_result = json.loads(parent_lines[-1])
    if parent_result.get("status") != "PASS":
        raise RuntimeError("parent synthetic self-check did not pass")

    hour = base.HOUR_MS
    day = base.DAY_MS

    def synthetic_row(
        open_ms: int,
        close_ms: int | None = None,
    ) -> SimpleNamespace:
        return SimpleNamespace(
            open_time_ms=open_ms,
            close_time_ms=(
                open_ms + hour - 1 if close_ms is None else close_ms
            ),
        )

    month_start = int(
        pd.Timestamp("2020-01-01T00:00:00Z").timestamp() * 1000
    )
    month_last = int(
        pd.Timestamp("2020-01-31T23:00:00Z").timestamp() * 1000
    )
    quality = validate_global_bars(
        [
            synthetic_row(month_start),
            synthetic_row(
                month_start + hour // 2,
                month_start + hour // 2 + hour // 3,
            ),
            synthetic_row(month_last),
        ],
        "1h",
        "2020-01",
    )
    if (
        quality["off_grid_rows_ignored_by_endpoint_lookup"] != 1
        or quality["off_grid_rows_with_irregular_close"] != 1
        or quality["missing_exact_grid_hours"] != 742
    ):
        raise RuntimeError("synthetic off-grid source contract failed")

    daily_start = int(
        pd.Timestamp("2019-12-31T00:00:00Z").timestamp() * 1000
    )
    daily = [
        synthetic_row(
            daily_start + index * day,
            daily_start + (index + 1) * day - 1,
        )
        for index in range(102)
    ]
    hourly: list[SimpleNamespace] = []
    for index in range(1, 102):
        decision_midnight = daily_start + (index + 1) * day
        hourly.extend(
            [
                synthetic_row(decision_midnight + hour),
                synthetic_row(decision_midnight + 23 * hour),
            ]
        )
    one_missing = hourly[1:]
    passing_coverage = endpoint_coverage(daily, one_missing)
    if (
        passing_coverage["complete_ratio"] < MIN_ENDPOINT_RATIO
        or passing_coverage["missing_origins"] != 1
        or not passing_coverage["stage_final_decision_pass"]
    ):
        raise RuntimeError("synthetic 99 percent endpoint gate failed")
    two_missing = [
        item
        for index, item in enumerate(hourly)
        if index not in {0, 2}
    ]
    try:
        endpoint_coverage(daily, two_missing)
    except EndpointCoverageError as exc:
        if (
            exc.report["complete_ratio"] >= MIN_ENDPOINT_RATIO
            or exc.report["missing_origins"] != 2
            or not exc.report["stage_final_decision_pass"]
        ):
            raise RuntimeError(
                "synthetic below-threshold diagnostic is incorrect"
            ) from exc
    else:
        raise RuntimeError("synthetic below-threshold coverage did not stop")
    final_missing = hourly[:-1]
    try:
        endpoint_coverage(daily, final_missing)
    except EndpointCoverageError as exc:
        if exc.report["stage_final_decision_pass"]:
            raise RuntimeError("synthetic final-decision diagnostic is incorrect")
    else:
        raise RuntimeError("synthetic final-decision gap did not stop")

    calendar = expected_scored_dates(
        "phase_1_2020_2021",
        {"2020-01-02"},
    )
    if (
        "2020-01-02" in calendar
        or calendar[0] != "2020-01-01"
        or calendar[-1] != "2021-12-31"
        or len(calendar) != 730
    ):
        raise RuntimeError("synthetic scored-date subtraction failed")
    print(
        json.dumps(
            {
                "status": "PASS",
                "scope": (
                    "SYNTHETIC_ONLY_NO_NETWORK_NO_MARKET_DATA_NO_OUTCOME"
                ),
                "parent_bootstrap_replay_digest": parent_result[
                    "bootstrap_replay_digest"
                ],
                "endpoint_99_percent_ratio": passing_coverage[
                    "complete_ratio"
                ],
                "off_grid_rows_recorded": quality[
                    "off_grid_rows_ignored_by_endpoint_lookup"
                ],
            }
        )
    )


base.validate_checkpoint_contract = validate_checkpoint_contract
base.validate_global_bars = validate_global_bars
base.reconcile_daily_hourly = endpoint_coverage
base.outcome_paths = outcome_paths
base.command_fetch = command_fetch
base.command_seal_checkpoint = command_seal_checkpoint
base.command_prepare_phase = command_prepare_phase
base.fit_monthly_models = fit_monthly_models
base.collect_pooled_inputs = collect_pooled_inputs
base.command_self_check = command_self_check


if __name__ == "__main__":
    base.main()
