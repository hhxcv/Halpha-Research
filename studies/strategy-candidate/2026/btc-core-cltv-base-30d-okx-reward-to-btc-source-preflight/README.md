# Core 原生 BTC CLTV 基础层 30 日滚动（OKX 转换）来源预检

```yaml
opened_at: 2026-07-24
research_kind: STRATEGY_CANDIDATE
intended_claim_strength: PRODUCT_CONSIDERATION_ONLY_IF_ALL_GATES_PASS
project_baseline_commit: 60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92
candidate_family_id: BTC_NATIVE_CLTV_REWARD_CARRY
proposed_candidate_id: BTC_CORE_CLTV_BASE_30D_OKX_REWARD_TO_BTC_V1
status: NO_GO_HISTORICAL_TRANSFER_PATH_NOT_REPLAYABLE
research_conclusion: INSUFFICIENT_EVIDENCE_STOP_BEFORE_OUTCOMES
historical_reward_outcomes: UNOPENED
historical_price_outcomes: UNOPENED
candidate_increment: 0
checkpoint: checkpoint.json
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

## 为什么另立候选

前一候选
[`BTC_CORE_CLTV_BASE_30D_REWARD_TO_BTC_V1`](../btc-core-cltv-base-30d-reward-to-btc-source-preflight/README.md)
已按预注册规则停止：冻结的 Binance `COREUSDT` 路径不存在。该结论不修改、不救援。

独立的事前来源审查发现 OKX 可能提供 `CORE-USDT` 与 `BTC-USDT` 现货路径。因此本研究
把“兑换场所与成本规则”视为新的策略定义，重新预注册；它不是把失败候选在看到结果
后换场所。G1 已检查 OKX 的 current instrument metadata 并通过。G2 官方接口语义
审查发现 CORE 链充值可用性、到账状态、适用 KYC 实体和 BTC 提现费都依赖账户接口，
且无公开历史可重演来源。按预注册顺序，本候选在打开历史奖励、历史价格或本地策略
结果前停止。

## 冻结问题

> 一个只使用原生 Bitcoin P2WSH CLTV、无 dual staking、无包装、无借贷、无杠杆，
> 每次锁定 0.1 BTC 30 日，并按上一完整 Core round 的公开信息选择 active
> validator 的规则，能否通过逐时点 Core 链数据重演实际 CORE 奖励，再以预先固定的
> OKX `CORE-USDT → BTC-USDT` 路径和保守成本转换为 BTC，形成相对同初始自托管
> BTC B&H 的稳健正 terminal BTC 增量？

来源、版本、反事实选择、资金恢复或兑换路径任一不能无歧义重演即停止。营销 APY、
当前 projected rate、事后最优 validator、dual staking 或更换交易场所均不得救援。

## 正确的研究边界

- 本研究首先判断来源是否可重演，不预设收益成立；
- Bitcoin principal 始终按原生 BTC 自托管口径比较；
- CORE 奖励在真正转换并扣除全部成本前不计为 BTC 收益；
- 任何支持结论至多允许进入离线回测与 testnet 恢复资格验证；
- 不创建 timelock，不连接钱包或交易所账户，不 claim、transfer、deposit、
  withdrawal、order，不进入 Demo 或真实资金验证。

最终结论见 [result.md](result.md)，G2 证据审查见
[g2-schema-cost-review.md](g2-schema-cost-review.md)。详细冻结规则见
[preregistration.md](preregistration.md)，来源见 [sources.md](sources.md)，每次
探针记录见 [attempts.md](attempts.md)。
