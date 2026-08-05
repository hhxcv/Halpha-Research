# Aave V3 Ethereum WBTC 被动供给来源、成本与尾险预检

```yaml
opened_at: 2026-07-23
reviewed_at: 2026-07-23
research_kind: STRATEGY_CANDIDATE_SOURCE_PREFLIGHT
evidence_stage: PRIOR_ART_SOURCE_COST_AND_TAIL_RISK_PREFLIGHT_ONLY
candidate_family_id: BTC_WRAPPED_LENDING_CARRY
proposed_candidate_id: BTC_AAVE_V3_ETH_WBTC_SUPPLY_HOLD_V1
status: NO_GO_OBJECTIVE_COST_TAIL_AND_FULL_PATH_SOURCE_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint: NOT_CREATED
btc_market_outcome_access: NONE
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

## 冻结问题

本预检只回答：

> 将原生 BTC 包装为 Ethereum WBTC，不借款、不循环地供应给 Aave V3，退出后再换回原生 BTC，
> 是否具有完整可重演的端到端来源、足够覆盖往返成本的 BTC 单位收益，以及与新增托管、合约和
> 提现尾部风险相称的收益，从而值得建立 checkpoint 并进入历史结果审查？

答案为否。Aave 内部供给腿原则上可以按区块重演，但完整的
`BTC → WBTC → aWBTC → WBTC → BTC` 路径不能仅用公开来源无歧义计算 terminal BTC。
更先发生的经济停止门是：官方材料中的 WBTC 供给收益量级只有约年化
`0.03%–0.04%`，不足以覆盖普通往返摩擦，更不足以补偿 WBTC、Aave 和 Ethereum 的尾部风险。

本题因此停止在 checkpoint、行情、回测和任何 Demo 前；不以更长持有期、更大本金、忽略 gas、
假设零费率兑换、额外激励、借款或循环杠杆救援。

## 机制与正确基准

纯供给账户把 WBTC 存入 Aave 后取得 aWBTC。aToken 的 scaled balance 乘以 WBTC reserve 的
normalized income 得到当前余额，利息通过 liquidity index 累积。账户不借款时没有由自身债务
触发的清算，但仍承受：

- WBTC 不能按预期换回原生 BTC；
- Aave reserve 出现坏账、流动性不足、暂停或升级异常；
- Ethereum 拥堵、gas、链或合约故障；
- 转换商户、交易所、托管人和司法辖区限制。

这不是 BTC 方向预测。无事故时它保留约 `1x` WBTC 价格暴露，并增加很少的 WBTC 单位。
正确基准不是“闲置 WBTC”，而是同一初始原生 BTC 在自托管钱包中持续持有。主指标必须是完整
退出后的原生 BTC 数量，不能用界面 APY、美元收益或尚未兑换的 aWBTC 余额替代。

## BTC 单位 break-even

冻结：

- `Q0`：期初原生 BTC；
- `c_in`、`c_out`：进入和退出的比例费用、价差与滑点；
- `F_in`、`F_out`：折算为 BTC 的固定成本，包括网络费、Ethereum gas、提现费及取得 ETH 的成本；
- `I0`、`IT`：实际供应和退出时的 Aave WBTC normalized income；
- `Y = IT / I0 - 1`：Aave 内部毛收益。

则：

```text
Q_WBTC_entry = Q0 × (1 - c_in) - F_in
Q_BTC_terminal = Q_WBTC_entry × (1 + Y) × (1 - c_out) - F_out
Excess_vs_self_custody_BH = Q_BTC_terminal / Q0 - 1
```

所需毛收益为：

```text
Y_BE =
    (Q0 + F_out)
    / ((Q0 × (1 - c_in) - F_in) × (1 - c_out))
    - 1
