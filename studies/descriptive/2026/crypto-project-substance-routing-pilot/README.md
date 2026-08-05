# Crypto project substance routing pilot

## Opening question

Can a deterministic 48-asset sample from Halpha's current Binance research
universe be mapped, with bounded public evidence and proportionate manual review,
into useful project-kind, project-substance, token-link and integrity-review routes
without turning provisional labels into fraud, quality, predictability or trading
claims?

## Research contract

- Primary kind: `DESCRIPTIVE`
- Intended claim: fixed-sample discovery and research routing only
- Decision informed: whether Halpha should extend its current market universe with
  a separate project/asset/contract evidence layer after a pilot
- Baseline: the current `research/market-universe/universe.csv` classifications and
  risk flags
- Falsifier: the pilot does not support broader routing if deterministic identity
  mapping, project-kind coverage or evidence routing miss the fixed gates, if
  critical conflicts cannot be reviewed, or if the result depends on silently
  treating an automated security flag as a fraud finding
- Data boundary: current Binance snapshot fixed by the preflight plus public
  CoinGecko, DefiLlama, GitHub and GoPlus snapshots acquired after the sample is
  sealed
- Previously viewed information: Halpha had already inspected the current Binance
  universe, its official subtype distribution and the general capabilities and
  limitations of the selected public sources. No per-asset external result was
  opened for the fixed pilot before `preflight.json` was written.

This study does not rank assets, estimate returns, backtest a strategy, authorize a
product change, or establish that an asset is safe, fraudulent, manipulated or
profitable.

## Fixed sample design

`study.py select` collapses currently trading `CRYPTO_NATIVE` instruments to
base-asset identities and chooses 48 unique assets using fixed, sequential strata:

1. Meme: 10
2. AI: 8
3. DeFi: 8
4. Network/infrastructure: 8
5. Consumer/payment: 6
6. New/event-driven: 4
7. No current subtype: 4

Within a stratum, the algorithm cycles across `A1`, `A2`, `A3`, `A4` and unrated
activity groups. Asset order within each cell is the SHA-256 order of the universe
snapshot identity, stratum, activity group and base asset. Assets selected by an
earlier stratum are not available to a later one. The known current-snapshot bStock
taxonomy issue is excluded by the already documented conservative rule: a default
crypto exposure, no subtype and a base symbol ending in `B` is excluded, with DGB
retained as the documented native-crypto exception.

The representative instrument prefers Binance Spot/USDT, then USDⓈ-M perpetual,
then another dollar-like Spot quote, then the highest-activity remaining
instrument. It is an identity and discovery reference, not a liquidity conclusion.

## Fixed feasibility gates

The pilot supports this bounded routing use only if all of the following hold:

- sample generation is deterministic and contains exactly 48 unique base assets;
- at least 75% receive a bounded CoinGecko identity mapping;
- at least 75% receive a non-unknown project-kind route;
- at least 60% receive a non-unknown project-substance evidence route;
- at least 80% receive an integrity route, including an explicit
  native/unsupported/not-applicable route rather than a false clean result;
- every unresolved identity and every automated material technical flag is either
  manually reviewed or remains explicitly unresolved;
- all adopted public inputs pass recorded byte-identity checks.

These are pilot feasibility gates, not quality scores for individual assets.

## Commands

Run from the repository root with the repository's compatible Python 3.13:

```powershell
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py select
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py fetch-index
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py resolve
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py fetch-details --limit 12 --delay-seconds 8
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py fetch-github --limit 60
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py fetch-goplus --limit 5 --delay-seconds 6
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py analyze
.venv/Scripts/python.exe research/studies/descriptive/2026/crypto-project-substance-routing-pilot/study.py validate
```

Repeat `fetch-details --limit 12` until it reports no missing mapped asset. Fetch
commands refuse to overwrite a manifest identity. The final reproducibility check
uses only the recorded raw identities and does not refresh public data.

## Result

The fixed pilot concludes `SUPPORTS_WITHIN_SCOPE`: the sample can be routed into
bounded research queues, but the result is not an investable watchlist and does
not identify safe assets or scams. See `result.md` for the Chinese decision
readout, `classifications.csv` for all 48 rows, `results.json` for gates and
distributions, and `attempts.md` for failures and corrections.
