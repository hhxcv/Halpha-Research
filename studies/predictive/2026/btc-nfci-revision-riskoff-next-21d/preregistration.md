# Frozen preregistration

## One question

In the post-2020 institutional BTC regime, does the continuous real-time revision to the NFCI
`T-1` value predict a lower next-21-calendar-day BTC-USD return after the next actionable daily
open, beyond the newly released NFCI level, pre-release VIX state and BTC's own 21-day momentum?

This is a predictive association, not a causal monetary-policy shock and not a strategy PnL.

The fixed external cache root is
`${HALPHA_RESEARCH_DATA_ROOT}/btc-nfci-revision-riskoff-next-21d/2026-07-23-v1`.
CLI output evidence remains in this study directory. A different cache root is a different evidence
identity and cannot be substituted after checkpoint.

## Point-in-time construction

For adjacent public NFCI vintages `r-1` and `r`:

```text
T_r = latest observation Friday covered by vintage r
T_minus_1_r = T_r - 7 calendar days
revision_r = NFCI_r(T_minus_1_r) - NFCI_(r-1)(T_minus_1_r)
x_r = revision_r / 0.05
current_level_r = NFCI_r(T_r)
```

- Request ALFRED `Observations by Vintage Date, All Observations` (`file_type=2`) for every
  consecutive listed vintage in the phase range, including excluded technical-change releases.
  Every column is a complete as-of snapshot over the bounded observation range; no value is filled
  along either the observation or vintage axis.
- Re-download and reconcile the fixed audit vintages before any BTC outcome is opened. A mismatch is
  `DATA_FAILURE_STOP`.
- Require `T_r` to be a Friday and exactly the most recent Friday before the release; require
  `T_minus_1_r` in both adjacent vintage states. No interpolation is allowed.
- If two consecutive dates in the bound ALFRED listing are more than eight calendar days apart and
  the earlier as-of snapshot therefore cannot contain the later release's `T_minus_1_r`, exclude that
  row as `listed_vintage_gap`. A missing adjacent value at a cadence of eight days or less is a source
  failure. Never synthesize a skipped year-end release.
- Accept only ALFRED vintage dates consistent with the official Wednesday/holiday-Thursday release
  rule. The release timestamp is 08:30 `America/New_York` on that date.
- `action` is the first Coinbase BTC-USD UTC 00:00 daily open strictly after the release timestamp.
- `vix_pre_release` is the latest valid VIX close with `observation_date < release_date` and maximum
  staleness seven calendar days. `vix_delta5` is the log difference from exactly five earlier valid
  VIX observations. No calendar fill is used. The release-day close is deliberately unavailable.
- `btc_mom21 = log(P_action / P_(action-21d))`.
- Primary outcome `R21 = P_(action+21d) / P_action - 1`. Diagnostic log outcome is
  `log(P_(action+21d) / P_action)`. The dependency interval is half-open
  `[action, action+21d)`; touching endpoints do not overlap.

No binary BTC outcome conditional on `revision > 0.05`, neighboring threshold, revision lag,
horizon, NFCI level signal, ANFCI, interaction, nonlinear model, classifier, alternative price
source or extra macro variable may be opened after checkpoint.

## Fixed technical-change exclusions

The official report's change date is mapped to the first public NFCI vintage that could contain the
change. These analytic rows are excluded, but their complete columns remain in the adjacent vintage
sequence:

| Official change date | Excluded ALFRED vintage |
|---|---|
| 2021-12-17 | 2021-12-22 |
| 2022-07-28 | 2022-08-03 |
| 2023-02-10 | 2023-02-15 |
| 2023-03-17 | 2023-03-22 |
| 2023-08-11 | 2023-08-16 |
| 2023-09-22 | 2023-09-27 |
| 2023-12-22 | 2023-12-28 |
| 2024-05-08 | 2024-05-08 |
| 2025-06-04 | 2025-06-04 |

For dates that were not themselves scheduled releases, the next listed Wednesday/holiday-Thursday
vintage is the first possible public implementation. No result-dependent exclusion is allowed.

## Phases and purging

- `development_replay`: `2021-01-01 <= action` and `action+21d <= 2024-01-11`.
  Fixed eras: `[2021-01-01, 2022-01-01)` and `[2022-01-01, 2024-01-11)`.
  Request every listed ALFRED vintage from baseline `2020-12-30` through `2023-12-20`, inclusive,
  with observation dates bounded to `2020-11-01/2023-12-15`.
- `post_etf_replay`: `2024-01-11 <= action` and `action+21d <= 2026-07-22`.
  Fixed eras: `[2024-01-11, 2025-01-01)` and `[2025-01-01, 2026-07-23)`.
  Request every listed ALFRED vintage from baseline `2024-01-04` through `2026-06-24`, inclusive,
  with observation dates bounded to `2023-12-01/2026-06-19`.

