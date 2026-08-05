# Lightning Pool 2016-block LCL ask 来源、成本与协议风险预检

```yaml
opened_at: 2026-07-23
research_kind: STRATEGY_CANDIDATE
intended_claim_strength: PRODUCT_CONSIDERATION_ONLY_IF_ALL_GATES_PASS
project_baseline_commit: 60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92
current_product_strategy: ONE_SHOT_DONCHIAN_ATR_BREAKOUT_1.0.1
candidate_family_id: BTC_NATIVE_LIGHTNING_CHANNEL_LEASE_CARRY
proposed_candidate_id: BTC_LIGHTNING_POOL_LCL_2016_BLOCK_ASK_V1
pool_reference_version: v0.7.0-beta
pool_reference_commit: 2b7f263efc135fd2b7daa50370613ede1f8d1209
status: NO_GO_TO_CAPITAL_BEARING_VALIDATION
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
allowed_followup: OFFLINE_REGTEST_TESTNET_RECOVERY_QUALIFICATION_ONLY
candidate_increment: 0
checkpoint: checkpoint.json
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

最终结论见 [result.md](result.md)。本轮没有进入完整策略回测、Demo、节点、钱包、
账户、订单或资金操作。

## 决策用途

用户希望找到多个彼此独立、可能在下一轮 BTC 牛市中超过同初始 BTC 自托管
B&H、值得以后验证的策略。此前方向型、估值型和多种 carry 机制大多因预测、
完整数据、执行或尾部风险门失败。

Lightning Pool 的 Lightning Channel Lease（LCL）不预测 BTC 方向。maker
把 BTC 作为 Lightning 通道的 outbound liquidity 提供固定区块期限，taker
在成交时一次性支付 BTC 计价的 premium。若完整成本后净 sats 为正，它原则上
保留 BTC beta，同时增加 BTC 数量，机制上与方向型策略和托管 funding carry
不同。

本研究只决定该机制是否有足够来源、成熟度和经济边际，值得以后单独授权的
前瞻验证。它不授权运行节点、创建账户、支付 LSAT、连接钱包、提交订单、
进入 Demo 或使用真实资金。

## 冻结问题

> 在 Lightning Labs Pool `v0.7.0-beta` 的 2016-block 市场中，一个只使用
> script-enforced channel、无借款、无杠杆、无包装资产的固定 ask，是否同时
> 具备：可核验的 BTC 正向合约现金流、足以重演成交与完整成本的逐时点来源、
> 相对自托管 B&H 有意义的保守净 BTC 边际，以及适合个人维护项目的成熟实现？

只要以下任一项成立，结果即反对候选：

- 历史来源只有已匹配订单，没有未成交订单、优先级或当时费用，无法重演假想 ask；
- 必须先投入真实资金才能知道基础成交概率或成本后收益；
- 当前市场无足够可观察活动，或旧示例不能代表当前机会；
- 一次合理的节点、热钱包、force-close、恢复或实现损失可吞噬多年保守毛收入；
- 关键客户端仍被官方标为 early alpha，且没有足够公开安全证据；
- 运行复杂度相对可得收益不适合单人维护。

## 预先固定的候选骨架

本骨架只用于阻止结果后改写，不是资金或部署建议：

```yaml
instrument: native_BTC
venue: Lightning_Labs_Pool_mainnet
side: maker_ask
lease_duration_blocks: 2016
channel_type: script-enforced
reference_notional_sats: 10000000
reference_min_channel_sats: 10000000
reference_lease_premium_percent: 0.30
active_orders: at_most_one
borrow: false
leverage: false
wrapped_asset: false
routing_fee_credit: 0
node_eligibility: tier_1_and_all_official_health_checks_before_any_future_action
benchmark: same_initial_native_BTC_in_self_custody
```

`10,000,000 sats`、单通道和 `0.30%/2016 blocks` 直接采用已经看过的官方
教学示例作为来源探针，不从随后打开的清算结果选择。它们不构成最优参数，也
不会在本题中搜索邻近金额、期限或费率。若该骨架因匹配或成本门失败，不以
修改费率、拆分通道、加入 routing fees、延长期限或增大本金救援。

## 正确的 BTC 成本口径

对一笔实际成交，完整净增加至少为：

```text
net_sats_per_filled_lease =
    upfront_lease_premium_sats
    - auction_execution_fee_sats
    - maker_batch_chain_fee_share_sats
    - amortized_pool_account_open_modify_close_fees_sats
    - eventual_channel_close_or_force_close_fees_sats
    - node_internet_hardware_power_backup_cost_sats
    - recovery_downtime_and_failed_batch_cost_sats
    - realized_operational_security_and_peer_losses_sats
```

冻结口径不计 routing fees，避免用另一个不可重演收入流救援 LCL。年化或全期
结果还必须包括未成交等待：

```text
net_terminal_btc =
    initial_btc
    + sum(net_sats_per_filled_lease) / 100000000
    - remaining_realized_losses_btc

excess_vs_self_custody_bh =
    net_terminal_btc / initial_btc - 1
```

Pool 账户中等待的 BTC、通道中的 BTC 和退出等待期都属于本金分母。premium
固定以 sats 支付不代表成本后收益必然为正，也不代表成交会发生。

## 当前已知机制

- Pool 是非托管、sealed-bid、uniform clearing-price、批量执行的 LCL 拍卖；
- maker 的 ask 成交时获得不低于其 ask 的统一清算率；
- premium 在当前 alpha 中一次性支付；
- maker 必须在线完成批次签名和通道创建；
- maker 不得在期限前主动关闭；taker 可提前关闭且 maker 已收 premium；
- script-enforced channel 阻止期限前 cooperative close，但 force-close、CSV、
  热钱包、备份和对端行为仍有成本与可用性风险；
- Pool account 在到期前是用户与 auctioneer 的 2-of-2，正常修改依赖 auctioneer
  配合；到期后用户可按时间锁路径恢复；
- `BatchSnapshots` 可链式返回已清算批次和匹配订单，但是否包含重演假想 ask
  所需的未匹配订单、历史费用和优先级，是本题的首要来源门。

## 既有结果暴露登记

checkpoint 前已经因来源检索看过：

- 官方教学示例：`10,000,000 sats`、`0.30%`、2016 blocks；
- 官方批次文档示例：clearing rate `1636`；
- 搜索引擎对公开 Pool stats 页的动态摘要曾显示 clearing rate `152`；
- Lightning Terminal 静态抓取页曾显示 1 年 `0 sats / 0% / 0 open orders`，
  但页面同时提示无法获取批次指标，不能视为可靠当前结果。

这些值全部标记为 `PREVIOUSLY_EXPOSED_OR_UNRELIABLE`，不会被称为独立评价。
正式 checkpoint 后的首次公共 API 请求只用于核查当前端点、字段和市场是否
仍在工作；完整历史只有在来源门通过后才允许开启。

## 搜索范围

本题预计策略参数试验数为 `1`，不搜索费率、期限、金额或节点策略。调查对象
只有：

1. Pool 协议和 `v0.7.0-beta` 实现；
2. 官方公共 terms、market info 和最近一批 snapshot；
3. snapshot/协议字段能否支持逐时点成本与成交重演；
4. 固定骨架的单位经济性和尾部风险；
5. 是否存在足够成熟的前瞻无资金验证路径。

若来源门失败，不下载完整批次历史，不创建回测代码，也不启封任何本地 BTC
结果。
