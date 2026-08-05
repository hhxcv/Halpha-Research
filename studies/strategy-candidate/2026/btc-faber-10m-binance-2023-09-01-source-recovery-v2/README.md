# Faber 10M 官方失败对象恢复性预检 v2

```yaml
opened_at: 2026-07-24
research_kind: STRATEGY_CANDIDATE_SOURCE_RECOVERY
candidate_id: FABER_10M_BINANCE_2023_09_01_SOURCE_RECOVERY_V2
parent_candidate_id: FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1
status: PASS_TO_SEPARATELY_SEALED_FULL_SOURCE_V2_ONLY
market_price_outcomes: UNOPENED
strategy_outcomes: UNOPENED
candidate_increment: 0
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

## 为什么必须另立问题

父研究
[`btc-faber-10m-monthly-long-cash`](../btc-faber-10m-monthly-long-cash/README.md)
已经封闭为 `CANNOT_DETERMINE`：一次全量获取在官方
`BTCUSDT-1m-2023-09-01.zip` 的当前字节与同路径 `.CHECKSUM` 不一致时按合同停止，
没有计算信号或收益。父研究明确禁止反复重跑直到 CDN 恰好通过。

本题不重跑父研究，也不读取该 ZIP 内的价格。它只问：

> 当前官方 ZIP 与官方 CHECKSUM 是否已形成两次独立获取均完全一致的稳定字节对，
> 足以允许另立、重新封印的完整来源获取 v2？

探针最终通过，只授权创建一个新的来源版本；不表示 Faber 10M 有效，不形成可 Demo
候选，不授权产品、账户、资金或订单操作。结果见 [result.md](result.md)。

## 有界范围

- 唯一对象是 `spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2023-09-01.zip`
  及同路径 `.CHECKSUM`；
- 在一次冻结脚本中交替获取 checksum 与 ZIP 两轮；
- ZIP 仅流式计算 SHA-256、字节数、唯一 member 名和 CRC；不读取 CSV 行或任何 OHLCV；
- 两轮 ZIP SHA 必须相同，并同时等于两轮官方 checksum；
- 任一 HTTP、checksum 格式、member、CRC 或哈希失败即停止；
- 不查询其他月份，不下载 full source set，不计算月线、信号、切换、收益或门禁。

冻结范围见 [preregistration.md](preregistration.md)，机器检查点见
[checkpoint.json](checkpoint.json)，尝试记录见 [attempts.md](attempts.md)。
