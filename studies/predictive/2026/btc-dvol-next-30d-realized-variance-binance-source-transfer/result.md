bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 结果：Binance 来源迁移仍无法闭合小时网格

## 结论

`INSUFFICIENT_EVIDENCE_STOP`

本研究在锁前结构预检停止，没有计算小时收益、日实现方差、未来 30 日目标、模型预测、
QLIKE、log-MSE 或任何策略收益。

Deribit BTC DVOL 仍形成冻结区间内完整的 46,512 根小时网格；Binance 官方 Spot
BTCUSDT 85 个 ZIP 与 85 个 `.CHECKSUM` 也全部逐对象一致，ZIP、CRC、12 列字段和
OHLC 结构均通过。但固定价格区间应有 46,513 根小时线，实际只有 46,501 根，缺 12 根：

```text
2021-04-20T02:00:00Z
2021-04-20T03:00:00Z
2021-04-25T05:00:00Z
2021-04-25T06:00:00Z
2021-04-25T07:00:00Z
2021-08-13T02:00:00Z
2021-08-13T03:00:00Z
2021-08-13T04:00:00Z
2021-08-13T05:00:00Z
2021-09-29T07:00:00Z
2021-09-29T08:00:00Z
2023-03-24T13:00:00Z
```

## 解释

旧 Coinbase 版本缺 13 根小时线；本次只迁移价格源后，Binance 仍缺 12 根，而且缺口日期
不同。这是有价值的来源结论：要求五年多交易所现货逐小时绝对无缺口，会把真实市场停机、
归档缺失或无桶时段全部当作致命失败。它不能据此证明 DVOL 有效或无效。

冻结合同明确规定 `STOP_NO_FILL_NO_SOURCE_SUBSTITUTION`。因此：

- 不把缺口小时设为零收益；
- 不以前一 close、后一 close 或相邻小时插值；
- 不改为日线、Deribit perpetual、Kraken、Coin Metrics 或第三个来源；
- 不缩短样本、移动起点或只删除受影响的 origin；
- 不建立 `pre_result_lock.json`，也不运行 `analyze`、`replay` 或 `qualify`。

若未来研究相同经济问题，只有一种正当方式：另立一个事前更符合交易所现实的“完整日”
合同，例如要求每天首尾端点存在并明确处理日内停机；它必须被视为新的目标/数据定义，不能
继承本研究的未打开结果，也不能继续在来源间试到通过为止。

## 身份

- seal canonical：
  `7ed0cb05850ccf529a3e2beaf7e55176e0be47b194592d6ce1b1bc9639fc8e4a`
- source manifest canonical：
  `504f2c0898231d6822624f346245a6cf9aa62544ec5c8e79514df98662859ad2`
- preflight canonical：
  `820281ea545e5d8a345b376b107a352bcc9fcea428e67248cff93ecae73fe9a5`
- preflight quality：
  `INSUFFICIENT_EVIDENCE_STOP`
- product effects：`NONE`
- Demo / 真实账户 / 资金 / 订单授权：`NONE`

