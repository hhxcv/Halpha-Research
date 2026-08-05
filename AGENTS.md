# Halpha Research AI Entry Point

## Authority

- Stable value, boundary, reuse, and complexity rules come from `docs/PROJECT-PRINCIPLES.md`.
- `README.md`, `studies/README.md`, and each study's own materials own current repository usage and the historical study facts they state. Do not rewrite historical results merely to match new guidance; redact non-semantic local paths and personal identifiers as required by the project principles.
- For research, backtests, market analysis, evidence review, or strategy-candidate work, use `.agents/skills/research-halpha/SKILL.md`.

## Repository boundary

- Keep this repository independent from Halpha product runtime, credentials, account data, databases, configuration, and exchange-changing endpoints.
- The final value is better long-term risk-adjusted net profitability, not more studies or artifacts. Research does not guarantee profit and never authorizes capital use or live trading.
- Require a named current decision consumer. Prefer existing studies, maintained libraries, established methods, and the smallest question-specific code.
- Do not add a research platform, workflow service, database, schema registry, mandatory manifest, or hash registry without a measured recurring need and lower whole-life complexity.

## Work baseline

- Preserve unrelated work and historical findings. Obtain explicit authority for commit, push, product handoff, external mutation, or trading action.
- The local-privacy and network-egress boundary is owned by `docs/PROJECT-PRINCIPLES.md`. Before commit or push, run `python .githooks/check_local_privacy.py --all`; never bypass the repository hooks or publish a rejected revision.
- Fix a falsifiable question and stop condition before opening the target outcome. Treat negative and insufficient results as valid outcomes.
- Keep conclusions, runnable code, limitations, and compact results in Git; keep reacquirable or large data and outputs in the documented external data root.
- Keep CI short, deterministic, and network-free. Run long data, search, backtest, or external-source checks locally when justified by the decision value.
