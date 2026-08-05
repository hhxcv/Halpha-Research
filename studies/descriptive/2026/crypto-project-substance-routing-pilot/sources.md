# Sources and applicability

Accessed or selected for access on 2026-07-27.

## Existing Halpha evidence

- `research/market-universe/universe.csv`, `summary.json`,
  `source_manifest.json`, `methodology-review.md` and
  `methodology_audit.json`: own the current Binance instrument snapshot, economic
  exposure, official/inherited subtypes, provisional activity groups and current
  market-integrity review requirements. They do not own project substance, token
  value linkage or fraud findings.
- `research/studies/comparative-or-mechanism/2026/btc-market-relationship-monitor/`:
  documents the already viewed current-snapshot bStock taxonomy correction used as
  an exclusion in this pilot. The rule is not generalized to future snapshots.

## Public data actually queried by the study

- CoinGecko API, [coin list](https://docs.coingecko.com/reference/coins-list) and
  [coin data by ID](https://docs.coingecko.com/reference/coins-id): candidate ID,
  platform/contract mappings, categories, official links, repository links,
  genesis date, market metadata and CoinGecko's developer-data snapshot. Exact
  symbol mapping is only tentative; collisions stay unresolved unless a recorded
  manual review fixes them. CoinGecko categories and descriptions are secondary
  metadata, not official project claims or proof of activity.
- DefiLlama public [API](https://defillama.com/docs/api), protocol list endpoint:
  protocol name, symbol, category, chains and current TVL snapshot. A positive,
  matched TVL is bounded onchain operating evidence for the listed protocol; zero,
  absence or an unresolved symbol does not prove that a project is inactive.
- GitHub REST API, [repositories](https://docs.github.com/en/rest/repos/repos) and
  public repository metadata: canonical repository identity exposed by CoinGecko,
  `pushed_at`, archive status and repository metadata. Recent pushes are delivery
  evidence only; commit volume, stars and repository activity do not prove product
  quality, adoption or token value.
- GoPlus [Token Security API](https://docs.gopluslabs.io/reference/token-security-api)
  and [response definitions](https://docs.gopluslabs.io/reference/response-details):
  bounded EVM contract signals such as open-source visibility, proxy, mint,
  honeypot, tax, pause/blacklist controls and holder concentration. The provider
  documents nulls for closed-source/proxy cases and possible anti-bot simulation
  effects. Halpha therefore uses results only to route standard, enhanced or
  material-flag review; it never imports the provider's marketing-level safety or
  fraud conclusions.

## Method and risk references

- Token Terminal, [data approach](https://tokenterminal.com/docs/data-approach) and
  [entity taxonomy](https://tokenterminal.com/resources/engineering/2026-05-18-why-onchain-data-needs-an-entity-taxonomy-for-proper-metric-standardization):
  motivates separating project, product, asset, chain/contract and instrument.
  This pilot reuses that mature modeling idea but does not query paid Token
  Terminal data or recreate its data platform.
- Messari, [Diligence Reports](https://docs.messari.io/user-guides/messari-features/diligence-reports):
  mature standardized coverage of background, token economics, technology and
  legal/regulatory questions. The pilot records it as a manual-review alternative;
  it does not scrape or reproduce paid reports.
- Etherscan, [verified contract source endpoint](https://docs.etherscan.io/api-reference/endpoint/getsourcecode):
  establishes that deployed-contract source visibility can be queried on supported
  EVM chains. Source verification is not a security audit and is not treated as
  one.
- CFTC, [pump-and-dump advisory](https://www.cftc.gov/LearnAndProtect/AdvisoriesAndArticles/beware_virtual_currency_pump_dump.html),
  and SEC Investor.gov, [crypto scam alert](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-alerts/crypto-scams):
  guaranteed returns, social-media urgency, impersonation and coordinated hype are
  investigation triggers. They do not authorize classifying every new, thin,
  anonymous or Meme asset as fraudulent.

## Known source gaps

- No product credentials, private APIs, paid research data or product business data
  are used.
- No full contract audit, source-code review, transaction simulation, address-flow
  forensics, sanctions screening, court-record search or regulator-by-asset search
  is performed automatically.
- Non-EVM and native-chain security routing can remain not applicable or unsupported;
  this is not converted into a clean result.
- Current snapshots cannot establish historical project state or point-in-time
  classification for a backtest.
