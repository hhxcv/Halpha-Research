# Attempts

## 2026-07-23 — prior art, de-duplication and pre-result freeze

- Selected the published upside-volatility/downside-variance rule after the fixed S&P DRC40
  transfer and the real-time NFCI revision question both failed their frozen gates.
- Verified that the mechanism differs mechanically from total-volatility control and 60/90/180-day
  direction rules, but classified it within the same broad BTC dynamic long/cash beta family.
- Preserved the contrary repository results and made equal-exposure, volatility-matched and
  exposure-matched momentum baselines mandatory.
- Rejected full-sample scaling as look-ahead. Fixed a 24-month burn-in and expanding real-time
  scalar, exactly one 1x cap, delayed next-day execution, 20/60/100bp costs and one result gate.
- Added delete-one-year, best-three-month concentration and a 12-month block-bootstrap lower-bound
  gate before outcomes, because the largest published gains could otherwise be driven by a few
  crash/rebound months. Retained the paper's explicit 24-month real-time burn-in rather than
  inventing a longer initialization.
- Probed only Coinbase endpoint availability/count/timestamps for 2015-08-01 to 2015-09-01;
  no prices or return summaries were read. No strategy outcome had been computed at freeze time.
- The first result-free preflight showed that proportional scaling plus a 1x cap cannot match the
  candidate's mean target because zero-momentum months remain zero. Before the result lock, replaced
  that mechanically impossible comparator with a single affine shrink toward cash or 1x BTC that
  exactly matches mean exposure, preserves momentum ordering and stays in `[0,1]`. No candidate or
  benchmark return was computed or read.
- Independent static review then found that matching mean target weight still leaves unequal realized
  beta because both ledgers drift within the month. Before the result lock, changed both the constant
  long and momentum counterfactuals to the candidate base ledger's actual mean pre-return exposure;
  the momentum affine coefficient is solved deterministically on exposure, never on performance.
  Also made qualification reject identical input/replay paths. No strategy outcome was run.

## 2026-07-23 — frozen historical result and stop

- Locked checkpoint, official-source manifest, result-free preflight and implementation before the
  first strategy outcome. Main and separate replay returned the same canonical digest,
  `dc88b2faa7f39c24b5e2ba618fbe79b18d72b513e863a31c244c543a24c7e978`.
- The base rule returned +793.33% versus +1,097.38% for same-cost 1x BTC. Its maximum drawdown
  improved by 11.33pp but remained -72.47%; CAGR, Sharpe and Sortino were all below B&H.
- At the same actual mean BTC exposure of 0.7682, the candidate also lost to zero-cost constant
  exposure (+880.92%) and the exposure-matched momentum counterfactual (+1,206.45%).
- The frozen gate classified the rule `DOES_NOT_SUPPORT_STOP`. No boundary-open execution,
  lower fee, alternative cap, longer burn-in, data-source splice or signal overlay was run.
