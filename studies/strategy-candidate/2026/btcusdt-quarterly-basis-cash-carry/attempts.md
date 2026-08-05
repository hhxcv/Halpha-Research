# Attempts

## 2026-07-23 — pre-result survey and freeze

- Audited existing BTC trend, Donchian, valuation, funding and perpetual carry studies. No current BTC candidate is `SUPPORTS_WITHIN_SCOPE`; adjacent K-line and funding-threshold searches are excluded.
- Surveyed primary and academic work on dated-futures carry, convergence, constrained arbitrage capital, costs and basis risk.
- Queried only official archive prefixes and current read-only `exchangeInfo` metadata. Confirmed historical `BTCUSDT_YYMMDD` USD-M archives from 2021 onward and current `CURRENT_QUARTER` / `NEXT_QUARTER` contract identities. No historical quarterly price was opened before the checkpoint.
- Froze one rule, one 60-to-7-day observation window, next-8h-open actions, a 24-hour pre-delivery exit, fully-funded capital, 16/24/40bp costs, a 4% active-time capital hurdle and sequential gates.
- Chose pre-delivery exit because current official materials do not provide a sufficiently clear, stable USD-M historical settlement rule for every archived contract; the candidate does not need that assumption.
- Next step: implement checksum-pinned data preparation and development-only replay. Evaluation remains inaccessible unless the generated development gate authorizes it.

## 2026-07-23 — pre-result source boundary

- Verified 71 of 72 expected development archives against official checksum objects.
- The only missing object is `BTCUSDT_210326-8h-2021-01.zip`; the first contract therefore lacks 2021-01-25 through 2021-01-31 of its fixed observation window.
- Before calculating any price return, fixed the treatment to `INELIGIBLE_SOURCE_START`. The contract is not started late, imputed or silently removed; the other 11 contracts must be complete for development data PASS.

## 2026-07-23 — development decision

- Development data quality passed for the 11 scoreable contracts; the pre-excluded first contract remained visible in the audit.
- Only `BTCUSDT_210625` and `BTCUSDT_211231` crossed the fixed entry hurdle. Both had positive stress excess and shrinking basis, but both belong to 2021.
- Aggregate stress realized return was +2.68% and active-time-hurdle excess was +1.37%; minimum-entry, minimum-year and year-concentration gates failed.
- Classified `INSUFFICIENT_EVIDENCE_STOP`; did not fetch or open evaluation/confirmation archives.
- Replayed development from the pinned archives and reproduced content digest `7ae0a3154b63ca997ccf657f19901a3a6c033fff390a6f120ea1ac11dea8da90`.
