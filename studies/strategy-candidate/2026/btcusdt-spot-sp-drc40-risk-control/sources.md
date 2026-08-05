# Sources

External pages were accessed on 2026-07-23. URLs are recorded for provenance; mutable methodology PDFs should be re-hashed before any future independent replay.

## Fixed external rule

- S&P Dow Jones Indices, [Risk Control Indices Parameters, July 2026](https://www.spglobal.com/spdji/en/documents/additional-material/sp-risk-control-indices-parameters.pdf): identifies the S&P Bitcoin DRC40, 40% target, 100% cap, EWMA, one-day lag, 0.94/0.97 decays, 10% minimum allocation change, no month-end rebalance and 2022-02-04 launch date.
- S&P Dow Jones Indices, [Index Mathematics Methodology](https://www.spglobal.com/spdji/en/documents/methodologies/methodology-index-math.pdf): defines realized volatility as the maximum of short/long exponentially weighted estimates, leverage as target volatility divided by realized volatility subject to the cap, and dynamic rebalancing only when the absolute allocation difference strictly exceeds the minimum change.
- S&P Dow Jones Indices, [Cryptocurrency Index Series FAQ](https://www.spglobal.com/spdji/en/documents/education/faq-sp-cryptocurrency-index-series.pdf): explains that 40% reflects crypto's higher historical volatility and that the index adjusts between Bitcoin exposure and U.S. dollars; also cautions that stablecoin yields lack a single defined rate.

The documents support parameter provenance and mechanism, not a claim that the Binance transfer reproduces the S&P index. The Halpha rule uses Binance UTC data, seven calendar days, 365 annualization, zero cash yield, explicit costs and next-open execution.

## Supporting and contrary research

- Moreira and Muir, [Volatility Managed Portfolios](https://www.nber.org/papers/w22208): supports the conditional mechanism when expected returns do not rise proportionally with volatility; it does not establish Bitcoin alpha.
- Cederburg, O'Doherty, Wang and Yan, [On the Performance of Volatility-Managed Portfolios](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3357038): finds many reasonable real-time out-of-sample implementations do not consistently improve certainty-equivalent returns or Sharpe because relationships are structurally unstable. This motivates the equal-exposure gate.
- Yuyama et al., [Volatility targeting in crypto assets](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4548964): crypto-specific risk and tail effects are mixed, so risk reduction is not presumed to imply better risk-adjusted performance.
- Binance, [Public Data](https://github.com/binance/binance-public-data): official Spot monthly archives, schema, checksums and the 2025 timestamp-unit change.

## Repository evidence

- `research/studies/strategy-candidate/2026/btcusdt-daily-donchian-ensemble`: previously used a different 10%/90-day/0.5x continuous-long volatility target as a benchmark.
- Dirty-main read-only audit `btcusdt-spot-daily-donchian`: replayed that related Spot benchmark in 2021–2023; its base return was +21.31%, Sharpe 0.677 and maximum drawdown -17.85%. Those exposed results are background only and cannot select the present candidate.
