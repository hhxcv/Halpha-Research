# 来源与可重演性审计

访问日期：2026-07-23。

## 正式论文与公开版本

- Rehan Arain、Stephen Snudden，*When Are Statistical Forecast Gains Economically
  Relevant? Evidence From Bitcoin Returns*，Journal of Forecasting 45(3)，
  1245–1260，DOI
  [`10.1002/for.70077`](https://doi.org/10.1002/for.70077)。
- [Wiley 正式全文页面](https://onlinelibrary.wiley.com/doi/full/10.1002/for.70077)
  提供论文正文、公式、表格和结论。
- [ResearchGate 作者页面及可读全文](https://www.researchgate.net/publication/398812842_When_Are_Statistical_Forecast_Gains_Economically_Relevant_Evidence_From_Bitcoin_Returns)
  用于逐项核对正文和表 5。
- [SSRN 记录](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5868483)
  标记书面日期为 2024-09-01、发布日为 2025-12-12。
- [2025 Canadian Economics Association 完整议程](https://cdn.wildapricot.com/474821/resources/Documents/pdf/CEA-2025/CEA%202025%20Full%20Programme%20with%20online%20day.pdf)
  已在 2025-05-31 的时间序列与预测专场公开列出论文题目和两位作者；这是当前核到的首个公开痕迹，
  但不是可读全文。
- [IDEAS/RePEc 记录](https://ideas.repec.org/a/wly/jforec/v45y2026i3p1245-1260.html)
  用于核对出版元数据与摘要。

论文的数据可用性声明只有“支持研究结论的数据可向通讯作者合理索取”。公开页面没有数据文件、代码、
逐日预测、精确 ticker 清单或固定原始对象身份。本预检没有代表用户联系作者，也没有使用登录或付费
渠道请求非公开材料。

正文明确引用 `Supporting Information` 中的 `OnlineAppendix.pdf`（包括表 A3 和 1/2/3 个标准差
阈值稳健性结果）。Wiley 正文页可确认附件存在，但公开搜索未返回附件文件名或可直接访问链接；
直接访问正文又受到站点 403 挑战，ResearchGate 的公开 PDF 也不包含该附件。因此本次没有审阅
Online Appendix，来源覆盖不完整；附件中的结果不能被当成本预检已核实的证据。

## 可从论文唯一提取的高层规则

论文说明：

- 全样本为 2017-02-23 至 2024-02-23，共 1826 个日频观测；
- 预测评价期为 2021-10-01 至 2024-02-22；
- 每个模型只包含 BTC 和一个预测指数；
- 对 BTC、USD、SSE 等价格序列使用增长率；
- 每天用 expanding window 重估双变量 VAR；
- 每天生成一步向前预测；
- VAR 滞后阶数按 AIC 选择；
- long-only 在预测 BTC 次日收益为正时持有 BTC，否则为空仓；
- long-and-short 按预测符号取 `+1/-1` 仓位；
- below-threshold 在预测绝对值不超过实时 expanding forecast standard deviation 时使用
  多空信号，超过阈值时持有 BTC；
- 预测指数收盘时间被描述为 14:00–19:00 EST，BTC 收盘为 19:00 EST；
- 除 FFR、EPU、FSI、WTI、Gold 等另有说明外，序列主要来自 Investing.com。

这些信息说明机制，但不足以唯一生成逐日仓位。

## 未闭合的输入与时间语义

1. 论文称 BTC 价格“由各交易所收盘价构造”，但没有列出交易所、权重、异常值、缺失值或历史成分
   变化；也没有给出可固定身份的序列。
2. `US Dollar Index` 与 `Shanghai Composite Index` 没有给出 Investing.com 的精确 instrument
   identifier、ticker、币种、价格类型或下载时间。
3. 1826 个观测明显不是连续 24/7 日历日；论文没有说明周末、各国假日、跨市场不同休市日如何合并、
   前向填充或删除。该选择会改变 VAR 样本和周末 BTC 持有收益。
4. “19:00 EST”没有说明全年固定 EST 还是随纽约夏令时变化的 ET，也没有给出实际成交场所和 bar
   边界。论文笼统声称传统输入在 BTC 之前收盘，但这对两个重点输入都没有闭合：
   [ICE FX Indexes 方法](https://www.nyse.com/publicdocs/nyse/indices/ICE_FX_Indexes_Methodology.pdf)
   说明 DXY 指数计算和发布至 19:15 ET，晚于论文的 BTC 19:00；而
   [上交所官方交易时间](https://english.sse.com.cn/start/trading/schedule/)
   显示股票收盘集合竞价在上海时间 15:00 结束，并不属于论文所写的 14:00–19:00 EST 区间。
   这可能是论文使用了不同供应商日线截点，也可能是文字或时区错误；在具体 instrument 与时间戳
   未知时，两者都只能保留为待证信息时点假说。
5. 论文没有说明预测在 19:00 BTC 收盘形成后，是按同一个 19:00 收盘成交、下一笔成交、下一根 bar
   开盘还是其他价格成交。
6. AIC 没有给出候选滞后阶数上限、最小阶数、确定性项、每日重选还是固定一次，以及样本不足时的
   降阶和数值失败规则。
7. 未说明缺失预测、恰好为零的预测、信号翻转和周末跨期仓位的操作细节。

这些差异会改变信号方向和可执行收益，不是无关实现细节。

## 费用表的内部不一致

论文把策略收益定义为日收益的加总，并在 4.4.1 节反复声明每个 active trade 收取 0.2%。表 5
给出：

| 模型/执行 | trade days | gross | paper net | 0.2% 对应扣减 | 0.02% 对应扣减 |
| --- | ---: | ---: | ---: | ---: | ---: |
| USD long-only | 305 | 81% | 75% | 61.0pp | 6.10pp |
| USD long-and-short | 305 | 146% | 140% | 61.0pp | 6.10pp |
| USD below-threshold | 146 | 203% | 200% | 29.2pp | 2.92pp |
| SSE long-only | 262 | 76% | 71% | 52.4pp | 5.24pp |
| SSE long-and-short | 262 | 137% | 132% | 52.4pp | 5.24pp |
| SSE below-threshold | 146 | 112% | 109% | 29.2pp | 2.92pp |

表中净收益与把每个 `trade day` 机械扣除 0.02% 的数值吻合，而不是与作者用于论证零售可实现性的
0.2% 吻合。正文又称 USD 的 long-only、long-and-short 和 below-threshold 分别为
325、325、146 次交易，与表中的 305、305、146 不同。

此外，表 4 对 below-threshold 策略报告 USD 217.65%、SSE 123.14% 的 gross return；表 5 对
同名策略改为 203% 和 112%。两张表都把数字标为未扣费毛收益，14.65 和 11.14 个百分点的差异不能
由费用或舍入解释。

`trade days` 本身也不是可复核的成交或换手计数。评价期共有 625 个周一至周五日历日，但不是跨
DXY/SSE 假日统一定义的营业日；表中的 USD `305 + 320` 与 SSE `262 + 363` 数值上正好分割这
625 天。long-and-short 的公式每天恒取 `+1/-1`，表中却沿用与 long-only 完全相同的
trade/nontrade days。因此这些计数很可能对应信号方向日数，但无逐日序列就不能证明其精确语义。
正确费用必须从目标仓位变化重建：入场、出场和多空翻向的换手不同，翻向通常是两单位；持续持仓则
不应每日重复收取一次完整开仓费。论文没有给出这本账。

若仅沿用论文“每个 active day 线性扣费”的非标准口径，USD long-only 的 81% gross 机械反算为：

- 按表的 305 天和声明的 0.2%，约为 20%；
- 按正文的 325 次和声明的 0.2%，约为 16%；
- 同期论文报告 buy-and-hold 为 15.79%。

这只能说明论文成本结论对一个十倍文字/表格差异极敏感，不能称为正确净收益，也不能据此断言真实
超额收益只剩 0–4 个百分点。真实账本还缺少点差、滑点、现金收益、精确成交时刻；long-and-short
还缺做空融资、保证金、强平和借币语义。

## 超额盈利检验的范围

表 4 的 Anatolyev–Gerko 检验只覆盖未扣费的 long-and-short 和 below-threshold 收益，不覆盖
long-only，也不是扣费后的显著性检验。论文报告：

| 输入 | long-and-short p | below-threshold p |
| --- | ---: | ---: |
| USD | 0.053 | 0.007 |
| SSE | 0.097 | 0.105 |

按论文采用的 10% 门槛，SSE below-threshold 也不显著。更广义地，论文同时考察 12 个 predictors、
16 个 forecasts、多种执行规则及 1/2/3 个标准差阈值，但没有报告覆盖整套选择过程的全局多重检验
校正。因此不能把摘要中的“首次拒绝无超额盈利”扩展为所有 USD/SSE 执行方式或成本后稳健性。

## 风险指标的口径问题

论文将 Sharpe 公式中的分子解释为“cumulative return”，风险利率设为零，并报告 buy-and-hold
Sharpe 1.859、USD long-only 12.809。累计收益除以收益标准差不是常规的年化平均超额收益除以年化
波动率。论文也没有报告最大回撤、尾部损失、换手定义或仓位融资。

表 6 也没有说明使用 gross 还是 net-of-fee 收益。因此它只能视为论文自定义且费用口径不明的
收益/波动排序，不能直接作为本项目的净风险调整收益门禁。

## 独立验证边界

- 论文已使用并展示至 2024-02 的结果，不能把该区间重新运行后称为独立验证。
- 研究书面日期为 2024-09；当前核到的首个公开痕迹是 2025-05-31 CEA 议程，首个可读全文记录是
  2025-12-12 SSRN，Wiley 首发为 2025-12-17。截至 2026-07-23，无论按公开展示还是全文可得，
  严格事后区间都不足一个完整 BTC 牛熊周期。
- 在数据、代码和规则未闭合前，使用 2024-02 之后的数据选择 ticker、滞后上限、时区或成本解释会
  污染本来就很短的独立区间。

## 来源审计结论

论文提出的“宏观市场收盘信息可能在 BTC 中延迟反映”是一个可证伪机制，USD 与 SSE 也是彼此不同的
外部输入。但当前公开证据不能把它们提升为可冻结策略：

- 规则和数据身份不完整；
- 两张 gross-return 表互相冲突；
- 成本稳健性表存在精确十倍差错，且 active days 不是可扣费的真实换手；
- 正文与表格的 trade count 自相矛盾；
- 形式检验没有覆盖 long-only、费用后收益或全部选择路径；
- 风险调整指标不是可直接比较的标准口径；
- Online Appendix 未能访问，来源覆盖不完整；
- 严格发表后样本过短。

任何使用公开替代数据的尝试都必须作为新的 transfer 问题，从零冻结字段、时区、VAR 规格、交易成本
和独立区间；不得继承论文的 81%、146% 或 Sharpe 数值。
