# Frozen preregistration

## Question and mechanism

Does the sign of the weekly change in CFTC CME standard-Bitcoin leveraged-money net position
share predict the next seven-day BTCUSDT perpetual open-to-open return after the signal is
actually public, beyond prior seven-day BTC momentum and an always-long baseline?

The proposed mechanism is positioning information or crowded-risk adjustment. A competing
explanation is that leveraged-money shorts hedge basis trades, in which case the directional
relationship should weaken after proper release timing or after the 2024 ETF regime shift.

## Frozen transformations

- Predictor: `sign(((long-short)/OI)_t - ((long-short)/OI)_(t-1))`.
- Zero difference: no signal and excluded from scoring; nonzero-signal coverage is gated.
- Values: OI and leveraged long/short are parsed from each hashed archived weekly page and must
  exactly match the phase-bounded Socrata response; a mismatch is a data failure.
- Availability: later of current and previous page availability. A normal timely Friday uses
  15:30 America/New_York. Known backlog, non-Friday, or >4-day-lag updates wait until the full
  Eastern `Updated` date has ended. Action is the first later UTC 00:00 daily open.
- Same-day backlog: keep only the latest report date available for that action open.
- Target: simple BTCUSDT USD-M perpetual return from action open to action+7 calendar days open.
- Control: simple return from action-7 days open to action open.
- Momentum comparator: sign(control) times target; exact zero takes no position.
- Always-long comparator: target itself.
- HAC regression: `future_return ~ const + lag7_return + signal`, Newey-West maximum lag 4.
- Bootstrap: 5,000 paired circular moving blocks of four sequential scored action observations
  after zero signals and same-action backlog consolidation; fixed seed 20260723 plus a phase
  offset. It is an observation-sequence, not equal-calendar-time, resample.
- Tail test: remove the largest `ceil(5% * n)` observations by absolute future return, then
  recompute mean signed payoff. No alternative trimming fraction is tested.

No level signal, outright-short signal, z-score, threshold, other CFTC category, other horizon,
interaction, basis control, funding control or model family may be introduced after checkpoint.

## Frozen gates

All checks in a phase must pass.

| Check | Development | Evaluation | Confirmation |
|---|---:|---:|---:|
| Minimum scored observations | 80 | 110 | 105 |
| Parsed official availability pages | 100% | 100% | 100% |
| Nonzero-signal coverage | 95% | 95% | 95% |
| Minority signal share | 20% | 20% | 20% |
| Mean signed 7d payoff | 0.30% | 0.20% | 0.10% |
| Directional accuracy | 53% | 53% | 51% |
| HAC signal coefficient | > 0 | > 0 | > 0 |
| HAC t statistic | >= 1.65 | >= 1.28 | >= 0.00 |
| Bootstrap P(mean signed > 0) | 80% | 75% | 65% |
| Mean signed > momentum mean | strict | strict | strict |
| Bootstrap P(signed > momentum) | 70% | 65% | 55% |
| Mean signed > always-long mean | strict | strict | strict |
| Bootstrap P(signed > always-long) | 70% | 65% | 55% |
| 5% tail-trimmed mean signed | > 0 | > 0 | > 0 |
| Positive calendar-year means | at least 2 | at least 2 | at least 2 |

The 0.30% development hurdle is materially below the paper's reported 2.13% weekly mean but
large enough to warrant a later cost ledger. Confirmation thresholds are weaker only because it
is an explicit structural-break test; it still cannot reverse an earlier failure.

## Decision rule

- Any failed phase: `DOES_NOT_SUPPORT_STOP`; keep all evidence and do not open later phases.
- Three passed phases: `SUPPORTS_PREDICTIVE_CANDIDATE`; only then open a separately frozen
  strategy study with explicit capital, shorting, cost, funding and liquidation semantics.
- Data failure or unavailable official timing: `INSUFFICIENT_EVIDENCE_STOP`.
- No result creates a product strategy, Demo plan, real-account action or capital authorization.
