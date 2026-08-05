# Attempt log

## Before checkpoint

- Repository audit found no exact HashRate SMA30/60 recovery question. The prior valuation study
  used `hashrate_growth_365d`, so this is disclosed as a second, externally fixed HashRate
  transformation rather than a new raw factor.
- The source rule's optional 10/20-day price confirmation is not added to the candidate. It is a
  comparator because published evidence says price may lead HashRate.
- The original “hold to cycle peak” outcome was rejected because the peak is unknowable in real
  time. One 180-day horizon is fixed instead.
- The existing Coin Metrics snapshot is reused by exact hash. No event return, event date list,
  baseline mean, bootstrap result, or alternative window was inspected before checkpoint.
- An independent pre-result specification audit rejected the initial 2022-10-04 split as a false
  confirmation because the same current-vintage 2010-2026 history had already been broadly viewed.
  Before any checkpoint or outcome calculation, phases were replaced by the external publication
  date 2019-10-30 and labeled sequential replays; only post-checkpoint future events can confirm.
- The same audit found pooled events and pooled daily baselines would overcount one BTC cycle.
  Before outcomes, the estimand changed to overlap-cluster means, fixed-era equal weighting,
  stratified block bootstrap and whole-cluster influence deletion. The 10pp threshold remains an
  opportunity-cost screen, not a claim of statistical significance.
- The candidate remains HashRate 30/60 only. Full Hash Ribbons (hash recovery followed by price
  momentum confirmation) was explicitly excluded before results rather than retained as a rescue arm.

## Frozen predictor-only preflight stop

- The checkpoint was created with content digest
  `e6f2946f64f83df0dd755c318a58a2e43075f5079b2333faa1974518e8ab4894` only after two
  independent static reviews returned GO.
- Source quality passed: 5,848/5,848 valid daily rows, no duplicate or missing calendar dates, and
  the fixed raw SHA matched.
- Without computing an event date or any target return, the pre-publication predictor-only preflight
  found 11 HashRate events in 5 connected overlap clusters. The frozen minima were 12 events and
  6 clusters; the first fixed era contained only one candidate cluster rather than two.
- The 80 price-cross events formed one connected 180-day-label cluster. It therefore could not
  supply the frozen minimum of two independent comparator clusters in every era.
- The study stops as `INSUFFICIENT_EVIDENCE`. No pre-result lock was created, no target return was
  calculated, and `post_publication_replay` remains unopened. Windows, horizon, clustering and
  comparator rules are not changed to rescue the question.
