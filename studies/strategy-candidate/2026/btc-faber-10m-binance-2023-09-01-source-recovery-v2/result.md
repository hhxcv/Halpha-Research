bounded_research_conclusion: SUPPORTS_WITHIN_SCOPE

# 结果：官方失败对象当前恢复一致

```yaml
candidate_id: FABER_10M_BINANCE_2023_09_01_SOURCE_RECOVERY_V2
decision: PASS_TO_SEPARATELY_SEALED_FULL_SOURCE_V2_ONLY
csv_rows_parsed: 0
market_price_outcomes: UNOPENED
strategy_outcomes: UNOPENED
candidate_increment: 0
```

## 直接证据

2026-07-24T03:42:56Z 起的一次冻结脚本完成两轮交替获取：

| 检查 | round 1 | round 2 |
|---|---|---|
| ZIP bytes | 68,022 | 68,022 |
| ZIP SHA-256 | `e388f76…b99371` | `e388f76…b99371` |
| 官方 SHA-256 | `e388f76…b99371` | `e388f76…b99371` |
| 唯一 member | PASS | PASS |
| ZIP CRC | PASS | PASS |
| ETag | `f8809d18…` | `f8809d18…` |

两轮 ZIP 哈希相同，并各自等于同轮官方 CHECKSUM。脚本没有读取 CSV 行，只验证了
ZIP metadata 和完整 CRC；临时 ZIP 在每轮后删除。

## 严格解释

父研究的 `CANNOT_DETERMINE` 保持不变，不能被本结果改写。本结果只说明 2026-07-24
当前官方对象已形成自洽字节对，因而允许另立一个重新封印、重新审查、从头全量获取
的 v2 来源尝试。

它不支持以下结论：

- 其余 202 个 ZIP/CHECKSUM 对完整；
- Binance 全历史网格、时间戳或执行分钟满足合同；
- Faber 10M 的行动样本充足；
- 策略超过同成本 B&H、改善回撤或跨 context 稳定；
- 值得进入 Demo、产品或资金型验证。

只有新 v2 按既定 `fetch → preflight → lock → analyze → replay → qualify` 全部门通过，
才可形成有界策略结论。
