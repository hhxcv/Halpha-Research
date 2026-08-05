# Attempt log

## Before checkpoint

- Repository audit found no existing CFTC/COT study and no compatible result that could be
  extended without violating a failed study's frozen boundary.
- The exact Baur & Smales rule was corrected from an initially considered raw-short change to
  the paper's change in `(long-short)/open_interest`.
- A publication-timing audit found that report dates are not availability dates. The design was
  changed before any outcome result to use each archived weekly page's actual `Updated` date.
- Current-vintage differences require both consecutive values. Availability therefore uses the
  later of the two pages, which is conservative under later corrections.
- The task was split into a predictive gate before any strategy ledger. This prevents a gross
  directional statistic from being mislabeled as a cost-after trading strategy.

No target return, correlation, coefficient, gate result or parameter alternative has been viewed
for this question. The checkpoint will preserve the digest of this pre-checkpoint record.

## Pre-result source-compatibility amendment

- The first frozen fetch exposed that Binance USD-M daily archive objects do not exist before
  2020, although the official USD-M REST endpoint serves the required 2019 BTCUSDT daily rows.
- Before any manifest, lock, target return or result existed, source acquisition was amended to
  use one phase-bounded official REST response for 2019-09-17 through 2019-12-31; all 2020+
  observations remain checksum-verified archives. Signal, action price definition, phase,
  target, statistics and gates are unchanged.

## Development result

- Data preflight passed: 104/104 official weekly pages parsed, page/API OI and leveraged-money
  values matched exactly, the report sequence had no missing week, and 685/685 required Binance
  daily opens were present. Main and replay content digest both equal
  `5c7b30ab2f33ccb914e448b24e7a5874cb131b9b590772187f13993c96e483ae`.
- The 94 release-aligned scored observations had mean signed payoff 1.1260% and 61.70%
  directional accuracy. The signal was positive in all three partial/full calendar years and
  remained +0.7666% after removing the largest 5% absolute-return weeks.
- It nevertheless failed the pre-registered incremental-value gate: HAC signal t=0.872<1.65;
  mean signed payoff was 0.9336 percentage points below always-long; paired bootstrap probability
  of beating momentum was 54.06%<70% and of beating always-long was 30.14%<70%.
- Development gate is `DOES_NOT_SUPPORT_STOP`; evaluation and confirmation were neither fetched
  nor analyzed. No alternative CFTC category, horizon, threshold or timing was tried.
