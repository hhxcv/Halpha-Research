bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# BTC DVOL 增量预测研究结果

**结论：`INSUFFICIENT_EVIDENCE_STOP`。**

该结论发生在锁前数据结构预检，不是模型表现结论。研究没有计算小时收益、实现方差、未来 30 日目标、HAR/DVOL 预测、QLIKE 或 log-MSE，因此不能说 DVOL 有效或无效。

## 结构证据

- checkpoint canonical digest：`1650d19a5bdd723ae27757b0d52e1839bedde753373c9203c40b2d1fa65724e6`。
- source manifest canonical digest：`46e9de2dc16d9434bf9d8729b59060ef4ad7274df15903fbf5e4c5196aff35db`。
- preflight canonical digest：`219381bfbee7a42a1fec81c673f37ff3966ff5cc7803c9f8e684a2521763ca5e`。
- Deribit DVOL：期望并取得 46,512 个连续小时标签，`2021-04-01T00:00Z` 至 `2026-07-21T23:00Z`，缺口 0。
- Coinbase BTC-USD：期望 46,513 个小时标签，实际 46,500 个，缺口 13；首末标签仍覆盖冻结边界。
- 日期结构若完整，本可形成 159 个周度 origin，三个时间等分各 53 个，并具有 2024、2025 两个完整删年样本。

缺失小时为：

```text
2023-03-04 18:00, 19:00, 20:00 UTC
2025-10-25 16:00, 17:00, 18:00, 19:00, 20:00 UTC
2026-05-08 02:00, 03:00, 04:00, 05:00, 06:00 UTC
```

三组缺口分别处在单个 250-label 接受块内部；相应响应返回 248、246、246 行，而正常包络应最多返回 251 行。这排除了“恰好落在本研究分块拼接边界”的解释，但不能仅凭历史 candle 响应确定当时是无成交、交易所中断还是历史服务缺档。

## 停止理由与边界

Coinbase 官方说明无 tick 的区间可能不发布 candle。冻结规则要求逐小时完整、禁止插值、前填、后填、换交易所或改粒度；因此不能在看见缺口后用 0 收益、相邻 close、聚合商或另一个交易所补齐。本规则到此永久停止，不进入数值预测门，也不产生策略、Demo 或实盘授权。

产品影响：`NONE`。

