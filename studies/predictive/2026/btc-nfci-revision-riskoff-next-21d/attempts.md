# Attempt log

## Before checkpoint

- The prior BTC valuation-range study explicitly excluded NFCI because its historical vintages were
  not then reconstructed. ALFRED's as-released vintages close that data-timing gap, so this is a new
  single-variable predictive question rather than another feature added to the failed range model.
- External work was surveyed before local BTC outcomes. Chicago Fed supports continuous `T-1`
  revision and a three-week horizon for VIX, not a BTC rule. Karau/IMF motivate a bounded post-2020
  risk-asset regime; NY Fed and Liu-Tsyvinski provide strong null/price-momentum alternatives.
- An initial binary proposal `revision > 0.05` was rejected by independent pre-result review. The
  threshold was only a chart highlight in the source and would discard most weekly information. No
  event count, event date or BTC return was inspected. The frozen question now uses one continuous
  coefficient scaled by 0.05; threshold-conditional BTC outcomes are prohibited.
- The same review required latest released NFCI level, pre-release VIX level/change and BTC momentum,
  full-row joint block bootstrap, purged boundaries, collinearity preflight, leave-year-out and
  maximum-revision dependency-block deletion. These were fixed before checkpoint.
- The 2021 start is the first full calendar year after the externally documented late-2020 BTC
  monetary-policy regime change. The 2024-01-11 split is the U.S. spot-ETF trading boundary. Neither
  was selected from this study's BTC outcomes.
- Visual and extracted-text review of the nine-page Chicago Fed technical report confirmed the exact
  change dates and whether they were scheduled release dates. Non-release change dates map to the
  next possible public ALFRED vintage; all mapped rows are excluded from analysis but retained in the
  adjacent vintage sequence.
- A separate source-feasibility audit verified credential-free `requests` access. ALFRED is
  downloaded as official complete `All Observations` vintage columns in adaptive chunks (start at 32
  and bisect on timeout/5xx); this reuses the first-party complete-snapshot capability instead of
  implementing a sparse-delta state machine. Source identity uses normalized POST parameters plus
  extracted-member and merged-table hashes because identical ZIP content can have different
  container bytes. Actual year-end vintage gaps are preserved.
- The phase vintage ranges and duplicate audit snapshots were fixed before code and outcomes:
  development `2020-12-30/2023-12-20` with audits at baseline, `2021-12-22`, `2022-08-03` and final;
  post-ETF `2024-01-04/2026-06-24` with audits at baseline, `2024-05-08`, `2025-06-04` and final.
- The same audit fixed VIX to the latest nonmissing close strictly before the release date, rather
  than assuming the FRED copy of the release-day close was already published before the next UTC
  open. Coinbase candles are requested in bounded chunks, filtered to half-open request intervals,
  sorted and deduplicated because the API is reverse ordered and includes the end-boundary bar.
- All historical phases are already exposed by other Halpha work. Passing cannot be called untouched
  confirmation, and cross-study optional stopping is explicitly retained in the conclusion boundary.
- Static implementation review found that the bound ALFRED listing has a real 22-day gap from
  `2022-12-14` to `2023-01-05`. The later release's `T-1` cannot exist in the earlier as-of snapshot,
  so the row is mechanically excluded as `listed_vintage_gap`; missing adjacent values across a
  normal Wednesday/holiday-Thursday cadence remain a source failure. This was fixed and documented
  before checkpoint and before any target return was computed.
- The same pre-checkpoint review required every later command to verify both the frozen
  `research/requirements.txt` SHA-256 and the Python/numpy/scipy/statsmodels versions recorded at
  checkpoint, rather than merely recording them. No source or BTC outcome was opened for this fix.
- Source-identity review also removed ALFRED ZIP byte length and the download-page container hash
  from the semantic digest. They remain transport-bound in the manifest, while the semantic source
  identity now uses normalized requests, extracted-member hashes, the exact listed vintage dates and
  the merged NFCI table hash. This prevents equivalent ZIP/HTML container changes from masquerading
  as data changes and was fixed before checkpoint.
- The final independent static audit required baseline and technical-change vintages to pass the same
  release-weekday, nonempty-snapshot and latest-covered-Friday checks before they can serve as the
  previous state for a later analytic row. `py_compile`, `ruff check` and every CLI help path passed in
  the declared research environment. The audit found no remaining sample, timing, sequencing or gate
  defect and did not run a fetch, checkpoint, regression or outcome calculation.
- The first frozen `development_replay` fetch failed before creating a source manifest: ALFRED POSTs
  through Python `urllib` timed out repeatedly down to a single vintage and finally closed the remote
  connection. The fixed cache contained only the already-bound download-page HTML; no preflight,
  target return or result existed. The failed checkpoint was preserved as
  `checkpoint_transport_failed.json`. The POST transport was then replaced with the mature `requests`
  package already pinned in the research environment—the same client that had passed the earlier
  no-value schema probe—and its version was added to the runtime lock. This is a source-access
  implementation repair only; the question, dates, fields, exclusions, model and gates did not change.
- The renewed fetch still timed out down to one vintage. A no-value transport probe then isolated the
  cause: in the same research environment and for identical normalized POST fields, the default
  `requests` client received a valid official ZIP in 0.92 seconds, whereas supplying a browser or
  `Halpha-research/1.0` user agent timed out. The second failed checkpoint was preserved as
  `checkpoint_transport_failed_user_agent.json`; the POST-only custom user agent was removed and no
  other request parameter or research rule changed. The probe printed only status, timing and ZIP
  member names, not NFCI or BTC values.

Before renewing the checkpoint after this transport-only repair, no active checkpoint, source
manifest, preflight, target outcome, regression, conditional return or phase result existed.

## After outcome lock

- The final default-`requests` fetch completed in 16.6 seconds and bound all 154 listed development
  vintages, four exact duplicate audits, VIX controls and Coinbase daily opens. The predictor-only
  preflight passed all checks with 144 rows before the result lock was written.
- Main analysis and deterministic replay produced the same semantic digest. The primary `beta_x` was
  `+0.0212623` with HAC(3) `t=+0.9486`; the bootstrap 95th percentile was `+0.0561419`. Both fixed-era
  coefficients were positive, two of three leave-year-out coefficients were positive, and deleting
  the maximum-revision dependency block increased the coefficient to `+0.0261785`.
- All six frozen outcome gates failed. The development conclusion is `DOES_NOT_SUPPORT_STOP`, the
  post-ETF phase remains sealed, and no neighboring threshold, horizon, control, nonlinear model or
  reverse-sign trading rule was opened.
