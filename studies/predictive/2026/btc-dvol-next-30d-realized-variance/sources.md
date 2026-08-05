# 来源与采用决定

访问日期：2026-07-23。只列实际影响冻结设计的官方或原始研究来源。

1. [Deribit：Get volatility index data](https://docs.deribit.com/api-reference/market-data/public-get_volatility_index_data)
   - 确认生产公共端点、BTC 参数、毫秒 start/end、`3600` 小时分辨率、`[timestamp, open, high, low, close]` 返回结构和 continuation。
   - 文档未承诺 timestamp 是开桶、收桶或发布时间，也未提供 revision/vintage；因此使用“桶结束后 5 分钟”的保守可得性，只称 current-vintage replay。
2. [Deribit：DVOL 方法](https://insights.deribit.com/exchange-updates/dvol-deribit-implied-volatility-index/)
   - DVOL 表示 30 日年化隐含波动，围绕 30 日的两个期限做方差插值，并对秒级指数做 240 点 EMA。
   - 方法参数可能经公告后变化；本题不声称整个历史期方法恒定。
3. [Deribit：DVOL 上线公告](https://insights.deribit.com/exchange-updates/deribit-launches-volatility-index/)
   - BTC DVOL 于 2021-03-31 上线；固定研究从下一完整 UTC 日 `2021-04-01` 开始，排除接口可能返回的更早回填值。
4. [Coinbase Exchange：Get product candles](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles)
   - 确认 1 小时 granularity、最多 300 根、响应字段与“无成交时可能无桶；返回也可能早于 start”的限制。
   - 因此固定每次不超过 250 个预期桶，合并去重后要求整个研究区间逐小时完整，不填补。
5. [Hoang 与 Baur（2020），Forecasting bitcoin volatility: Evidence from the options market](https://doi.org/10.1002/fut.22144)
   - 研究 Deribit 期权；报告隐含波动在 1 日预测上弱于 ARMA/HAR，但在 7/10/15 日更好，IV 与历史模型组合在各期限最好，构成本题“只增加一个 IV 变量”的正向先验。
   - 它没有使用后来发布的官方 DVOL，也没有覆盖本题的 30 日期限；本题是独立检验，不声称复现。
6. [Bergsli 等（2022），Forecasting volatility of Bitcoin](https://www.sciencedirect.com/science/article/pii/S0275531921001616)
   - 支持以高频收益构造实现波动，并把 HAR 作为 BTC 波动预测的成熟强基线，而不是从头自研复杂框架。
7. [Corsi（2009），A Simple Approximate Long-Memory Model of Realized Volatility](https://doi.org/10.1093/jjfinec/nbp001)
   - 提供 HAR-RV 的长记忆近似基础；本题固定使用日/周/月三个历史实现方差尺度。
8. [Patton（2011），Volatility Forecast Comparison Using Imperfect Volatility Proxies](https://doi.org/10.1016/j.jeconom.2010.03.034)
   - 支持使用对实现方差代理噪声较稳健的 QLIKE 排序；本题固定 QLIKE 为主、log-MSE 为辅。
9. [Chen、Härdle、Hou 与 Wang（2022），Volatility models for cryptocurrencies and applications in the options market](https://doi.org/10.1016/j.intfin.2021.101421)
   - 反方证据：其 2017–2020 样本中单变量 GARCH 的未来实现波动预测优于期权隐含波动。
   - 因此本题不把 DVOL 单独表现当通过，必须相对固定 HAR 取得至少 5% 的增量 QLIKE，并击败 `DVOL_ONLY`。

## 未采用

- 不加入 GARCH、GAS、跳跃、期限结构或偏斜：会把一个单变量增量问题扩成模型搜索，且反方证据已经通过强通过门体现。
- 不使用 Binance、聚合器或自制期权 IV：官方 Coinbase 小时现货与 Deribit 官方 DVOL 已能回答当前唯一问题。
- 不把期权交易盈利论文当作策略先验：预测未来方差不等于可赚取方差风险溢价，当前没有价格、执行与对冲成本研究授权。