The development label must end at or before the ETF boundary. A post-ETF label must start at or
after it. Every row whose half-open target interval strictly crosses a fixed era boundary is excluded
from the phase table; a target ending exactly at the boundary is retained in the earlier era.
The 2026-07-22 price cutoff is fixed before outcomes; an in-progress later candle is never used.

The phase order is development then post-ETF. Any failed development gate seals post-ETF data.
Both are `SEQUENTIAL_REPLAY_NOT_UNTOUCHED_HOLDOUT`.

Fixed duplicate full-vintage audits are:

- development: `2020-12-30`, `2021-12-22`, `2022-08-03`, `2023-12-20`;
- post-ETF: `2024-01-04`, `2024-05-08`, `2025-06-04`, `2026-06-24`.

Each audit date is fetched separately with the same observation bounds and `file_type=2`; its NFCI
column must exactly equal the matching column in the chunked phase table. The baseline vintage is
used only to construct the first adjacent revision and is never an analytic row.

## Predictor-only preflight

Before opening `R21`, every check must pass:

- complete and hash-bound ALFRED, VIX and Coinbase source identities;
- 100% exact agreement at the fixed duplicate full-vintage audits;
- every requested ALFRED vintage column is returned exactly once; documented year-end vintage gaps
  are retained and no synthetic weekly release is inserted;
- no missing/duplicate VIX or BTC control rows after declared exclusions;
- at least 140 eligible development rows and 100 eligible post-ETF rows, with at least 40 rows in
  each fixed era;
- positive and negative raw revisions each comprise at least 20% of eligible rows, and revision IQR
  is strictly positive;
- on the z-scored predictor/control matrix, condition number <=30 and revision VIF <=5;
- every phase boundary and 21-day target endpoint can be satisfied using the fixed price coverage.

The preflight may record counts of `revision > 0.05` and `< -0.05` without dates, but those counts are
not a gate and their BTC outcomes remain unopened.

## Primary model and inference

The one decision model is:

```text
R21 ~ const + x + current_level + log(vix_pre_release) + vix_delta5 + btc_mom21
```

- Fit statsmodels WLS. Each fixed era has total weight `1 / number_of_eras`; rows are equal within
  era. Normalize weights to mean one.
- Primary covariance is HAC with `maxlags=3` and small-sample correction.
- The primary decision coefficient is `beta_x` on simple return. Log-return fits are diagnostics and
  cannot rescue or veto the decision.
- Joint moving-block bootstrap the complete ordered rows, separately within each era, using circular
  contiguous blocks of four weekly observations. Refit the same WLS model on 5,000 draws. Seed is
  20260723 for development and 20261723 for post-ETF.
- Report the percentile distribution and its 5th/95th percentiles. Resampling predictor, controls and
  outcome separately is forbidden.

## Identical phase gate

All checks must pass in development and, if opened, post-ETF:

1. `beta_x <= -0.05`: a +0.05 tighter revision predicts at least five percentage points lower
   21-day simple return after controls.
2. HAC `t(beta_x) <= -1.65`.
3. The bootstrap 95th percentile of `beta_x` is below zero.
4. The same model fit separately in both fixed eras has `beta_x < 0` in each.
5. Leave one action calendar year out at a time; every refit has `beta_x < 0`.
6. Find the earliest row tied for maximum absolute raw revision. Remove every row whose target
   interval overlaps that row's target interval, then refit. The reduced-sample `beta_x <= -0.025`.

Robustness checks only veto; they cannot rescue a failed primary gate. Later thresholds are not
weakened for sample size.

Every robustness refit reuses the original era labels and gives equal total weight to the remaining
nonempty fixed eras. If removing a calendar year empties one fixed era (notably 2021 or 2024), the
refit uses the other nonempty era rather than inventing a replacement boundary. A robustness sample
with fewer than 40 rows or a rank-deficient design fails the gate.

## Decision

- Source, snapshot, timing, sample or collinearity failure:
  `INSUFFICIENT_EVIDENCE_STOP`.
- Any outcome gate failure: `DOES_NOT_SUPPORT_STOP` and seal later data.
- Both phases pass: `SUPPORTS_HISTORICAL_SEQUENTIAL_SCREEN_REQUIRES_FUTURE_CONFIRMATION`.

Even the last status is not a stable predictive claim because prior Halpha work has exposed these BTC
periods and this is at least one of many candidate screens. Independent confirmation requires a
separately frozen set of future NFCI releases and contemporaneously saved source versions. Only after
that confirmation may a separate strategy study choose one frozen exposure mapping, model execution
costs and compare total wealth with BTC buy-and-hold. No status here authorizes Demo or real trading.
