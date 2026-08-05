# 来源预审结果

```yaml
status: NO_GO_DATA_AND_OUT_OF_SAMPLE_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE
checkpoint_created: false
strategy_frozen: false
market_result_opened: false
```

## 结论

当前不得创建 checkpoint，也不得开始候选收益回测。外部证据支持 BTC 期权存在值得进一步审查的波动率风险溢价机制，但不足以支持一个可按真实执行、保证金与独立时间证据复演的策略候选。

## 论文中最接近候选的已发表结果

下列数字只转录 Lucic 与 Sepp 在 2019-04-01 至 2024-05-06 全样本内报告的 coin-accounting 结果，不是 Halpha 结果，也不是独立验证：

| 论文策略 | 总收益 | CAGR | 年化波动 | Sharpe | 最大回撤 |
|---|---:|---:|---:|---:|---:|
| 周度 ATM short call + 小时 Delta 对冲 | 125.7% | 18.5% | 12.4% | 1.49 | -8% |
| 周度 ATM short straddle + 小时 Delta 对冲 | 307.5% | 34.1% | 27.8% | 1.23 | -33% |

本预审只把第一项视作唯一最接近线索，因为它只有一条期权腿、论文内风险调整表现更好，且比 short straddle 更符合个人维护与尾部风险控制目标。它仍未冻结。

论文成本和执行假设为：

- BTC-PERP Delta 对冲按每次交易 coin/USD 数量收取 5bp；
- 期权按 bid/ask 中点成交，再按成交权利金收取 50bp；
- 每小时按永续最近成交价重平衡；
- 资金费计入，风险自由利率设为零；
- 新 roll 的规模随 coin NAV 复投。

这些假设没有重放真实期权限价成交、盘口深度、排队、部分成交和永续 BBO，因此报告收益与回撤不能被当作可执行结果。

## 阻断项

### 1. 官方数据不足以复演

要复演论文候选，至少需要每个 roll 和对冲时点的完整期权合约集合、合约元数据、历史 bid/ask、数量、open interest、标记/指数价、BTC-PERP bid/ask 与成交、资金费、结算价，以及当时生效的费用和风险规则。

Deribit 官方公开接口没有提供覆盖所需历史的完整组合。成交历史无法恢复未成交报价、可用深度或按 open interest 选 strike；当前 order book 也不能恢复过去状态。因此在官方数据要求下直接 NO-GO。

Tardis 可提供第三方 quotes、options chain 和盘口历史，但当前未取得；免费月首日样本不足，普通年付四年历史也不能覆盖论文的 2019 起始期。即使以后接受并购买 Tardis，也必须先固定数据许可、内容身份、覆盖缺口和质量检查，不能把供应商可用性等同于已取得证据。

### 2. 没有独立样本外

论文在截至 2024-05-06 的同一数据上设计、比较和报告策略，在线发表于 2024-07-12。它没有 untouched holdout、walk-forward 或论文发表后的复演。

论文还比较了：

- BTC 和 ETH；
- 周、月、季期限；
- ATM、25D、10D call/put；
- straddle、strangle、spread、risk reversal、butterfly；
- 多空方向和 coin/USD accounting。

没有披露与这一完整选择空间相称的多重比较修正。只挑选表现最好的列会产生选择偏差。未来若取得数据，2024-07-12 之后到事先固定 cutoff 的区间必须在 checkpoint 前保持未触达。

### 3. 保证金、清算和 24/7 维护未合格

- short call 对跳跃上涨和 Gamma 暴露敏感；按小时对冲不能覆盖小时内跳跃；
- 期权限价成交、流动性断层、永续资金费和期限期货/永续基差会改变结果；
- Deribit 标准或组合保证金、增量清算及历史规则变化没有在论文回测中逐时重放；
- 论文最大回撤不是“从未触发真实保证金或清算”的证据；
- 每小时全天候对冲仍需要自动化、故障恢复和异常保护，不能仅凭一条期权腿认定为低运营复杂度。

### 4. Covered call 与 put selling 不符合当前目标

- 未对冲 covered call 会截断 BTC 牛市右尾；Lucic 与 Sepp 报告其 coin 表现略负、USD 总收益低于持有 BTC，更接近降低波动而不是超越 buy-and-hold；
- 论文的 put selling 使用 BTC 抵押的反向 put，并非通常意义的 USD cash-secured put，coin 表现同样略负，且经济暴露接近杠杆 BTC 多头；
- Anchorage 的过滤 covered call 是合成定价且经过多组合选择，没有足量论文后盲测，不能补足这一缺口。

## 解锁条件

以下条件必须全部满足，才可以另行创建 checkpoint；本目录本身不是 checkpoint：

1. 固定可复演的数据合约，覆盖历史期权链、BBO/数量、open interest、BTC-PERP BBO/成交/资金费、指数与结算、合约元数据、历史费用、保证金和清算规则。
2. 固定数据来源、许可、可重取规则、不可变内容身份、覆盖缺口与质量检查。若仍要求官方历史源，必须等待或取得 Deribit 官方等价归档；Tardis 不能替代该要求。
3. 在打开任何收益前，只冻结一个策略身份、roll/strike 规则、对冲规则、coin/USD accounting、仓位上限、费用/点差/滑点、保证金与清算代理、基准和否定门槛。
4. 披露既有论文和人工审阅涉及的完整候选空间，并为后续任何新增参数搜索固定试验数及选择偏差处理。
5. 把 2024-07-12 以后至事先固定 cutoff 的区间保留为真正未触达验证；开发门失败时默认不启封。
6. 使用能表达限价成交、资金费、保证金与清算反馈的成熟执行组件或明确保守代理；不能用期权中点加固定成本直接形成可交易结论。

在这些条件满足前，本方向只保留为机制上独立于 basis/funding carry、但证据与运营尚未合格的来源线索。
