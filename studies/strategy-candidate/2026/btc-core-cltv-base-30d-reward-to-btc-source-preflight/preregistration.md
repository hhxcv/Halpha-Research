# 预注册与启封规则

```yaml
fixed_at: 2026-07-24
primary_kind: STRATEGY_CANDIDATE
question_status: FROZEN_BEFORE_CURRENT_API_AND_CHAIN_PROBE
strategy_parameter_trials: 1
historical_reward_outcomes: UNOPENED
historical_core_price_outcomes: UNOPENED_EXCEPT_PRIOR_EXPOSURES
local_strategy_outcomes: UNOPENED
```

## 来源门

按顺序检查：

1. 当前官方 staking API、Core RPC 和 Binance symbol metadata 必须返回可解析响应，
   保存 URL/请求体、UTC 时间、字节数与 SHA-256；
2. Core 主网 system contract 的当前 bytecode、历史升级边界和官方源码 commit 必须
   能逐版本绑定；仅有当前 ABI 或未标 tag 的 branch 不足；
3. Bitcoin stake transaction、确认、redeem、Core relay/delegate/transfer/
   undelegate、validator active/jail/commission 和每轮 reward 必须能由链上事件或
   可验证归档源完整恢复；
4. 冻结 validator 规则必须只用每次决策前已存在的数据重演。当前
   `estimatedBTCRewardRate` 不能回填历史，缺失历史候选集合即停止；
5. 单个 stake 的实际 CORE reward 必须能按固定版本整数和舍入规则复算，并与已
   结算链上结果交叉核对；
6. CORE→USDT→BTC 的指定路径必须在相应历史时点可交易，并能纳入 listing/
   suspension、成交量、两腿费用、滑点、CORE 转账与一次 terminal BTC 提现；
7. Bitcoin stake/redeem fee、Core claim/transfer gas、确认和空窗必须逐时点计入；
8. 官方交易构造、地址验证、redeem-script 备份和恢复路径必须先在离线/
   regtest/testnet 得到独立证据，不能把教育用 CLI 当生产组件；
9. 合规历史长度、validator 数和独立 market regimes 必须足以做稳健性判断；营销
   APY、ETP yield 或当前 projected rate 不能替代 realized terminal BTC。

门 2–5 任一失败即禁止历史策略回测。门 6–8 任一失败即禁止列为值得资金型验证的
候选。

## 冻结执行规则

- 每个 cycle 只锁定 `10,000,000 sats`，期限为 30×24 小时；
- 只使用 base BTC staking，不持有或 stake CORE principal；
- validator 在 cycle 决策时从上一完整 round 的 active 集合选择公开
  `estimatedBTCRewardRate` 最大者，平局按 operator address 升序；
- 若该数据当时不可得、validator 不 active 或资格不确定，该 cycle 保持自托管，
  不改用次优但事后可见的 validator；
- stake 确认和奖励激活用实际协议事件，不回填缺失天数；
- 到期前不转 validator，不提前移动本金；
- 到期后在实际可花费时赎回；不假设自动续期；
- 每个 cycle 结束后一次 claim；指定兑换路径为 Binance `COREUSDT` 后
  `BTCUSDT`；
- 用 claim 后第一根完整 1h K 线的 `COREUSDT low` 模拟卖出、`BTCUSDT high`
  模拟买入，再分别扣预注册费用和滑点；若该小时无交易或资产充提状态不可验证，
  该 reward 不得按理想价格计入；
- 研究期末只允许一次 BTC withdrawal fee；在此前交易所得 BTC 仍计入场所风险。

具体费用常数只有在官方历史费率可获得时使用实际值；若不可得，必须在读取策略
收益前另存一个不低于公开标准费率的保守 checkpoint，不能根据结果调低。

## 既有结果暴露

checkpoint 前已从官方营销或说明材料看到：

- 2024 年官方材料提到 Valour BTC ETP 的 `5.65%` annualized yield；
- 后续官方材料出现过“15% 或更高”及 “25–50× base” 的 dual-staking 宣传；
- 2024 年资料提到约 5,200 BTC、年内峰值约 8,200 BTC staked；
- 当前 API/documentation 说明 reward rate 每日变化，但尚未读取当前 validator
  列表或当前 projected rate。

这些全部标记为 `PREVIOUSLY_EXPOSED_MARKETING_OR_AGGREGATE`，不作为独立收益证据，
也不允许据此加入 dual staking 或选择期限。

## 禁止救援

- 不加 CORE principal、dual staking、LST、restaking、借贷或杠杆；
- 不改为事后最优 validator、期限、notional、claim 时点或兑换场所；
- 不把 CORE 期末估值当成无需执行的 BTC 收益；
- 不忽略 Bitcoin/Core gas、确认、idle、withdrawal、交易和场所成本；
- 不用当前 API、当前 ABI 或当前 commission 回填历史；
- 不因 base yield 较低而选择营销中最高 tier；
- 不创建真实 timelock、钱包连接、claim、transfer、exchange deposit 或 order。

## 允许结论

- `SUPPORTS_WITHIN_SCOPE`
- `DOES_NOT_SUPPORT`
- `INSUFFICIENT_EVIDENCE`
- `CANNOT_DETERMINE`

即使支持，也只表示值得后续离线回测和 testnet 资格验证，不授权 Demo 或资金操作。
