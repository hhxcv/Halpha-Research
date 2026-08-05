bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 最终结果：当前交易对存在，但历史转入路径不可重演

```yaml
candidate_id: BTC_CORE_CLTV_BASE_30D_OKX_REWARD_TO_BTC_V1
last_completed_gate: G2_OFFICIAL_SCHEMA_AND_COST_SOURCE_REVIEW
decision: NO_GO_HISTORICAL_TRANSFER_PATH_NOT_REPLAYABLE
research_conclusion: INSUFFICIENT_EVIDENCE_STOP_BEFORE_OUTCOMES
candidate_increment: 0
historical_reward_outcomes: UNOPENED
historical_price_outcomes: UNOPENED
demo_action: NONE
real_account_action: NONE
```

## 直接结果

2026-07-24T03:29:40Z 的一次有界探针确认：

| instrument | 类型/状态 | 上市字段（UTC） | tick | lot | minimum |
|---|---|---:|---:|---:|---:|
| `CORE-USDT` | SPOT / live | 2023-02-08T06:11:23Z | 0.00001 USDT | 0.01 CORE | 10 CORE |
| `BTC-USDT` | SPOT / live | 2021-01-29T08:08:06Z | 0.1 USDT | 0.00000001 BTC | 0.00001 BTC |

两个响应均为 HTTP 200、OKX API `code=0`、恰好一条匹配记录。原始响应、manifest、
字节数、请求 UTC 与 SHA-256 均已保存。分析脚本的所有范围保护检查通过。

## 这一步没有证明什么

G1 只证明当前 metadata 中存在所需两腿，不能推出：

- 2024 年 Core BTC staking 上线后的每个历史时点都有这两个交易对；
- 历史小时 K 线无缺口且 timestamp/volume 足以支持冻结执行语义；
- CORE 的 Core 主网充币、BTC 的 Bitcoin 主网提币在每个时点可用；
- taker fee、slippage、提现费、Core gas 或 Bitcoin fee 可以逐时点重建；
- Core reward、validator 选择、合约版本或完整 redeem script 可以重建；
- terminal BTC 为正，更不能推出未来有稳定盈利能力。

G1 因此只允许进入 G2 官方 schema 与成本来源审查。

## G2 决定性停止原因

OKX 的 history-candles 是匿名公共接口，提供 1H、时间戳分页、九字段 OHLCV 和
`confirm` 完成标记。这个价格源本身值得做后续有界 schema probe，但不能解决本
候选的链路问题：

1. Core staking reward 在 Core 链上以 CORE 结算，必须先转入 OKX 才能执行冻结
   的两腿转换；
2. 官方 `Get currencies` 返回 `chain`、`canDep`、`canWd`、确认数和当前固定
   withdrawal fee，但整个 Funding Account API 必须认证，结果还依赖账户 KYC
   entity；
3. 官方没有公开、可分页的历史充值网络状态、到账延迟或提现费接口；
4. 当前全球普通账户 10 bp taker fee 与当前 instrument metadata 都不能回填
   2024 年以来的历史场所状态；
5. 预注册的 50,000 sats 提现费下限只能给“费用金额”设压力，不能证明某笔 CORE
   reward 当时可充值、可在 168 小时内到账并成交。

因此历史 K 线即使完整，也会把“CORE 已经在 OKX 且可交易”作为无法验证的关键
反事实。按 G2 停止条件，本候选必须在 G3 Core 版本审查和任何收益回放前终止，
不能用当前接口、固定等待或零故障假设救援。

## 最终边界

- 结论是数据与执行路径 `NO_GO`，不是 Core staking 经济收益已被否定；
- 未读取任何历史 CORE reward、CORE/BTC/USDT price、candles 或本地策略结果；
- 候选增量为 0，不列为值得 Demo/资金型验证的策略；
- 若未来出现官方、点时、可分页的充提网络/费用历史，必须另立候选并重新预注册；
- 没有进入 Demo，也没有钱包、账户、资金或订单操作。
