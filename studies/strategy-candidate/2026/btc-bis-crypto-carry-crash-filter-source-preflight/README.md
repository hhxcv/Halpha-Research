# BIS《Crypto carry》到 Binance BTC 现货 long/cash 风险过滤器：来源预检

## 结论先行

- 研究结论：`INSUFFICIENT_EVIDENCE`。
- 操作结论：`NO_GO_REGRESSION_ONLY_AND_BINANCE_PROXY_NOT_EQUIVALENT`。
- BIS Working Paper 1087 的 2023 年原版支持一个连续预测回归层面的经验命题：较高的固定期限 crypto carry 与之后较差的 BTC 价格结果或更强的下行不对称有关。它没有给出可唯一复算的“高 carry”门槛、long/cash 仓位映射、离场与重入规则、信号发布时间、下一可执行时点、滚动估计协议或成本后交易验收线。
- 当前官方 PDF 标为 2025 年 10 月修订版；该版扩展并改动了样本和数据来源，却删除了原版独立的 crash-risk 小节、对应回归式与表格。它没有把 2023 年规格冻结后在新增时期做真正样本外确认。
- 论文输入是供应商生成的 1 个月与 3 个月恒定期限 annualized basis。论文没有披露供应商的合约选择、滚动、插值、外推、日界线或逐日发布时间。Binance 官方接口只直接标识 `CURRENT_QUARTER`、`NEXT_QUARTER` 和 `PERPETUAL`，其 basis 接口也不提供论文期所需的完整历史恒定期限序列。把任一 Binance 季度合约、连续合约或永续资金费直接代入都会改变原构造。
- 因此本轮不形成策略候选，不下载或读取 BTC 行情、basis、funding 或回测结果序列，不运行市场回测，不创建代码、checkpoint 或证据数据，不接触 Demo、真实账户、订单或交易所状态，也不改变当前 L4 事实。

这项 NO_GO 不是对论文经验关系真假的最终否定，也不是发现了某个不利阈值。它只表示：截至 2026-07-24，可取得的原始来源不足以把该关系唯一、事前、无拟合地翻译成可复现的 Binance BTC 现货 long/cash 风险过滤器。

## 固定研究问题

> BIS Working Paper 1087 的官方 2023 年原版及 2025 年 10 月修订版，是否共同给出一套无需研究者补充选择、能在信息到达后下一可执行时点运行、并可由 Binance 官方数据复算的 BTC 现货 long/cash 风险过滤规则？

只有同时满足以下条件才能进入历史检验：

1. 原始来源给出唯一的 carry 变量、单位、期限和构造；
2. 原始来源给出唯一的“高”定义或冻结模型，以及 long/cash 动作映射；
3. 信号观测、发布时间、执行滞后、持有、退出和重入均能事前确定；
4. Binance 官方数据能等价复算论文输入，而不是研究者另造 proxy；
5. 费用、价差、滑点和现金状态能进入同一成本后验收口径；
6. 至少存在冻结规格后的真正样本外证据；
7. 该证据不依赖仓库内既有 carry 失败结果来挑选门槛、合约或方向。

本轮只有“论文身份、版本和样本范围”可以完整锁定；其余关键门槛至少部分失败，详见 [`result.md`](result.md)。

## 原论文实际给出的对象

2023 年原版的组织性期货定价关系为：

```text
F_t = S_t × exp[(r_t + u_t - y_t) × (T - t)]
```

并把期货相对现货的 carry 分解为到期前期货价格变化与同期现货价格变化。原版 crash-risk 规格本质上仍是预测回归：

```text
future_outcome = alpha + beta × carry_t + error
```

其主要 crash 表使用标准化的一月期 BTC basis，考察之后一个月或三个月的收益/偏度类结果，并以 OKEx 与 CME 为代表 venue。它不是 Binance 专属规格，也不是交易状态机。尤其没有：

- 二元 crash 事件定义；
- “高 carry”的唯一绝对门槛、分位门槛或实时标准化窗口；
- 可在未来使用的冻结系数、估计样本、重估频率或模型版本；
- 从连续预测值到 `LONG`/`CASH` 的唯一映射；
- 退出后何时重入、信号冲突如何处理或最短持有期；
- 数据何时可见、使用哪个日界线以及下一笔交易采用哪个可执行价格；
- long/cash 切换的现货手续费、点差、滑点和现金收益口径。

论文讨论的 cash-and-carry 是持有现货并做空期货的两腿套利问题。把它改成只持有 BTC 现货或现金，会移除对冲腿并新增方向性市场择时；这不是对论文交易策略的机械实施。

## 版本边界

