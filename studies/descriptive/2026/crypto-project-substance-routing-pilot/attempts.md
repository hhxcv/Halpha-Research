# Attempts

1. 2026-07-27: reviewed current L2/L3 research semantics, the L4 independent
   research boundary, `research/README.md`, `research/studies/README.md`, the
   current market-universe methodology audit and overlapping studies.
2. 2026-07-27: confirmed the worktree was clean at baseline commit
   `3c003bcf6f7ca924e7676be5b7fc35cb45cc8880`; no research virtual environment
   existed in this worktree, so the dependency-free study uses the documented
   system Python 3.13.14 and standard library only.
3. 2026-07-27: fixed a descriptive 48-asset, seven-stratum pilot and feasibility
   gates before opening any per-asset CoinGecko, DefiLlama, GitHub or GoPlus
   result. Existing Binance subtype counts and the known bStock taxonomy issue
   were already viewed and are recorded as exposed baseline information.
4. 2026-07-27: the first identity pass mapped 29/48 assets because ticker-only
   matching could not resolve 17 symbol collisions and two Binance alias or
   multiplier tickers. Reviewed each conflict against the frozen CoinGecko
   index, the current Binance instrument identity and, where available, Binance
   Academy or listing evidence. The resolver was corrected to allow a manual
   alias override only when the target id exists in the frozen full index; the
   sample, claim, field meanings and gates were not changed.
5. 2026-07-27: the initial 2.5-second CoinGecko detail cadence stored 20
   immutable responses before repeated public API throttling left the process
   in retry backoff and exceeded the local four-minute command limit. Stopped
   only that orphaned pilot fetch process after confirming its command line,
   retained the 20 verified responses, and exposed an eight-second default
   detail cadence. This is a retrieval-only correction.
6. 2026-07-27: the first linked GitHub repository returned HTTP 404. Added a
   durable `github_fetch_failures.json` record and exclusion on rerun, then
   continued other repositories. A stale or inaccessible aggregator link is
   explicitly not interpreted as project inactivity.
7. 2026-07-27: GoPlus accepted multi-address requests but returned only the
   first address of each chain batch, leaving 23 EVM contracts without a
   result. Preserved those raw batch responses and changed subsequent retrieval
   to one request per still-missing contract. This corrects retrieval only and
   does not treat an absent API result as a clean security finding.
8. 2026-07-27: the first individual-contract pass produced 10 valid results,
   then 13 HTTP-200 payloads with GoPlus application code 4029 (`too many
   requests`). Preserved those payloads and corrected the collector to validate
   the application code, write versioned retries, limit each pass to five
   contracts, delay between requests and stop a pass on the first 4029.
9. 2026-07-27: conflict review found that a unique DefiLlama ticker match linked
   Caldera (ERA) to the unrelated Eteria protocol. Tightened protocol identity
   matching to require an exact project name and surfaced unique-symbol/name
   conflicts as unresolved. Also made stored GitHub 404 outcomes visible in the
   classification status instead of the less precise `NOT_FETCHED`.
10. 2026-07-27: manually corrected two label-precedence conflicts without
    changing the automatic classifier: DOGE is routed as a native network with
    recent linked-repository delivery rather than community-only Meme, and CoW
    Protocol is routed as DeFi rather than hybrid Meme. Both retain review notes
    and sources in `manual_review.csv`.
11. 2026-07-27: froze age calculations to the latest recorded source acquisition
    time, ran analysis twice with the identical classifications SHA-256
    `95b67a01fdfa20a161d8ba35bc4d683d0da084d0df7213eb688371fbb45248dd`,
    and passed validation of the regenerated sample, 100 raw source identities,
    result hashes and 48 unique classification rows with zero errors.
