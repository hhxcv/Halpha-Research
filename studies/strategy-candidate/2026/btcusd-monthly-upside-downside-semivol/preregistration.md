# Preregistration

## Question and claim

Does the externally fixed BTC monthly upside-volatility/downside-variance exposure rule add
net timing value beyond 1x BTC, lower average exposure, matched volatility and an established
60/90/180-day trend explanation when implemented with real-time scaling and delayed execution?

The only eligible positive claim is that the frozen historical replication justifies proposing a
separately approved forward Demo/paper test. No historical result authorizes real-account use.

## Frozen rule

- Product/data: Coinbase Exchange `BTC-USD`, official daily candles, UTC open prices.
- Within-month simple returns: `r_d = P_(d+1)/P_d - 1`, grouped by interval start month.
- `downvar_m = mean(min(0,r_d)^2)` and `upvar_m = mean(max(0,r_d)^2)`.
- `q_m = sqrt(upvar_m)/downvar_m`.
- Reference month return: `F_m = P_first(m+1)/P_first(m)-1`.
- Raw managed reference return for month `s`: `G_s=q_(s-1)*F_s`.
- After exactly 24 completed raw months, at month `t`:
  `c_t=sqrt(sum_(s<t) min(0,F_s)^2 / sum_(s<t) min(0,G_s)^2)`.
- Target: `w_t=min(1,c_t*q_(t-1))`; long/cash only; no lower tuning, leverage or short.
- Decision price is the first UTC open of month `t`; primary action is the next daily open.
- Monthly explicit BTC/cash ledger, zero cash yield, liquidation at the end boundary.
- Cost per unit turnover: 20/60/100bp favorable/base/stress.

## Frozen sample

- Raw opens: 2015-08-01 through 2026-07-02 inclusive.
- Burn raw managed months: 2015-09 through 2017-08.
- Full actions: `[2017-09-02, 2026-07-02)` with liquidation at the end timestamp.
- Early/cross/later independent ledgers: `[2017-09-02,2021-01-02)`,
  `[2021-01-02,2024-01-02)`, `[2024-01-02,2026-07-02)`.
- These are exposed historical slices, not untouched holdouts.

## Frozen baselines and metrics

- Same-cost 1x buy-and-hold.
- Zero-cost daily constant mix at the candidate base ledger's full-period mean pre-return BTC exposure.
- Zero-cost daily constant mix at the candidate's full-period realized base volatility ratio to BTC.
- Base-cost monthly 60/90/180-day positive-momentum equal vote, transformed once by deterministic
  bisection to match the candidate base ledger's full-period mean pre-return BTC exposure:
  proportional shrink toward cash if the desired exposure is lower, affine shrink toward 1x BTC
  if it is higher. The transform remains in `[0,1]`; favorable/stress reuse the frozen targets.
- Daily total return, CAGR, annualized volatility, zero-cash Sharpe, Sortino, Calmar, maximum
  drawdown, average target/exposure, turnover, actions and per-era results.
- Paired circular 30-day block bootstrap, 2,000 draws, seed 20260723, on daily log-return differences.
- Candidate-versus-B&H monthly circular block bootstrap: 12 months, 5,000 draws, seed 20260723;
  report the one-sided 90% lower bound. Also report delete-one-complete-year relative wealth and
  the share of total relative log wealth contributed by the best three months.

## Frozen gate

The exact gate is the one enumerated in `README.md`; the analyzer encodes the same thresholds.
All checks must pass. Result/replay identity is mandatory. Economic failure is final for this rule.

## Non-selective diagnostics

- target-weight distribution, cap frequency and action count;
- correlation of semivol targets with the raw momentum target;
- exact source, partial-moment, burn-in and action-grid counts.

Diagnostics cannot release a failed gate or select an alternative cap, cost, lag, start date,
semivariance definition, return convention or scaling window.

## Stop rules

- Missing/inconsistent source identity, incomplete grid, undefined signal/scalar or replay mismatch:
  `INSUFFICIENT_EVIDENCE_STOP`.
- Any frozen economic gate failure: `DOES_NOT_SUPPORT_STOP`.
- No rescue variant within this question. A future study needs an independently sourced mechanism,
  a new checkpoint and explicit disclosure of this result.
