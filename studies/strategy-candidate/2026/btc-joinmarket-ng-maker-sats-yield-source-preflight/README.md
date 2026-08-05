# JoinMarket NG maker BTC 费收入来源、安全与可重演性预检

```yaml
opened_at: 2026-07-23
reviewed_at: 2026-07-23
research_kind: STRATEGY_CANDIDATE_SOURCE_PREFLIGHT
evidence_stage: PRIOR_ART_SOURCE_SECURITY_AND_SELECTION_PREFLIGHT_ONLY
candidate_family_id: BTC_NATIVE_COINJOIN_MARKET_MAKING
proposed_candidate_id: BTC_JOINMARKET_NG_DEFAULT_MAKER_V1
legacy_reference_version: joinmarket-clientserver_v0.9.12
active_reference_version: joinmarket-ng_0.34.2
active_reference_commit: 2bf118134e07661d479181fea2d13e9778c82e2d
status: NO_GO_DATA_SECURITY_AND_SELECTION_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint: NOT_CREATED
local_strategy_outcome_access: NONE
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

## 冻结问题

本预检只回答：

> 使用当前维护的 JoinMarket NG `0.34.2`，将 maker 规则冻结为相对费率
> `20 ppm`、矿工费贡献 `0`、关闭费率随机化，并把全部初始 BTC、fidelity
> bond、热钱包和运维成本计入分母后，公开的逐时点资料是否足以证明一个新
> maker 可稳定增加净 BTC，且实现成熟度足以建立 checkpoint？

答案是否。公开证据证明市场存在、确有非零 maker 费用，却不能重演一个新
maker 在给定报价、金额、bond 权重和在线率下会被选择多少次。旧参考实现已
归档并明确不建议继续使用；新实现仍在快速演进和外部审计过程中。问题因此
停止在 checkpoint、策略代码、节点运行、Demo 和任何真实资金动作之前。

## 机制与正确基准

JoinMarket taker 选择多个 maker，共同构造一笔 CoinJoin。maker 提供可成交
UTXO，并从自己的找零中获得 taker 支付的费用。相对费率订单的单次毛收入为：

```text
gross_sats =
    round_half_even(coinjoin_amount_sats × relative_fee)
    - maker_miner_fee_contribution_sats
```

冻结的默认规则下：

```text
relative_fee = 0.000020
maker_miner_fee_contribution_sats = 0
fee_randomization = disabled
```

因此，`0.1 BTC` 成交一次约获得 `200 sats`，`1 BTC` 成交一次约获得
`2,000 sats`。即使 `1 BTC` 每天完整周转一次，毛收入也只有约
`0.0073 BTC/年`，即全本金的 `0.73%/年`；每周一次约为 `0.104%/年`。
这只是量纲检查，不是对可实现成交频率的假设。

正确基准是同一初始 BTC 的自托管 B&H。分母必须包括：

- 可成交热钱包 BTC；
- fidelity bond 中公开且定期锁定的 BTC；
- 等待成交但未产生收入的 BTC；
- 为入金、退出、bond、UTXO 整理和未来恢复预留的 BTC。

主指标只能是完整退出后的净 BTC：

```text
net_terminal_btc =
    initial_btc
    + realized_maker_fees
    - maker_miner_contributions
    - entry_exit_bond_and_consolidation_fees
    - node_tor_hardware_power_costs_in_btc
    - realized_security_operational_and_liquidity_losses
```

界面或日志中的累计 maker fee、年化毛费率和 CoinJoin 总量都不能替代该指标。

## 外部结果能证明什么

JoinMarket NG 团队发布的 2026 年主网研究，在
`2025-05-01` 至 `2026-05-01` 识别：

- `10,581` 笔 JoinMarket CoinJoin；
- `68,718` 个 maker slot；
- 合计约 `560,879,417 sats`，即 `5.60879417 BTC` 的 maker 费用。

这证明协议有真实需求和非零 BTC 费池。它不能证明新进入者能获得其中的稳定
份额。研究同时指出 maker offer feed 没有唯一、权威的历史订单簿；研究者的
快照只是某个 watcher 的视图。2026-05-22 的 bond 快照中，95 个 bond 的
94.5% 选择权重集中在前 10 个 maker，进一步表明“市场总费池 ÷ maker 数量”
不是可实现收益率。

链上交易可以帮助推断实际发生的 CoinJoin 和部分费用，却没有记录：

- 同时点全部合格报价及各 watcher 的可见差异；
- maker 的在线、拒绝、超时、协议失败和 taker 请求；
- taker 当时的随机选择、费用过滤和 bond 权重分母；
- 新 maker 在指定金额范围内实际可成交的 UTXO 集；
- 未成交资金的等待时间与机会成本。

因此，聚合费用不能无歧义归属给预先冻结的新 maker 规则。

## Fidelity bond 不是免费增强

Fidelity bond 会提高 maker 被 taker 选择的概率，但同时改变本金、风险和隐私：

- bond UTXO 在约定期限内不能用于 CoinJoin 流动性；
- bond 的金额、期限和链上来源公开，可能产生可链接性；
- 取得更高权重需要锁定更多 BTC，必须计入全部初始本金；
- 事后选择最优 bond 比例，会把集中度信息泄漏进策略定义。

不得用“加入足够大的 bond 就会成交”救援本问题。未来若重开，只能在读取结果
前冻结一个有独立依据的 bond 上限，并以全部本金计算净 BTC。

## 实现成熟度门

旧 `joinmarket-clientserver` 仓库已归档，最终版 `v0.9.12` 明确警告不应继续
使用，除非使用者能独立确认其不可被利用；发布说明提及 `joinmarket-ng`，
但明确不构成安全推荐。

`joinmarket-ng` 是当前维护替代实现，本预检固定到 `0.34.2` /
`2bf118134e07661d479181fea2d13e9778c82e2d`。它修正了旧实现并提供新的
maker 命令，但项目安全说明仍把外部审计描述为进行中。本项目不把“代码公开、
主网可运行、近期有安全修复”等同于“适合长期持有真实 BTC 的成熟核心组件”。

Signet 可以验证协议连接、配置、找零守恒和“不丢币”不变量，不能验证主网
需求、bond 选择概率、竞争费率或净收益。

## 精确停止条件

本题在以下任一条件成立时保持关闭；目前多项同时成立：

1. 研究对象仍是已归档的 legacy yield generator；
2. 没有同时点报价、金额范围、bond 权重、在线状态和选择分母；
3. 只能观察聚合链上费用，不能重演冻结规则的成交份额；
4. 全本金、链上费和运维成本后的保守净 BTC 下界不能证明大于零；
5. 一次现实的热钱包或实现损失可吞噬多年毛费用；
6. 当前替代实现尚无可核验的最终外部审计结论；
7. 必须先投入真实资金才能回答基础成交经济性问题。

未来只有在公开或有许可的逐时点数据覆盖率足够、版本与审计状态固定、且无需
先投入真实资金即可完成经济性预检时，才可另开新问题。不得把之后的新数据
回填为本题的通过证据。

本预检没有创建策略代码、测试、checkpoint、钱包、节点、账户、Demo、资金或
订单；也没有读取本地 BTC 策略结果。
