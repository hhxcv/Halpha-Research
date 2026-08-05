# Sources

## Primary market and mechanism sources

- Binance, [Public Data repository](https://github.com/binance/binance-public-data): official daily/monthly Spot and USD-M archive layout, checksums and kline schema.
- Binance, [USD-M common definitions](https://developers.binance.com/zh-CN/docs/products/derivatives-trading-usds-futures/common-definition): current API enums explicitly include `CURRENT_QUARTER`, `NEXT_QUARTER`, delivery and settlement statuses.
- Binance, [Developer catalog](https://developers.binance.com/en/docs/catalog): current official API surface. The catalog summary describes USD-M mainly as perpetuals, so the study does not infer delivery behavior from the catalog; current `exchangeInfo` and official archive identities are the executable facts used here.
- Binance, [quarterly-futures guide](https://academy.binance.com/de/articles/a-guide-to-trading-binance-quarterly-futures-contract.amp): background on expiry convergence and settlement risk. The article describes older COIN-M quarterly contracts, so it is not used to assume USD-M settlement fees or prices.
- Binance Academy, [Forward and futures contracts](https://academy.binance.com/ka-GE/articles/what-are-forward-and-futures-contracts): current general explanation that futures can be closed by an offsetting trade before expiry. The fixed rule therefore exits 24 hours before delivery.

## Independent research

- Bank for International Settlements, [Crypto carry](https://www.bis.org/publ/work1087.htm): documents crypto futures carry and relates persistent basis to leveraged demand and limited arbitrage capital. This supports the mechanism, not a guaranteed return.
- Gornall, Rinaldi and Xiao, [Perpetual Futures and Basis Risk](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5036933): motivates explicit basis and constrained-arbitrage risk rather than calling a hedge risk-free.
- Alexander et al., [Bitcoin spot and futures market pricing](https://www.sciencedirect.com/science/article/pii/S0275531919309808): provides prior evidence on spot/futures price discovery and arbitrage relationships; venue, contract and sample differences require a new executable test.
- He, Manela, Ross and von Wachter, [Fundamentals of Perpetual Futures](https://www.nber.org/papers/w32936.pdf): establishes that transaction costs and arbitrage bounds are central for crypto derivative pricing. This dated-future study uses it only as a cost/basis-risk anchor.

## Repository evidence used for de-duplication

- `research/studies/legacy/2026/btcusdt-continuous-cash-carry`: same-venue spot/perpetual hedge remained positive in a later interval but failed the 4% capital hurdle.
- `research/studies/legacy/2026/binance-positive-funding-cash-carry`: thresholded perpetual carry was unstable across years and later produced no BTC entry.
- `research/studies/legacy/2026/btcusdt-next-funding-carry`: naked next-funding direction failed after price risk and cost.

No source above is treated as proof that the Binance USD-M quarterly implementation is profitable. The official archive, fixed rule and sequential gates supply the decision evidence.
