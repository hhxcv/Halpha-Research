bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 来源、成本与尾险预检结果

```yaml
status: NO_GO_OBJECTIVE_COST_TAIL_AND_FULL_PATH_SOURCE_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
aave_internal_wbtc_leg: CONDITIONAL_GO_TO_EXACT_BLOCK_REPLAY
native_btc_round_trip: NO_GO
checkpoint_created: false
strategy_code_created: false
btc_market_result_opened: false
candidate_increment: 0
```

## 结论

原生 BTC 经 WBTC 进入 Aave V3 Ethereum 被动供给，再退出为原生 BTC 的方案不进入历史回测、
Demo 或产品候选。

停止发生在任何 BTC outcome 前，且有三个独立理由：

1. **收益—成本不成立**：官方材料中的 WBTC 供给收益约年化 `0.03%–0.04%`。即使忽略固定
   gas，10 bp 完整往返成本也需约 2.5–3.3 年毛收益回本；
2. **收益—尾险不成立**：忽略全部成本时，`1%` 本金损失仍需约 25–33 年毛收益弥补；
   wrapper、协议、链、治理、暂停和提现风险不能由约三年历史证明已低到这一量级；
3. **完整路径不可唯一重演**：Aave 内部 liquidity-index 腿可按区块核对，但原生
   BTC↔WBTC 依赖 merchant/CEX、账户资格、费率、价差、提现、KYC 与结算流程，公开资料没有
   历史逐用户 PIT 合同，不能无歧义计算 terminal native BTC。

## 可保留的技术结论

Aave 内部腿具有良好可审计性：

- WBTC reserve activation、Pool、WBTC 和 aWBTC 地址均可绑定；
- `scaledBalance × normalizedIncome` 与 ray 舍入语义可由固定源码复算；
- supply、withdraw、cap、flags 和 available liquidity 可从链上状态核查。

但 Pool/aToken 是可升级代理，正式历史重演必须逐区块绑定 implementation/codehash、交易内顺序、
gas receipt 与实际版本。Subgraph 只能交叉核验，不能代替精确链上账本。

这项可重演性不改变本题的经济失败。为一个约 `3–4 bp/年` 的毛收益构建完整跨 BTC、Ethereum、
WBTC、Aave、merchant/CEX 的版本化执行账本，不符合个人维护项目的收益/复杂度比例。

## 边界

本结论不表示 Aave 的所有供给市场都无价值，也不评价“本来已经持有 WBTC、对比闲置 WBTC”的
不同问题。它只否决以原生 BTC 自托管 B&H 为基准的完整往返策略。

不允许通过改基准、忽略 gas/转换成本、选择最高 APY、加入激励代币、延长到事后最佳期限或借款
循环来救援。候选增量为 `0`，产品影响为 `NONE`。
