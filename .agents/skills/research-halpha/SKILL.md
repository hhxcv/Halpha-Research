---
name: research-halpha
description: Select, run, review, and preserve decision-focused Halpha market research, backtests, statistical analysis, evidence, and strategy-candidate handoffs in the standalone Halpha-Research repository.
---

# Halpha Research

## Establish value and boundary

Read `../../../docs/PROJECT-PRINCIPLES.md`, the root `../../../README.md`, `../../../studies/README.md`, and the nearest related studies before acting. Historical study files own what happened at the time; current repository guidance owns new work.

Work only with public data or data the user explicitly supplies for research. Do not load Halpha product secrets, account data, databases, runtime state, or configuration; do not call exchange-changing endpoints. Apply the network-egress boundary owned by `docs/PROJECT-PRINCIPLES.md`: user-supplied data remains local unless the user separately authorizes its specific destination, and research must not add telemetry, diagnostics or uploads. Research never authorizes capital use or live trading.

Name the current decision and consumer first. The result should plausibly improve long-term risk-adjusted net profitability or prevent a bad decision. If no realistic result would change a decision, stop. `DOES_NOT_SUPPORT` and `INSUFFICIENT_EVIDENCE` are valuable when they prevent risk or repeated waste.

## Run the smallest falsifiable study

1. Search existing studies by mechanism, instrument, venue, period, method, and conclusion. Reproduce, adapt, or compare materially overlapping work instead of duplicating it.
2. Review proportionate current external work when the question or method could have changed. Reuse established definitions, baselines, datasets, and methods where they fit the actual decision.
3. Before observing the target outcome, fix one question, claim strength, data boundary, baseline, metric, falsifier, stopping rule, and expected search scope.
4. Inspect availability, missingness, timestamps, revisions, time zones, survivorship, instrument changes, and venue semantics before modeling.
5. Use the smallest mature framework that answers the question. Prefer VectorBT, pandas, NumPy, statsmodels, SciPy, and established domain libraries. Use Nautilus or another mature execution framework only when order timing, fills, or state would materially change the conclusion.
6. Write only the smallest custom code needed for an uncovered study-specific semantic gap. Do not build a generic backtester, optimizer, scheduler, database, research platform, evidence service, or workflow for one study.
7. Match evidence to the claim:
   - descriptive work reports sample-bounded facts;
   - comparative or mechanism work tests stability and strong alternative explanations;
   - predictive work uses forward-only or untouched evaluation and discloses the actual search;
   - strategy candidates add applicable fees, spread, slippage, funding, latency, liquidity, capacity, execution constraints, and simple baselines.
8. Challenge the result with the cheapest robustness checks capable of changing the decision. Stop when a fixed gate fails unless opening more data has explicit incremental value.
9. Save only the question, actual command and method, runnable code, compact results, strongest counterevidence, limitations, and honest conclusion needed to understand or reproduce the decision.

## Keep artifacts lightweight

Use `studies/<research-kind>/<opening-year>/<question-slug>/`. Do not create empty standard files. Markdown, code, compact JSON, and small decision tables belong in Git. Reacquirable raw data, per-bar panels, per-trade outputs, large diagnostics, and caches stay under `HALPHA_RESEARCH_DATA_ROOT` or another documented external location.

Do not introduce mandatory manifests, schema registries, per-file hashes, or complete attempt logs. Record exact source identity only when changed bytes could alter the conclusion and the object cannot be reliably reacquired. Preserve failed attempts only when they explain a decision or prevent repeated waste.

## Conclude and hand off

Use `SUPPORTS_WITHIN_SCOPE`, `DOES_NOT_SUPPORT`, or `INSUFFICIENT_EVIDENCE`. State the strongest counterevidence, uncertainty, and scope. A profitable backtest, model score, correlation, or single live observation does not prove stable Alpha.

For an explicitly owner-selected strategy candidate, prepare a compact framework-neutral handoff containing the fixed rule, data boundary, costs, timing, risk assumptions, unresolved execution gaps, and exact result location. The Halpha product repository independently validates and implements it.

Keep CI short, deterministic, and network-free. Run data refreshes, broad searches, long backtests, live-source checks, and expensive audits locally, and report exactly what ran. Run `python .githooks/check_local_privacy.py --all` before any Git publication. Do not infer authority to commit, push, change product facts, or trade.
