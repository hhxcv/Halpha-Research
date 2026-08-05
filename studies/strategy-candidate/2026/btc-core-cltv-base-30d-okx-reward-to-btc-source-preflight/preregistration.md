# 预注册与分阶段启封规则

```yaml
fixed_at: 2026-07-24
primary_kind: STRATEGY_CANDIDATE
question_status: FROZEN_BEFORE_CURRENT_OKX_INSTRUMENT_PROBE
strategy_parameter_trials: 1
historical_reward_outcomes: UNOPENED
historical_core_price_outcomes: UNOPENED
local_strategy_outcomes: UNOPENED
```

## 冻结执行规则

```yaml
bitcoin_principal_sats: 10000000
stake_output: P2WSH_CLTV_TO_SAME_OWNER_KEY
op_return_version: 1
core_chain_id: 1116
lock_duration_days: 30
renewal: ONLY_AFTER_PREVIOUS_OUTPUT_REDEEMABLE_AND_REDEEMED
validator_rule: MAX_PREVIOUS_COMPLETED_ROUND_ESTIMATED_BTC_REWARD_RATE_AMONG_ACTIVE
validator_tie_break: LOWERCASE_OPERATOR_ADDRESS_ASC
dual_staking: false
core_principal_staked: 0
borrow: false
leverage: false
wrapped_btc: false
reward_asset: CORE
reward_claim: ONCE_PER_COMPLETED_LOCK_AFTER_LAST_ELIGIBLE_ROUND
conversion_venue: OKX
conversion_path: CORE-USDT_THEN_BTC-USDT
conversion_time: FIRST_COMPLETE_1H_BAR_STARTING_AT_LEAST_24H_AFTER_CLAIM_ELIGIBILITY
conversion_price: CORE-USDT_LOW_THEN_BTC-USDT_HIGH
taker_fee_bps_per_leg: 10
slippage_bps_per_leg: 10
missing_bar_wait_limit_hours: 168
terminal_btc_withdrawal_count: 1
benchmark: SAME_INITIAL_NATIVE_BTC_CONTINUOUSLY_SELF_CUSTODIED
```

若固定转换小时没有两腿完整 K 线，则逐小时向后等待，最长 168 小时。超过后该笔
CORE reward 的 terminal-BTC 贡献按零计，同时将场所可用性记为失败；不得换场所或
用日终收盘价补值。每腿在保守价基础上再扣 10 bp taker fee 与 10 bp slippage。
若官方逐时点费率高于 10 bp，则使用实际较高值；不得根据收益结果降低费用。

每笔转换的 CORE 名义价值必须不高于相应完整小时可验证 quote volume 的 0.1%。
超过时该小时不可执行并按同一 168 小时规则等待。这里只是容量上界，不代表真实
盘口冲击已被证明。

BTC 提现只在研究期末发生一次。若历史提现费没有公开可重演来源，则主结果使用
`max(研究启封前固定的当前公开 BTC 链提现费, 50000 sats)`，并报告两倍该值的压力
结果；如果连当前公开费用和 Bitcoin 网络路径都无法在不认证的来源中验证，则
资本型候选门禁失败，不能用零费用替代。

## terminal BTC 口径

```text
terminal_btc =
    redeemed_native_btc
    - counterfactual_bitcoin_stake_and_redeem_fees_btc
    + converted_core_rewards_btc
    - realized_core_claim_and_transfer_gas_in_btc
    - okx_two_leg_fees_and_slippage_btc
    - one_terminal_btc_withdrawal_fee_btc
    - realized_operational_losses_btc
```

确认、relay、validator 未入选或 jail、首尾不完整 round、到期等待、赎回和再次
锁定的空窗均计入。不能把 quoted APY 乘本金当作 realized terminal BTC。

## 严格顺序来源门

只有上一门通过才允许打开下一门：

1. **G1 当前 instrument 门**：仅请求 OKX 官方 public instruments 的
   `CORE-USDT` 与 `BTC-USDT`，保存原始响应、UTC、HTTP 状态、字节数和 SHA-256；
   两者必须为现货、状态可交易，且字段能确定 tick/lot/minimum；
2. **G2 官方接口语义门**：只读官方文档，不请求 candles，冻结 history-candles
   的字段、时间戳定义、分页方向、单次上限、频率和可达历史范围；确认费用、
   充提网络状态与提现费哪些公开、哪些需认证；