```

如果只为量级说明而假设固定年化 `r`，回本期限为：

```text
H_BE = ln(1 + Y_BE) / ln(1 + r)
```

真实研究只能使用 liquidity-index 路径，不得把当前或历史某个界面 APY 恒定外推。即使暂时忽略
所有固定 gas，`0.03%–0.04%` 毛年化对应的比例成本回本时间已经是：

| 完整往返比例成本 | 毛收益回本时间 |
|---|---:|
| 10 bp | 约 2.5–3.3 年 |
| 25 bp | 约 6.25–8.3 年 |
| 50 bp | 约 12.5–16.7 年 |
| 100 bp | 约 25–33.3 年 |

固定 gas 会使小额本金更差；若比例成本已经不低于整个持有期毛收益，增加本金也不能让比例部分
回本。Aave reserve factor 已体现在 liquidity index 中，不重复扣除。

## Aave 内部腿为何可重演但仍不够

本轮只读链上审计确认：

- Ethereum `chainId=1`；
- Aave V3 Ethereum Pool：
  `0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2`；
- WBTC：
  `0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599`，8 decimals；
- aEthWBTC：
  `0x5Ee5bf7ae06D1Be5997A1A72006FE6C607eC6DE8`；
- WBTC reserve 的 `ReserveInitialized` 位于 Ethereum block `16496800`，
  block hash
  `0x3c2c667bbaf71c8464614664ae575542768e04f2b7666d1c64f9fb118e059411`，
  时间 `2023-01-27T07:56:47Z`，交易
  `0x55440835991ceffab06a1f33871ca2a629d99d6fa73a223e46cc10049a374113`。

合约语义明确：

```text
aToken balance = scaled balance × getReserveNormalizedIncome(asset)
supply mint scaled amount = supplied amount / current index
withdraw burn uses current index
```

实际实现使用 ray 算术并有确定舍入。若只研究“已经持有 Ethereum WBTC，相对闲置 WBTC”的内部腿，
可以冻结区块、交易内顺序、proxy implementation/codehash、index、gas receipt、reserve flags、
available liquidity 和舍入后重演。

但 Pool 和 aToken 是可升级代理，不能用当前源码解释全部历史。正式研究必须按区块绑定 implementation
与 codehash；公共 archive RPC 只可作为可达接口，必须保存原始响应和哈希并双源核对，不能把第三方
endpoint 的当前可达性当作持久 SLA。Subgraph 的 indexing-time balance 适合交叉核验，不是精确
terminal balance 的语义所有者。

即使这条内部腿完全重演，本题仍因完整路径与经济门失败而停止。

## 完整原生 BTC 路径的来源缺口

WBTC 官方流程没有提供一个历史、逐用户、版本化且可直接复算的零售转换合同：

- 直接 mint/burn 通过 approved merchant，并要求 KYC/AML；
- mint 需要 BTC 确认后由 custodian 铸造，burn 也需 Ethereum 确认后再释放 BTC；
- 零售用户通常通过交易所转换；
- merchant/CEX 的历史费率、账户层级、最小额、价差、提现费、服务延迟、失败与司法辖区限制
  没有统一的不可变公开账本。

WBTC Open API 可以核对聚合 mint、burn 与 proof-of-reserves，不能重建某个用户在某一时点实际
支付的 BTC/WBTC 转换成本。没有唯一 venue/merchant、账户资格和当时费率凭证时，假设 1:1
零成本兑换会直接改写研究问题。

完整零售成本至少包括：

1. BTC 入金网络费和等待；
2. BTC/WBTC 交易、转换或 merchant 费用与价差；
3. WBTC 提现、ERC-20 approve 和 Aave supply gas；
4. Aave withdraw、WBTC 转回 venue 的 gas；
5. WBTC/BTC 兑换费用、价差、BTC 提现与网络费；
6. 为 gas 取得和保留 ETH 的成本；
7. 失败交易、暂停、流动性不足和延迟退出的实现损失。

这些缺口发生在结果前，不能用当前报价、最优商户或事后最低 gas 回填历史。

## 尾部风险与收益量级不匹配

### WBTC

- proof-of-reserves 证明公开地址余额与链上发行的关系，不等同于破产、制裁、权利负担或争议时
  的无条件法律受偿；
- 官方流程依赖 custodian、merchant、跨司法辖区密钥与运营协调；
- WBTC 合约具有 owner、mint、burn 和全局 pause 能力；
- mint/burn 与交易所转换可能因 KYC/AML、地区、服务或监管变化而受限。

### Aave

- 无借款供应者不会因自己的 health factor 被清算，但 reserve 坏账仍可能影响可兑付价值；
- withdraw 受当时未借出 underlying 流动性限制；
- paused reserve 会阻止 withdraw，frozen、inactive、supply cap 会影响进入或继续操作；
- 治理、Risk Steward、Emergency Guardian 和代理升级会改变 caps、利率、freeze/pause 与实现；
- Umbrella 是有限覆盖机制，不是无条件全额保险。

官方治理材料记录的 WBTC 毛供给收益约 `0.03%–0.04%`。忽略所有交易成本时：

- `1%` 本金损失需要约 `25–33` 年毛收益弥补；
- `10%` 损失需要约 `250–333` 年；
- `100%` 损失需要约 `2500–3333` 年。

这些数字不是事故概率预测，而是收益规模隐含的风险容忍门。现有短历史无法证明 wrapper、协议、
链、治理与退出联合风险已经低到与这一毛收益相称。

## 禁止救援

- 不把基准改成“已经持有 WBTC”，因为用户目标与本题起终点均为原生 BTC；
- 不用当前 APY、最高 APY、AAVE 激励或其他代币补贴替代实际 WBTC liquidity index；
- 不借款、不循环、不跨链、不加杠杆；
- 不忽略 approve、失败交易、gas、BTC 网络费、转换价差或提现费；
- 不选择事后最低 gas、最便宜 venue、最大本金或最长持有期；
- 不把 proof-of-reserves 写成赎回保证；
- 不把历史未出事故当作尾部风险为零；
- 不在 Aave/WBTC 暂停或流动性不足时假设即时、零滑点退出。

未来若用户本来就持有 Ethereum WBTC，可以另立“闲置 WBTC 对比 Aave WBTC 供给”的新问题；
它不复活本题，也仍需先证明约 `0.03%` 的收益能覆盖 gas 和协议尾险。

本预检没有创建代码、测试、checkpoint、行情缓存、收益结果、策略或计划；没有进入 Demo，
也没有访问钱包、账户、凭证、资金或订单。