| 项目 | 2023 年 4 月官方原版 | 2025 年 10 月官方修订版 | 对规则移植的含义 |
|---|---|---|---|
| 版本状态 | BIS Working Paper 1087 初始公开版 | 当前 BIS 官方 PDF | 两版必须分开识别，不能把当前网页摘要当作当前 PDF 的完整方法 |
| 日频样本 | 2019-03 至 2022-01；CME 起始更晚 | 2019-03 至 2024-07；CME 起始更晚 | 扩样本不等于冻结规则后的 OOS |
| 数据来源 | Skew | Skew 与 CoinMetrics | 数据合同发生变化 |
| carry 输入 | annualized、1m/3m constant-maturity basis | 仍为 annualized、1m/3m constant-maturity basis | 两版都未公开滚动/插值算法 |
| crash 规格 | 有独立小节、回归式和表格 | 独立规格被删除 | 当前修订版未保留原 crash 模型作为复核对象 |
| 交易规则 | 无 | 无 | 两版合起来仍不能唯一确定 long/cash 规则 |

当前 BIS 网页仍保留“高 carry 预测未来价格崩跌”的摘要表述，但当前 PDF 的方法结构已变化。网页摘要不能替代被删除的回归规格，也不能补出交易规则。

## Binance 等价映射为什么失败

论文所需对象是给定日的恒定一月或三月期限期货价格/basis。可交易合约却有各自固定到期日；要维持恒定期限，必须在相邻合约之间选择并滚动或插值。论文和供应商文档包没有在可取得来源中给出：

- 每日纳入的具体 Binance symbol 与结算币种；
- COIN-M、USD-M 或其他历史合约口径；
- 使用成交价、标记价、指数价还是供应商快照；
- 目标期限两侧合约的选择规则；
- 权重、日计数、年化分母、到期日处理和外推规则；
- venue 聚合还是单 venue，及其缺失/停牌处理；
- 日末时间、时区、修订策略和 point-in-time 发布时刻。

Binance COIN-M 官方 basis 接口返回指定 `contractType` 的 basis、basis rate 与 annualized basis rate，但 `contractType` 只有永续、当季和次季，且官方说明只提供最近 30 天。`exchangeInfo` 能给出实际 symbol、类型与交割时间；公开档案能提供原始 spot/期货 kline，却都不能恢复 Skew 已生成的恒定期限序列或证明某种本地插值与论文一致。

所以以下做法都属于新研究选择，不能冒充论文复现：

- 用当季合约替代一月恒定期限；
- 在当季与次季之间自行线性插值；
- 用连续合约 K 线替代固定期限 basis；
- 用永续 premium 或 funding 替代交割合约 carry；
- 用 Binance 自带 `annualizedBasisRate` 直接替代 Skew 字段；
- 从回归系数、历史分位或任意百分比派生现金门槛。

## 与仓库内既有 carry 研究的关系

- [`btcusdt-quarterly-basis-cash-carry`](../btcusdt-quarterly-basis-cash-carry/README.md) 研究正基差的两腿季度 cash-and-carry；它不是现货 long/cash crash filter。
- [`btc-quarterly-backwardation-spot-futures-substitution-source-preflight`](../btc-quarterly-backwardation-spot-futures-substitution-source-preflight/README.md) 研究反向季度基差下的现货—交割合约替代；方向和终点不同，但共享固定到期 basis 与合约映射问题。
- [`btc-negative-funding-spot-perp-substitution-overlay`](../btc-negative-funding-spot-perp-substitution-overlay/README.md) 及既有 perpetual carry 研究使用 funding 时钟；它们不是论文恒定期限 carry 的独立复现。
- 仓库内这些研究已经报告不同形式的证据不足或失败。本轮没有打开它们的市场输入、代码、checkpoint 或数值结果，也不使用其失败来反向选择本题的合约、阈值或方向。

本题的动作对象虽从“获取 carry”改成“根据 carry 规避方向性风险”，但信号仍来自同一类衍生品—现货资本分割机制。既有失败不能证明本题失败，也不能作为独立确认；它们只阻止把多个相近 carry 包装成相互独立的 Alpha。

## 研究与产品边界

- 当前 L4 入口仍为 `docs/L4/HALPHA-PLAN-001-current-plan.yaml`；本目录不修改任何 L0–L4 语义或当前计划事实。
- 当前产品策略不因本预检增加、替换或启用第二策略。
- 本轮新增物仅为 `README.md`、`sources.md`、`result.md`。
- 没有 `study.py`、preregistration、checkpoint、缓存、manifest、图表、行情文件或回测输出。
- 没有 API 市场数据调用、账户调用、Demo/live 操作、资金、订单、委托或交易所变更。
- 没有 stage、commit 或 push。

