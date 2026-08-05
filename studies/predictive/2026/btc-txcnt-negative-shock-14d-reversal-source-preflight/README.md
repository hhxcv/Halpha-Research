# BTC TxCnt 负冲击后 14 日反转来源预审

```yaml
opened_at: 2026-07-23
reviewed_at: 2026-07-23
research_kind: PREDICTIVE
evidence_stage: SOURCE_AND_PRIOR_ART_PREFLIGHT_ONLY
candidate_family_id: BTC_TRANSACTION_COUNT_NEGATIVE_SHOCK_REVERSAL
proposed_candidate_id: BTC_TRANSACTION_COUNT_NEGATIVE_SHOCK_14D_REVERSAL_LONG_CASH_V1
status: NO_GO_DIRECTION_HORIZON_AND_PIT_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint: NOT_CREATED
btc_price_outcome_access: NONE
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

## 冻结问题

本预审只回答：

> 现有一手研究和可取得来源是否足以在不搜索阈值、期限或市场状态的条件下，唯一冻结
> “BTC 日 `TxCnt` 负冲击后做多 14 日”的反转预测，并值得占用本地 BTC 收益回测预算？

答案为否。直接论文只报告正向交易活跃度 VAR 创新后约第 3 日的小幅正响应，以及到第
6 日的完全回吐；它没有定义可交易的负冲击阈值，也没有 14 日目标。后续 exact-variable
研究没有发现交易数对 BTC 收益的时变 Granger 预测，另有研究得到强状态依赖而非无条件
反转。

Coin Metrics 当前 Community API 可以完整读取 `TxCnt`，但没有历史 vintage、首次发布
时间账本或不可变修订档案；`AssetEODCompletionTime` 的早期值还包含集中回填。当前
快照可用于历史关联，不足以声称历史决策时点可交易。

本题因此在 checkpoint、策略代码和 BTC 价格结果之前停止。

## 为什么外部结果不能映射为本规则

Koutmos（2018）使用双变量 VAR 的一标准差创新。论文报告正向交易活跃度冲击后 BTC
累计响应在第 3 日约为 `+0.30%`，到第 6 日已被回吐。这里至少有四个不可无损转换的差距：

1. VAR 创新不是对原始 `TxCnt` 日变化执行固定 z-score 阈值；
2. 论文只报告正向创新，负向镜像来自线性模型对称性，不是被单独验证的交易事件；
3. 第 6 日回吐不等于从负冲击后持有 14 日能够获得正收益；
4. 论文没有 long/cash 状态机、执行时点、成本或样本外经济检验。

Hu、Oxley 与 Lang（2019）直接使用 unique transaction count 的对数变化，并在滚动和
recursive-evolving 时变 Granger 检验中使用最多 12 个滞后；各误差假设和时期均未发现
交易数预测 BTC 收益。`12` 是最大 VAR 滞后，不是 12 或 14 日持有期。

Hau 等（2021）发现关系依赖收益和交易活动所在分位：高活跃在牛市与熊市中的方向不同。
这反对无状态、单阈值反转。较新的多币机器学习只说明 transaction count 在 54 个特征的
联合模型中有有限重要度，不能隔离本题的 BTC 方向、阈值或 14 日期限。

## 来源与可触达率

Coin Metrics 官方将 `TxCnt` 定义为 UTC 日内写入账本的非 coinbase 交易总数；一条交易
不必真的转移 BTC 才会计入。日频时间戳是区间起点，D 日值不能在 D 日 00:00 使用。

2026-07-23 的只读来源审查观察到：

| 能力 | 实际观察 | 裁决 |
|---|---:|---|
| Community 目录中的 `btc/TxCnt/1d` | 标记为 community | `REACHABLE` |
| 当前完整 GET | 6,411 行，2009-01-03 至 2026-07-23 | `100% CURRENT_SNAPSHOT` |
| 当前快照缺日/重复/null | `0 / 0 / 0` | `PASS_STRUCTURE` |
| 20 次定点探测 | `20/20` HTTP 200 | `100% POINT_PROBE` |
| 延迟 | 中位 384ms，p95 721ms | 仅本次观察，不是 SLA |
| 历史 vintage / 首次发布账本 | 不提供 | `0% / NO_GO_PIT` |
| 未来 paper 前向采集 | completion 后保存首次响应 | `CONDITIONAL_GO` |
| 真实资金使用 | Community 非商业许可边界未解除 | `LICENSE_BLOCKED` |

当前快照的网络可达率不能外推为未来 SLA、历史可交易率、指标经济质量或策略胜率。

## 完成时间与行动语义

只有 `TxCnt` 和 `AssetEODCompletionTime` 均非空，且本地取得时间不早于 completion
时间，未来前向研究才可把该日视为完成。2025 年以来，completion 相对次日 00:00 UTC
的延迟中位数约 3.00 小时、p90 约 3.74 小时、p99 约 8.72 小时，最大约 94.17 小时。
因此不能冻结“每日 D+1 04:00 必然可用”，只能事件驱动轮询，未知或延迟时不行动。

API 不提供 initial-release vintage；官方也会重算和清洗历史。2021-02-26 以前大量
completion 时间属于集中回填，不能代表当年实际可得时点。官方 GitHub archive 只覆盖
2026-03-26 至 2026-05-24 的短窗口；短期重叠值稳定只是旁证，不能重建全历史 PIT。

## 规则自由度门

下列每项都没有唯一一手锚点：

- 冲击使用 VAR 创新、原始对数变化、滚动 z-score、扩展 z-score或尾部分位；
- 阈值使用 `-0.5/-1/-1.5/-2σ` 或某一分位；
- 持有 3、6、7、14、21 或 30 日；
- 重叠信号忽略、重置、累计或延长持有；
- 使用牛熊、价格暴跌、减半、Ordinals/Runes 或其他状态过滤；
- 与现金、B&H 或价格冲击匹配事件中的哪一个比较。

在这些维度未由外部来源唯一固定时建立 checkpoint，会把研究变成结果驱动的组合搜索。

## 禁止救援

- 不扫描冲击窗口、z-score 阈值、分位和期限后保留赢家；
- 不把正向 VAR 创新的线性镜像称为已发表负冲击结果；
- 不把第 6 日回吐改写成 14 日反转；
- 不在结果后加入牛熊、减半、铭文/Runes 或价格暴跌过滤；
- 不换成地址数、转账量、费用、mempool 或交易所成交量；
- 不用当前修订快照冒充历史 PIT，不假设同日收盘即可交易；
- 不改变 execution venue、费用、滑点、冷却或基准；
- 不把重叠 14 日标签当作独立事件。

未来若出现明确冻结负冲击定义和期限的一手研究，以及可审计历史发布时间的来源，必须
作为新的问题登记，不能复活本家族。当前可保留的窄线索是 transaction count 可能作为
多变量、非线性的一日预测辅助特征；它不是本题修复。

本预审没有创建代码、测试、行情缓存、信号、策略或计划；没有进入 Demo，也没有访问
账户、资金、凭证或订单。
