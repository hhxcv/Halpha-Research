# 来源与采用边界

访问日期为 2026-07-24；外部材料只约束问题与反证，不直接移植收益结论。

## 外部规则锚

1. Glassnode / Checkmate，[Mastering the MVRV Ratio](https://research.glassnode.com/mastering-the-mvrv-ratio/)，
   2023-02-22。
   - 明确把 MVRV 与其 `1yr simple moving average` 比较；
   - 明确称 MVRV 在一年均线上方通常描述牛市、下方通常描述熊市；
   - 明确用 `MVRV / 1yr SMA` 转为 oscillator，并把正负值解释为周期转折状态；
   - 没有给出可执行仓位、费用、成交、基准或策略收益。因此本题的 1x long/cash 是
     结果前固定的新翻译，不是作者策略复现。
   - 文章图表使用 Glassnode 数据；本题没有取得其历史 point-in-time 序列，改用
     Coin Metrics 同名概念字段。因此还存在跨供应商 source-transfer 风险，不能把
     两套 MVRV 的数值或穿越日期当作完全相同。

2. Mahmudov 与 Puell，[Bitcoin Market-Value-to-Realized-Value (MVRV) Ratio](https://medium.com/@kenoshaking/bitcoin-market-value-to-realized-value-mvrv-ratio-3ebc914dbaee)，
   2018-10-01。
   - 提供 MVRV 的早期来源和 realized value 经济解释；
   - 原文的 `<1`、`>3.7` 是历史极端观察，且作者警告上界会随波动结构变化；
   - 本题不使用这些绝对阈值。

## 数据与时间语义

3. Coin Metrics，[Market Capitalization、Realized Cap 与 MVRV](https://docs.coinmetrics.io/network-data/network-data-overview/market/market-capitalization)。
   - `CapMVRVCur = CapMrktCurUSD / CapRealUSD`；
   - realized cap 按 UTXO 最后移动时的参考价格计值；
   - 它是链上成本基准代理，不是内在价值，也看不到托管平台内部换手。

4. Coin Metrics Community API `CapMVRVCur` metadata：
   <https://community-api.coinmetrics.io/v4/reference-data/asset-metrics?metrics=CapMVRVCur>。

5. Coin Metrics Community API `PriceUSD` metadata：
   <https://community-api.coinmetrics.io/v4/reference-data/asset-metrics?metrics=PriceUSD>。
   `PriceUSD` 日行使用 start-of-interval 标签，而 fixing 对应下一日 `00:00 UTC`。

6. Coin Metrics，[时间戳与修订 FAQ](https://docs.coinmetrics.io/resources/faqs)、
   [API v4](https://docs.coinmetrics.io/api/v4/) 与
   [Status Page](https://docs.coinmetrics.io/status-page)。
   当前历史可能重算；固定响应字节只能重演这次 current-vintage。

7. Glassnode，[Introducing Point-in-Time Data](https://research.glassnode.com/introducing-point-in-time-data/)，
   2023-03-15。
   - 历史指标可能因区块确认、外部价格、地址聚类和标签改进被重算；
   - 对量化和交易回测应使用 append-only PIT 序列；
   - 当前免费 Coin Metrics 快照没有本题所需的逐日发布 vintage，故历史结果必须降级解释。

## 来源复用身份

相邻问题已保存同一 Coin Metrics 请求的原始响应和 manifest：

- 原始响应路径：
  `../btc-coinmetrics-nupl-zero-070-cycle-allocation/evidence/raw/page-0000.json`
- 原始响应 SHA-256：
  `2c7d329b78e7f5b61567b52c58aa657112fc35f46cd81f56ab6a067d2a0ed052`
- 字节数：`661188`
- 行数：`5827`
- 取得时间：`2026-07-23T13:54:28Z`
- 原 manifest canonical digest：
  `77a39f7a44bb1e7a0e79ecfa28c63581f4aca83a155ead49792c33a36a59e246`

本题绑定原始响应而不是前一问题的派生 `result.json`、`replay.json`、交易或结论。绑定前只
核对字节 hash；checkpoint 与 pre-result review 完成后才允许解析行值。

## 反证与采用取舍

- Halpha 已有 NUPL 0/0.70 复现和多因素估值区间研究没有支持固定阈值或复杂估值模型。
  本题只保留一个不同问题：相对自身一年均线的适应性状态是否比绝对阈值更可迁移。
- 价格趋势 long/cash 也曾显著降回撤但落后 B&H。MVRV Momentum 同时包含当前价格和
  realized price，必须以同成本 B&H 绝对终值门证明它不是另一条低 beta 防守曲线。
- 不采用 Glassnode 图中 0.8/1.0/2.4/3.2、标准差带、Adjusted-MVRV、divergence、
  Short-Term Holder cost basis 或作者后续市场评论。
- 不把文章当前推荐内容、主观“熊末”“牛初”或本会话现价判断编码进规则。
