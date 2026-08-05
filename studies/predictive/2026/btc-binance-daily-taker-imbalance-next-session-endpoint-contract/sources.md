# 来源与边界

访问日期：2026-07-23。

## 研究先验

1. Makarov & Schoar, *Trading and Arbitrage in Cryptocurrency Markets*,
   [DOI](https://doi.org/10.1016/j.jfineco.2019.07.001),
   [MIT Open Access](https://hdl.handle.net/1721.1/130495)。
   其不含 Binance 的多交易所 BTC 公共 signed-volume 因子在日频首滞后为负，支持
   短期价格压力/反转，但不能指定本题单场所字段的方向。
2. Anastasopoulos et al., *Order flow and cryptocurrency returns*,
   [DOI](https://doi.org/10.1016/j.finmar.2026.101047),
   [公开会议稿](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2025-Greece/papers/OrderFlowpaper.pdf)。
   跨币种、跨法币 world order flow 在控制 lagged return 后可为正，但线性 OOS
   经常失败。它支持增量预测门和混合方向先验，不等同于 Binance 聚合 taker 字段。
3. Albers et al., *Fragmentation, Price Formation and Cross-Impact in Bitcoin
   Markets*, [DOI](https://doi.org/10.1080/1350486X.2022.2080083)。
   多场所高频价格形成受场所和 fee regime 影响，要求本题把结论限制在单一场所。

## 官方数据

4. Binance [public-data repository](https://github.com/binance/binance-public-data)：
   月度 kline、12 列 schema、相邻 `.CHECKSUM`、归档修订和 2025 年起 Spot 时间戳
   微秒切换的官方说明。
5. Binance [Spot Kline/Candlestick documentation](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data)：
   open-time 唯一身份、UTC 默认边界和 interval/字段语义。

本题不使用 REST 补档。父题已经 checksum 核验的 phase-1 ZIP 可被本题重验后复用，
但 manifest 仍逐文件保存官方 hash、实际 hash、URL、字节数和缓存身份。后续阶段按
gate 顺序取得。

## 来源合同差异

父题要求 `1h` 全局连续并逐日聚合对账，因 28 个时间间隔异常而在任何结果前停止。
本题的消费者只需要官方 `1d` 特征和两个明确 `1h` 价格端点；因此不再用无关小时的
存在性否定目标身份。目标端点缺失仍不补数，并受全期/逐年 99% 覆盖门约束。

官方 kline 是聚合成交数据，不是订单簿或可成交承诺。档案可能日后修订；阶段 manifest
只绑定本次 current archive vintage。研究没有交易者分类、跨场所流、spread、impact、
手续费、容量或真实发布延迟，故通过也只能形成后续策略研究的预测输入。

