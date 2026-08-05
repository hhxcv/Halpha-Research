# 来源与迁移审计

访问日期：`2026-07-24`。

## 预测先验与固定方法

本研究沿用旧研究已冻结的一手来源，不重新选择模型：

1. [Deribit volatility-index API](https://docs.deribit.com/api-reference/market-data/public-get_volatility_index_data)
   定义 BTC、小时分辨率、OHLC 与 continuation。
2. [Deribit DVOL 方法](https://insights.deribit.com/exchange-updates/dvol-deribit-implied-volatility-index/)
   说明 DVOL 是约 30 日期权隐含波动率指数。
3. Hoang 与 Baur，
   [Forecasting bitcoin volatility: Evidence from the options market](https://doi.org/10.1002/fut.22144)，
   支持期权隐含波动可能为中期实现波动提供增量信息。
4. Corsi，
   [A Simple Approximate Long-Memory Model of Realized Volatility](https://doi.org/10.1093/jjfinec/nbp001)，
   提供 HAR-RV 基线。
5. Patton，
   [Volatility Forecast Comparison Using Imperfect Volatility Proxies](https://doi.org/10.1016/j.jeconom.2010.03.034)，
   支持把 QLIKE 固定为主损失。

旧研究完整记录位于
`research/studies/predictive/2026/btc-dvol-next-30d-realized-variance`。其预检确认：

- DVOL `2021-04-01T00:00Z..2026-07-21T23:00Z` 共 46,512 根，缺口为 0；
- Coinbase 所需 46,513 根中缺 13 根；
- 在缺口发现前后都没有计算小时收益、实现方差、未来目标、预测或损失。

## 新价格来源

唯一新来源是 Binance 官方
[`binance-public-data`](https://github.com/binance/binance-public-data)：

- Spot `BTCUSDT`；
- `1h` kline；
- 月档 `2021-03..2026-06`；
- 日档 `2026-07-01..2026-07-21`；
- 每个 ZIP 必须与同路径官方 `.CHECKSUM` 的 SHA-256 一致。

Binance Spot kline 字段语义由官方
[`GET /api/v3/klines`](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data)
文档核对。只消费 open time 和 close，但仍验证 12 列、完整 ZIP、CRC、OHLC 顺序、
成交量非负、时间戳单位和逐小时网格。

2025-01-01 后官方归档可能使用微秒时间戳；解析器只接受可由数值范围唯一识别的毫秒或微秒，
将微秒整除 1000 后仍必须精确落在 UTC 小时。任何其他单位、余数、重复冲突或缺口均停止。

## 为什么来源迁移不改变问题

目标是 BTC 小时收盘收益构造的未来实现方差，不是 Coinbase 特有的可交易收益。Binance
Spot BTCUSDT 是成熟、第一方、checksum 可固定的价格来源，且 85 个冻结 checksum 对象在
价格读取前已全部可达。迁移仍可能产生 venue-specific 微观差异，因此结论必须标记为
`Binance source transfer`，不能称为旧 Coinbase 问题的同一数据复现。

迁移后不得：

- 因结果不利再换 Kraken、Coin Metrics、聚合指数或另一 Binance 市场；
- 用相邻小时、零收益、前填或后填补洞；
- 修改 DVOL、目标期、训练窗、模型、损失或门槛；
- 把方差预测技能直接解释成期权交易利润。

## 旧 DVOL 工件绑定

冻结依赖身份：

| 文件 | SHA-256 / canonical digest |
|---|---|
| 旧 `study.py` SHA-256 | `4269fc7cb26341ca43bef65946585c782550eb9208da50a153b3e4965e1f6ac1` |
| 旧 `checkpoint.json` SHA-256 | `8b2d07be64b544c0c8aaded8440f1fbbe304fddc11dfd59bd523f7d571028c9b` |
| 旧 checkpoint canonical | `1650d19a5bdd723ae27757b0d52e1839bedde753373c9203c40b2d1fa65724e6` |
| 旧 `source_manifest.json` SHA-256 | `6e06c07b04150db5ad1583e07400071d115ab9b286335d3ac3d09a4ffbb602ab` |
| 旧 manifest canonical | `46e9de2dc16d9434bf9d8729b59060ef4ad7274df15903fbf5e4c5196aff35db` |
| 旧 `preflight.json` SHA-256 | `65281dba1f4d908405afebfb62dfaabf72c6adaa46c89d7282c5d83ca40c01bb` |
| 旧 preflight canonical | `219381bfbee7a42a1fec81c673f37ff3966ff5cc7803c9f8e684a2521763ca5e` |

新流程逐页核验旧 manifest 声明的 DVOL raw SHA 和 acquisition sidecar；不会使用旧 Coinbase
页，也不会使用旧 preflight 的价格结构作为新数据证据。

