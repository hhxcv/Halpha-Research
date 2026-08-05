# 来源与筛选依据

访问日期：2026-07-23。

1. Arain, S. and Snudden, S. (2026), *When Are Statistical Forecast Gains Economically Relevant? Evidence From Bitcoin Returns*：
   - [Wiley 期刊正文](https://onlinelibrary.wiley.com/doi/full/10.1002/for.70077)
   - [SSRN 作者稿](https://papers.ssrn.com/sol3/Delivery.cfm/5868483.pdf?abstractid=5868483&mirid=1)
   - 论文使用日频扩展窗口二元 VAR，发现期/评价期为 2021-10-01 至 2024-02-22；美元指数是 12 个候选 predictors 之一。
2. [ICE FX Indexes Methodology](https://www.ice.com/publicdocs/data/ICE_FX_Indexes_Methodology.pdf)：
   - DXY 周一至周四计算到 19:15 ET，周五到 17:00 ET。论文把 predictor close 描述为 14:00–19:00 EST、BTC close 为 19:00 EST；周一至周四按 official DXY close 会晚于论文 BTC 决策点 15 分钟。
3. [ICE Currency Indices 数据目录](https://developer.ice.com/fixed-income-data-services/catalog/ice-data-indices-currency-indices)：
   - 精确 DXY 历史/实时 index data 是许可数据产品；未找到免费、稳定、带逐点 availability timestamp 的一手重演接口。
4. [Federal Reserve H.10](https://www.federalreserve.gov/releases/h10/) 与 [FRED DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS)：
   - Fed broad-dollar index 不是 DXY，并且上一 business week 的 daily observations 在随后周一发布；不能替代论文的同日 DXY predictor。
5. [Binance 官方公共数据说明](https://github.com/binance/binance-public-data) 与 [Spot Kline API](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md)：
   - 可支持新的 UTC 可成交 BTC 回报问题，但不能重建论文未说明的“individual exchanges”聚合与 19:00 EST close。

## 方法与算术复核

- 样本起止间共有 1,827 个周一至周五日期，一阶差分后恰为论文的 1,826 条 transformed observations；这说明 BTC 周末被折入周一回报，但节假日与其他市场缺口的处理未披露。
- 论文没有给出 VAR 的 AIC 最大 lag、是否每个 origin 重选、DXY growth 的精确变换、exact instrument/bar cutoff 或 BTC venue aggregation。
- 论文称每个 active trade 成本为 0.2%。表中 DXY 标准 long-short 有 305 个 trade days，gross 146% 到 net 140% 只减少约 6%，对应 `305 × 0.02%`，而不是 `305 × 0.2%`；below-threshold 行也对应 0.02% 扣费。正文另称 325 trades，与表格不一致。
- long-short 翻向没有按两单位 turnover 计费，也未建模 funding、borrow、margin 或实际成交。
- DXY 是在 12 predictors、16 forecasts、多个执行规则及 1/2/3 sigma 阈值中选择的赢家；未见 Reality Check、SPA 或整体 Holm/Bonferroni 校正。

