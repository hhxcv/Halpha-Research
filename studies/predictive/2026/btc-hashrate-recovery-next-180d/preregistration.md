# Frozen preregistration

## Question

Does the HashRate recovery component alone—its 30-day SMA crossing above its 60-day SMA—predict
a superior next-180-day BTC return versus both a 10/20-day PriceUSD SMA recovery event and an
era-matched unconditional 180-day return?

## Fixed calculations

- One signal: HashRate SMA30 crosses from `<=` to `>` SMA60 on complete day `t`.
- Price comparator: PriceUSD SMA10 crosses from `<=` to `>` SMA20 on complete day `t`.
- Complete windows only; no missing-day interpolation. The cross is exactly
  `SMA30_t > SMA60_t && SMA30_(t-1) <= SMA60_(t-1)`.
- Coin Metrics has no preserved historical publication SLA. Treat `t+2` only as a conservative
  evaluation date. Target anchor `PriceUSD_(t+2)` and end `PriceUSD_(t+182)` are predictive
  reference-price labels, not executable fills or PnL.
- Outcomes: simple return and log return. Positive hit means simple return `>0`.
- Unconditional comparator: every eligible reference day in the same fixed eras, using the
  identical `t+2/t+182` outcome.
- Events whose target intervals overlap form one connected overlap cluster. This is equivalent to
  consecutive reference dates being at most 180 days apart. Average member outcomes within each
  cluster; then weight clusters equally within each era and eras equally. A cluster crossing an era
  boundary belongs to the era containing its first reference date; never split an overlapping
  cluster to improve era counts.
- The price-event and unconditional baselines use exactly the candidate's fixed era set and the
  same era-equal aggregation. Weighted medians and hit rates use cluster weights
  `1 / (era_count * clusters_in_era)`.
- Bootstrap: 5,000 draws, seed 20260723 plus phase offset. Resample candidate and price cluster
  means independently within each era; resample unconditional outcomes within each era in circular
  180-day blocks. Report simple- and log-mean probabilities that the candidate beats each baseline.
- Best-cluster removal: remove the candidate cluster with the largest mean simple return and remove
  all price clusters and unconditional labels whose complete target intervals overlap that cluster's
  target span. Recompute all three era-matched aggregates; no alternative influence rule is allowed.
- `pre_publication_replay` eras: 2010-09-16/2012-11-27, 2012-11-28/2016-07-08,
  2016-07-09/2019-10-29.
- `post_publication_replay` eras: 2019-10-30/2024-04-19 and 2024-04-20/2026-01-20.

No neighboring HashRate windows, price-confirmed combined signal, threshold, halving filter,
valuation variable, alternative outcome horizon or exit is tested. In particular, this is not the
complete Hash Ribbons H-to-P confirmation rule; the price cross is only a baseline and cannot rescue
a failed HashRate component.

## Pre-publication replay gate

All checks must pass:

- at least 12 HashRate events and 6 overlap clusters, with at least two candidate clusters and two
  price clusters in every one of the three fixed eras;
- candidate era-equal mean and weighted-median simple return are positive; weighted positive-return
  hit rate >=60% and strictly exceeds both era-matched baselines;
- candidate mean simple return exceeds each baseline by at least 10 percentage points;
- candidate weighted-median simple return and era-equal mean log return strictly exceed each baseline;
- cluster/block bootstrap probability of beating each baseline is >=80% separately for simple and
  log means;
- after deleting the best candidate cluster and its overlapping baseline calendar blocks, candidate
  mean simple and log returns remain positive and strictly exceed both recomputed baselines.

The 10pp margin is an economic screen against a sparse event being merely positive during BTC's
long-run drift. It was fixed before event outcomes were calculated.

## Post-publication sequential replay gate

All checks must pass:

- at least 4 candidate overlap clusters, with at least two candidate clusters and two price clusters
  in each of the two fixed eras; fewer are `INSUFFICIENT_EVIDENCE_STOP`;
- all return, hit-rate, 10pp excess, bootstrap and best-cluster-removal checks are identical to the
  pre-publication gate, including the >=80% bootstrap threshold.

The 2019-10-30 split is the original public-rule date, not a data-selected boundary. Both phases use
current-vintage history already broadly exposed by another Halpha study, so neither is independent
confirmation. Pre-publication failure seals the later replay. Passing both phases supports only a
historical predictive screen (`SUPPORTS_WITHIN_SCOPE`). Independent confirmation requires a
separately frozen, sufficient set of future events and contemporaneously saved data versions; one
new event is not confirmation. It does not authorize a strategy, Demo, capital, or a real-account
action. A later strategy study must use exchange execution prices, costs and B&H, and must not
reuse the reference-price returns as PnL.
