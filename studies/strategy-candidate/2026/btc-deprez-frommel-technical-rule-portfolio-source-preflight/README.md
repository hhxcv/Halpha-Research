# Deprez–Frömmel BTC 技术规则组合来源与目标预检

```yaml
opened_at: 2026-07-23
reviewed_at: 2026-07-23
research_kind: STRATEGY_CANDIDATE_SOURCE_PREFLIGHT
evidence_stage: PRIOR_ART_RULE_SOURCE_AND_OBJECTIVE_PREFLIGHT_ONLY
candidate_family_id: BTC_DEPREZ_FROMMEL_TECHNICAL_RULE_PORTFOLIO
proposed_candidate_id: DF24_ALL_FDR10_MEAN_LONG_CASH_12M_MONTHLY_EW_V1
status: NO_GO_OBJECTIVE_COST_SOURCE_AND_COMPLEXITY_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint: NOT_CREATED
btc_market_outcome_access: NONE
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

## 冻结问题

本预检只回答：

> Deprez 与 Frömmel（2024）公开的 75,360 条 BTC 技术规则动态组合，是否同时具备唯一可重演规则、
> 可审计历史来源、足够大的执行成本余量，以及“牛市绝对收益超过 1x BTC buy-and-hold”的直接证据，
> 从而值得在查看新的 BTC 市场结果前建立 checkpoint 和完整复现？

答案为否。论文是有价值的技术规则数据挖掘与风险管理研究，但作者的核心结论是成本后绝对收益
没有显著超过 B&H；优势主要来自较低波动、回撤和 VaR。最接近目标的 FDR-10%-Mean 总对数收益
只有 `4.19`，B&H 为 `4.15`，相对优势的盈亏平衡成本只有约每次交易 `1 bp`。在 2020–2021
牛市子样本中，该组合也低于 B&H。

完整复现还需要四种频率、六类指标、每月 12 个月回看、逐规则 stationary bootstrap、历史逐笔
成交、成交量、点差和费用时序。公开材料没有代码、月度入选规则清单或冻结输入，若无作者实现，
若干信号、FDR 和组合边界也不能唯一确定。这一收益/复杂度比不适合个人维护项目。

因此本题在 checkpoint、代码和任何新的 BTC outcome 前停止；不以 Best50、单一频率、单一指标、
做空、杠杆或更低成本版本救援。

## 论文规则与规模

论文使用 Bitstamp BTC/USD tick 数据，以 2012 年预热、2013 年形成规则，并从
`2014-01-01` 至 `2021-12-31` 做 2,922 个日历日的滚动伪样本外评价。每种频率生成 18,840 条规则：

| 规则族 | 每频率规则数 |
|---|---:|
| Moving average | 7,920 |
| RSI | 720 |
| Support and resistance | 1,890 |
| Filter | 1,575 + 1,260 |
| Channel breakout | 3,000 |
| OBV moving average | 2,475 |
| 合计 | 18,840 |

同一规则网格在 Daily、60m、30m、10m 四种频率运行，总计 `75,360`。每月初用过去 12 个月
成本后表现重新选择：

- `Best`：平均超额收益或 Sharpe 排名第一；
- `Best50`：相应指标前 50；
- `FDR-10%`：每条规则用 stationary bootstrap（论文给出 `q=0.1`、`N=1000`）形成 p 值，
  再按 `FDR+ <= 10%` 选取；
- 选中规则月初等额，规则自身在 BTC long 与 3M T-bill 之间切换。

这不是一个固定技术指标，而是至少 6 个总体元组合（3 种选择器 × 2 种目标指标）。论文还报告
4 个频率和 6 个规则类别的事后拆分；仅公开的元选择至少达到 26 个。内部 FDR 只修正当月规则池，
不能修正这些外层组合、频率、类别和子样本选择。

## 与目标直接相关的公开结果

论文 Table 3 的完整期总对数收益：

| 组合 | 总对数收益 | 相对 B&H 的 break-even cost/次 |
|---|---:|---:|
| BTC B&H | 4.15 | — |
| Best-Mean | 4.22 | 0.02% |
| Best50-Mean | 4.54 | 0.05% |
| FDR-10%-Mean | 4.19 | 0.01% |
| Daily FDR-Mean | 3.39 | -0.16% |
| Daily FDR-Sharpe | 3.54 | -0.13% |

作者明确报告前三个均值组合的绝对收益虽略高但不显著；Best50-Mean 在更深盘口点差或高费率
压力情景下降到 `3.47` 或 `3.63`，均低于 B&H `4.15`。高频版本的名义优势高度依赖小于
`5 bp/次` 的意外成本变化。

对用户的牛市目标，更直接的反证是 2020–2021 子样本：B&H 总对数收益 `1.86`，
总体 FDR-Mean 为 `1.82`，FDR-Sharpe 为 `1.56`。论文结论也说明技术规则主要在下跌期限制损失，
在泡沫或牛市中没有增加收益。因此不能把风险调整改善改写成“从牛市低点到高点绝对财富超过持有”。

## 唯一性与来源门

接受稿足以确认规则家族和参数网格，却不足以生成唯一逐时交易轨迹：

1. 没有作者代码、补充数据、每月选中规则清单或最小输入—输出样例；
2. RSI 均值更新、band、delay/holding 冲突、Filter 状态重置和重入等边界没有全部唯一化；
3. 信号公式的 `D[t+1]` 与收益公式的滞后仓位表达需要作者代码消除时点歧义；
4. FDR 缺随机种子、p 值和 Storey 调参完整实现、并列与空集处理；
5. “月初等额、月内不再平衡”不足以唯一确定子账户财富漂移还是逐日恢复等权；
6. 论文现金腿为 3M T-bill，不等于交易所普通现金或稳定币。

历史输入也没有论文绑定的不可变身份。论文引用 Bitcoincharts 的 Bitstamp 逐笔 CSV、
Bitcoinity 的 0-BTC bid-ask spread 与 OECD 3M T-bill，但没有归档对象、SHA-256、完整系列标识或
point-in-time 发布时间账本。当前实测 Bitcoincharts 的 HTTP/HTTPS 目录与文件端点 `0/4` 可达；
Bitcoinity 当前导出虽可取得 4,970 个日点，却是会持续更新且可能回填历史的全历史视图。当前
Bitstamp REST 端点不能反推论文使用的完整历史 tick 与历史点差。

## 个人维护复杂度门

即使来源完整，完整协议仍需：

- 四个频率的连续 tick-to-bar 聚合和成交量状态；
- 每月维护 75,360 条规则的过去一年成本后轨迹；
- 对每条规则执行 1,000 次 stationary bootstrap 和 FDR 选择；
- 维护历史点差、费率、现金收益、规则成员与组合子账户账本；
- 对至少 26 个外层已公开元试验再做 selection-adjusted 检验。

论文使用高性能计算。对于只有约 `1 bp/次` 的主要绝对优势余量，这一复杂度和来源治理成本
显著超过预期价值；简化为 Daily、Best50、OBV 或 MA 会变成看过公开结果后的新策略，不是成熟
第三方实现复用。

## 禁止救援

- 不运行新的 BTC 收益来“确认”已经触发的目标、成本和复杂度停止门；
- 不选择公开结果中表现最好的 Best50、频率、规则类别或子样本；
- 不把 Sharpe、Calmar、回撤或 VaR 改成绝对收益主门；
- 不改用更低费用、忽略点差、同 bar 成交或不可执行的 3M T-bill；
- 不用杠杆、做空或保证金附录救援 long/cash 目标；
- 不把 Binance、Coinbase 或其他数据源替换称为论文精确复现；
- 不在结果后改变 bootstrap、FDR、等权或信号状态语义。

若未来作者公开代码、冻结输入和成员轨迹，也只能重新评估“是否可复现”；论文现有公开的绝对收益、
成本缓冲和牛市结果仍不足以支持本用户目标。任何受其启发的低复杂度新规则必须登记为全新问题，
不能复活本家族。

本预检没有创建代码、测试、行情缓存、信号、策略或计划；没有进入 Demo，也没有访问账户、资金、
凭证或订单。
