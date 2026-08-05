# Sources

External sources were accessed on 2026-07-23. Mutable papers and API responses are bound by
hashes in the checkpoint and source manifest.

## Fixed external rule

- Daniel Batista and Marcelo Fernandes, [Upside risk and return timing in Bitcoin](https://grcmlesydpcd.objectstorage.sa-saopaulo-1.oci.customer-oci.com/p/OQwcvnO-c63O08Gc2Kv4OTbJttj5ik60dguiDIyyQ0wuo5SWn-jHOLW9wNbylNqI/n/grcmlesydpcd/b/dtysppobjmntbkp01/o/media/doity/submissoes/artigo-69c6a8a2e03cfa891be9f07f0da946085f90d8290fc3ef5464e20af3-arquivo.pdf), March 2026, local SHA-256 `0205bb1b2436e22287cb4e14ff7c169fe1ca6958d4ec8e5dbf50e6d8e6539155`. The note applies the upside-volatility/downside-variance rule to monthly Bitcoin returns, reports a 100% main leverage cap, cross-checks Yahoo/CoinMarketCap against CoinCodex, and explicitly shows cap sensitivity. It does not publish code, exact transaction costs or an exact sample table.
- Daniel Batista da Silva and Marcelo Fernandes, [Semivolatility-managed portfolios](https://sbe.org.br/anais/45EBE/financas/45_EBE_paper_1.pdf), March 2023 conference version, local SHA-256 `51bdc52de08eef310cd8a7216f47ef13748e1e0ac35799583390dbafb9f36f52`. Equations (3)–(4) define the upside/downside partial-moment rules; the paper says the real-time scaling constant uses a 24-month burn-in followed by an expanding window and preserves the unmanaged portfolio's unconditional negative semivariance.
- [Current SSRN record 4891824](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4891824), last revised 2026-02-07 when accessed. The mutable record supports authorship and the current claim but is not used as an un-hashed executable specification.

The real-time scalar in this study is the positive closed-form solution to the stated equal-downside-semivariance condition. It is computed only from completed historical unmanaged and untruncated managed monthly returns. This is an explicit implementation of the papers' condition, not a quoted code implementation.

## Data and execution

- Coinbase Exchange, [Get product candles](https://docs.cdp.coinbase.com/exchange/reference/exchangerestapi_getproductcandles): official public candle endpoint, fields and granularity. The documentation warns that historical rates may be incomplete where there are no ticks and limits a request to 300 candles; this study queries at most 250 days, caches every raw response and requires an exact daily grid.
- Coinbase Exchange, [BTC-USD product candles endpoint](https://api.exchange.coinbase.com/products/BTC-USD/candles): exact raw responses and normalized rows are content-addressed in the study source manifest.

## Supporting and contrary evidence

- Moreira and Muir, [Volatility-Managed Portfolios](https://doi.org/10.1111/jofi.12513), *Journal of Finance* 72 (2017): establishes the volatility-management family; it does not establish BTC timing value.
- Cederburg, O'Doherty, Wang and Yan, [On the Performance of Volatility-Managed Portfolios](https://doi.org/10.1016/j.jfineco.2019.12.005), *Journal of Financial Economics* 138 (2020): shows leverage constraints, real-time implementation and unstable out-of-sample performance can erase apparent benefits.
- Moskowitz, Ooi and Pedersen, [Time Series Momentum](https://doi.org/10.1016/j.jfineco.2011.11.003), *Journal of Financial Economics* 104 (2012): supports using a fixed price-trend rule as a simpler competing explanation, not as evidence that BTC momentum must work.

## Repository counterevidence

- `research/studies/strategy-candidate/2026/btcusdt-spot-sp-drc40-risk-control`: an externally fixed total-volatility risk-control transfer failed its development superiority and robustness gates.
- `research/studies/legacy/2026/btcusdt-spot-multihorizon-long-cash`: the 60/90/180-day ensemble lost in its later confirmation interval and all three windows were negative.
- `research/studies/legacy/2026/btcusdt-spot-90d-long-cash`: a profitable 90-day rule failed against continuous 0.5x BTC, showing why absolute profit is not enough.
- `research/studies/strategy-candidate/2026/btcusdt-daily-donchian-ensemble`: a trend ensemble did not establish a material advantage over a volatility-matched continuous-long benchmark.

