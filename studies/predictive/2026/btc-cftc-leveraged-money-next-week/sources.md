# Sources and prior evidence

来源访问日期：2026-07-23。

## Primary data and semantics

- CFTC COT overview and publication timing: <https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm>
- CFTC historical compressed reports: <https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm>
- CFTC TFF field definitions: <https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalViewable/cotvariablestfm.html>
- CFTC TFF explanatory notes: <https://www.cftc.gov/sites/default/files/idc/groups/public/%40commitmentsoftraders/documents/file/tfmexplanatorynotes.pdf>
- CFTC release schedule: <https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm>
- CFTC historical special announcements: <https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm>
- CFTC Socrata dataset `gpe5-46if`: <https://dev.socrata.com/foundry/publicreporting.cftc.gov/gpe5-46if>
- Binance public market-data archive: <https://github.com/binance/binance-public-data>
- Binance USD-M Futures REST klines: <https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Kline-Candlestick-Data>

CFTC states that positions are normally as of Tuesday and released Friday 15:30 ET. Trader
classification describes the reporting entity's predominant business and does not reveal the
purpose of every position. Consequently `leveraged money` is not treated as a pure directional
“smart money” label.

The exact contract filter is `CFTC_Contract_Market_Code == 133741`, market name
`BITCOIN - CHICAGO MERCANTILE EXCHANGE`, contract unit `(5 Bitcoins)`. Micro Bitcoin
`133742` is excluded.

## Candidate source

- Baur & Smales, *The stability of Bitcoin futures*: <https://onlinelibrary.wiley.com/doi/full/10.1002/fut.22332>

The paper defines net position as `(Long - Short) / Open Interest`; its first leveraged-money
rule takes the sign of the weekly change. It reports 55.6% directional accuracy and a 2.13%
average weekly return for the historical rule. The reported 397.9% “total” is approximately the
sum of weekly returns, not a fully specified compound account result. The paper pairs Tuesday
positions with Tuesday-to-Tuesday returns and does not provide an implementation that clearly
waits for the normal Friday publication. It also does not model fees, spread, roll, funding,
margin, collateral yield or liquidation.

## Supporting and contrary evidence

- Dunbar & Owusu-Amoako (2023): <https://www.sciencedirect.com/science/article/pii/S2214635023000266>
- BIS, *Crypto carry*: <https://www.bis.org/publ/work1087.htm>
- CFTC, *Who Trades Bitcoin?*: <https://www.cftc.gov/sites/default/files/2021-11/WhoTradesBTC_V2_ada.pdf>
- Chen & Yang (2024): <https://www.sciencedirect.com/science/article/pii/S154461232401211X>

Later work offers partial evidence that trader-position changes may predict returns, but does not
independently reproduce this exact release-aligned, cost-aware rule. BIS evidence supplies a
contrary mechanism: leveraged-fund shorts can hedge cash-and-carry holdings or supply liquidity,
especially after spot ETFs changed CME basis activity. This study therefore treats post-ETF
confirmation as mandatory and keeps basis/carry as an alternative explanation, not an extra
feature that can be added after seeing results.

## Data limitations fixed before results

1. Socrata/annual history is a current-vintage series and has no complete vintage field.
2. Each official archived HTML is cached and hashed; OI、leveraged long/short 与 `Updated`
   均直接从该页解析，并与 API 逐项核对。The later of the current and prior pages
   determines availability of the difference represented by those page values.
3. A missing page or unparseable date is a data failure; scheduled Friday is never substituted.
   Known backlog, a non-Friday update, or an update more than four days after report date is not
   assumed to have a 15:30 release time; action waits until the full Eastern date has ended.
4. Binance archives and their official SHA-256 checksums are pinned in the phase manifest.
   The pre-archive 2019 development boundary uses one exact, bounded official USD-M REST query;
   its URL, fetch metadata and raw response SHA-256 are pinned separately.
5. Only phase-bounded sources are requested. Partial boundary months use daily archives so a
   full future month is not silently exposed.
