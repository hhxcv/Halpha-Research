# Attempts

## 2026-07-23 — pre-result freeze

- Audited all current BTC trend, Donchian, valuation, carry and volatility-target evidence. No current BTC strategy is qualified; an exposed 10%/90-day/0.5x Spot risk target makes this the second related volatility-management specification.
- Chose the single current S&P Bitcoin DRC40 parameter set rather than selecting a target or decay from BTC outcomes.
- Fixed Binance-specific adaptations, next-open timing, explicit spot ledger, 12/15/20bp costs, zero cash yield, a zero-cost equal-average-exposure primary baseline and sequential gates before reading 2018–2021 outcomes.
- No 20%/30%/50% target, adjacent decay, threshold or frequency will be run. Evaluation and confirmation remain inaccessible unless their previous gate authorizes release.

## 2026-07-23 — development result and stop

- Verified 58 official Binance archives with zero missing objects, malformed rows, illegal OHLC rows or required-grid gaps. The end-exclusive 2022-02-04 archive contributed only its parsed open.
- Froze checkpoint, manifest and implementation before parsing the price path. The main run and independent replay produced the same canonical digest, `ebb5d446d1c71eedb2e4ecafa540269468fa931afa8c5d765c2c15e86e3c7c0b`.
- The fixed transfer earned positive base/stress returns but failed the pre-registered drawdown, Sharpe-advantage, Calmar-advantage and paired-block-evidence checks. Classification: `DOES_NOT_SUPPORT_STOP`; `holdout_authorized: false`.
- Did not download or analyze evaluation/confirmation data. No rescue target, decay, cap, band, frequency, trend overlay or cash yield was tried.
