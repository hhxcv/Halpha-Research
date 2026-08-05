# Core 原生 BTC CLTV 基础层 30 日滚动收益来源预检

```yaml
opened_at: 2026-07-24
research_kind: STRATEGY_CANDIDATE
intended_claim_strength: PRODUCT_CONSIDERATION_ONLY_IF_ALL_GATES_PASS
project_baseline_commit: 60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92
current_product_strategy: ONE_SHOT_DONCHIAN_ATR_BREAKOUT_1.0.1
candidate_family_id: BTC_NATIVE_CLTV_REWARD_CARRY
proposed_candidate_id: BTC_CORE_CLTV_BASE_30D_REWARD_TO_BTC_V1
status: NO_GO_FIXED_CONVERSION_PATH_DOES_NOT_EXIST
research_conclusion: DOES_NOT_SUPPORT_STOP_BEFORE_OUTCOMES
candidate_increment: 0
checkpoint: checkpoint.json
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

最终结论见 [result.md](result.md)。该候选在读取历史 reward 或 price outcome 前，
因冻结兑换路径不存在而停止。

## 决策用途

用户希望形成多个彼此独立、在下一轮 BTC 牛市中保留约 1x BTC beta、同时有机会
增加 terminal BTC 的候选。Core 的 self-custodial BTC staking 不包装或转移 BTC：
本金锁在 Bitcoin CLTV output，奖励在 Core 链以 CORE token 计价。若奖励可按逐时点
规则重演、保守转换为 BTC 后足以覆盖全部费用和机会成本，它在机制上与方向择时、
交易所 funding、Lightning LCL 和 CoinJoin maker 均不同。

本研究只决定是否存在足够完整、可审计的数据和实现边界，值得后续离线回测及
testnet 资格验证。它不授权创建 Bitcoin timelock、连接钱包、领取奖励、兑换 CORE、
进入 Demo 或使用真实资金。

## 冻结问题

> 一个只使用原生 Bitcoin P2WSH CLTV、无 dual staking、无包装、无借贷、无杠杆，
> 每次锁定 0.1 BTC 30 日并按上一个已完成 Core round 的公开信息选择 active
> validator 的规则，能否用完整逐时点链上数据重演净 CORE 奖励、BTC/Core 费用和
> 可执行 CORE→BTC 转换，并形成相对同初始自托管 BTC B&H 的保守正 terminal BTC？

来源、版本、反事实选择或兑换路径任一不能无歧义重演，即停止，不用当前 APY、
dual-staking boost、改期限、增本金或更换事后最佳 validator 救援。

## 预先固定的规则骨架

```yaml
bitcoin_principal_sats: 10000000
stake_output: P2WSH_CLTV_to_same_owner_key
op_return_version: 1
core_chain_id: 1116
lock_duration_days: 30
renewal: only_after_previous_output_is_redeemable_and_redeemed
confirmation_requirement: actual_protocol_accepted_confirmation_count
validator_rule: max_previous_completed_round_estimatedBTCRewardRate_among_active
validator_tie_break: lowercase_operator_address_ascending
dual_staking: false
core_principal_staked: 0
borrow: false
leverage: false
wrapped_btc: false
reward_asset: CORE
reward_claim: once_per_completed_lock_after_last_eligible_round
reward_conversion: Binance_COREUSDT_then_BTCUSDT_next_complete_1h_conservative_side
benchmark: same_initial_native_BTC_continuously_self_custodied
```

`30 days` 来自官方 UI 的一个月默认值；`0.1 BTC` 是预先固定的单位经济学参考，
不是读取 APY 后选择。`0.01` 和 `1 BTC` 只允许作为固定成本的比例敏感性，不改变
信号、期限或 validator 规则。

## 正确的 terminal BTC 口径

```text
terminal_btc =
    redeemed_native_btc
    - bitcoin_stake_and_redeem_fees_btc
    + converted_core_rewards_btc
    - core_claim_and_transfer_gas_in_btc
    - exchange_trading_slippage_and_fees_btc
    - final_btc_withdrawal_fee_btc
    - realized_operational_losses_btc
```

锁定期间未产生奖励的天数、确认/relayer 延迟、validator 未入选或被 jail 的轮次、
到期后等待赎回和下一次锁定的空窗均计入分母。不能把 quoted APY 直接乘本金。

## 当前已知边界

- BTC principal 由用户自己的 CLTV redeem script 控制，validator slashing 只应
  影响奖励而非 BTC principal；这仍需从 script 和实际工具复核；
- 奖励来自 Core 链，在 CORE token 中结算，价格、流动性、claim gas、链可用性和
  validator commission 是独立风险；
- 官方 `btc-staking-tool` README 明确说只用于教育/测试并强烈不建议生产使用；
- 官方文档描述 protocol `1.1.12`，公开仓库 master 最新 tag 为 `1.1.11`，虽有
  `branch_v1.1.12`，仍必须把历史链上 code 与源码逐版本绑定；
- 官方 current API 是 UX 数据源，不等于历史 PIT 账本；若链上不能恢复历史选择
  集与 reward，当前 API 不能回填历史；
- 本策略不采用 dual staking，避免为了更高 APY 增加 CORE principal 和事后调参。