3. **G3 Core 版本门**：把相关 system contract 在每个协议升级边界的部署 bytecode
   绑定到官方 tag/commit；仅有当前 ABI、当前 master 或发布日期不足；
4. **G4 Core 状态门**：用有限已知块窗口验证 archive `eth_getCode` 与
   `eth_getLogs`，证明 stake/relay/redeem、validator active/jail/commission、
   round reward、claim 和版本化整数舍入可逐时点恢复；
5. **G5 反事实选择门**：证明冻结 validator 规则只用每个 cycle 决策前已经存在的
   上一完整 round 数据重演；当前 API 不得回填历史；
6. **G6 边界样本门**：只请求最早/升级边界/最新的极小奖励与 K 线样本，验证
   timestamp、listing、缺口、成交量和跨源对账；本门仍不计算策略收益；
7. **G7 全量来源门**：预先固定分页、重试、去重、覆盖率、哈希与缓存后，才允许
   获取完整合规历史；
8. **G8 结果门**：只运行一次冻结主规则，随后仅运行已预注册的固定成本、期限切片
   和时间切片稳健性检查；
9. **G9 恢复门**：任何“值得资金型验证”的判断前，必须离线逐字节验证完整 redeem
   script，并在 Bitcoin Testnet4 证明 portal/Core 不可用时仍能仅凭备份恢复。

G1 失败立即停止。G2–G5 任一失败，禁止历史策略回测。G6–G9 任一失败，禁止列为
值得 Demo 或资金型验证的候选。

## 预注册稳健性门槛

即使主结果 terminal BTC 为正，也必须同时满足：

- 收益不是由单一协议版本、单一季度或少数异常 CORE 价格小时贡献；
- 至少覆盖两个独立市场状态；若协议合规历史不足以覆盖，只能
  `INSUFFICIENT_EVIDENCE`；
- 费用、滑点、空窗和一次提现费全部计入后仍为正；
- 费用与滑点各翻倍后不改变 terminal-BTC 正号；
- 0.01、0.1、1 BTC 三个事前 notional 只用于固定成本/容量敏感性，不改变信号；
- validator 选择相对“固定可用 validator”基准的增益不得依赖单一轮次；
- 所有周期都按当时可得数据决定，任何缺失不得用未来值回填。

这些门槛不保证未来盈利，只用于淘汰脆弱或不可复核的历史结果。

## 既有结果暴露

本候选冻结前已经看到：

- 先前 Binance 路径候选因 `COREUSDT` 无效而停止；
- Core 当前 API 的 schema、当前 validator/aggregate 数量和一个当前 projected
  rate 示例；
- 官方营销曾展示 5.65%、15%+ 或 25–50× base 等不同口径；
- 独立协议审查认为原生 CLTV principal 不受 validator slash，但完整 redeem
  script、主网 bytecode 映射、Ledger/portal 外恢复和历史 reward 重建仍未证明；
- 只读事前检索提示 OKX 可能存在所需两个现货交易对，但尚未请求 instrument
  响应，也未读取任何价格。

全部标记为 `PREVIOUSLY_EXPOSED_SOURCE_OR_MARKETING_INFORMATION`，不得作为收益证据。

## 禁止救援

- 不加 CORE principal、dual staking、LST、restaking、借贷、杠杆或 wrapped BTC；
- 不改 notional、30 日期限、validator 规则、claim 时点、等待上限或交易场所；
- 不把未兑换 CORE 期末估值成 BTC 收益；
- 不用当前 API、ABI、commission、fee 或 instrument 状态回填历史；
- 不忽略 Bitcoin/Core gas、确认、idle、提现、交易、流动性或场所风险；
- 不因结果较弱而读取额外信号、挑选 validator、改 bar 或改成本；
- 不创建钱包、真实 timelock、claim、transfer、deposit、withdrawal、order 或 Demo。

## 允许结论

- `SUPPORTS_WITHIN_SCOPE`
- `DOES_NOT_SUPPORT`
- `INSUFFICIENT_EVIDENCE`
- `CANNOT_DETERMINE`

即使全部支持，也只表示形成一个值得后续独立复核和 Demo 前资格验证的候选，不授权
Demo、真实账户、资金或订单操作。
