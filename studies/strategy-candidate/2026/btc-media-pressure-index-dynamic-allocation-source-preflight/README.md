# BTC BMPI 动态配置策略来源与规则预检

- 研究类型：`STRATEGY_CANDIDATE_SOURCE_PREFLIGHT`
- 访问截止：`2026-07-24`
- 产品基准：`60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- 状态：`NO_GO_UNIQUE_V9_RULE_PIT_GDELT_AND_SELECTION_INTEGRITY_BEFORE_CHECKPOINT`
- 结论：`INSUFFICIENT_EVIDENCE`
- 市场收益数据边界：`NONE_ACCESSED_OR_COMPUTED`
- 产品、Demo、账户、资金和订单影响：`NONE`

## 问题与门禁

本次只核查一个 outcome-free 问题：Parfenovich（2026）的 BMPI 及
`V9 / SHARPE_MODE` 是否已经公开到足以在不查看 Halpha 市场结果前，冻结成一个可按当时可得
GDELT 信息重演、成本后公平比较 1× BTC buy-and-hold、适合个人维护的策略候选？

候选必须同时满足：

1. BMPI 公式、过滤 preset、日界线、数据可得时点和缺失处理只有一个公开版本；
2. V9 的趋势状态、级联仓位、波动率目标、回撤保护、trailing/time/return exit、执行与成本全部
   可由公开规则生成唯一逐日目标仓位；
3. 版本和参数在拟称为测试期的结果之前冻结，完整披露 V1–V9、模式和指标选择；
4. 2015–2026 GDELT 输入具有逐对象身份、完整性与 point-in-time 可得性证据；
5. 报告同起止、同执行、完整成本后的策略与 1× BTC buy-and-hold 绝对净终值；
6. 日常数据取得、异常处理与重演复杂度适合一个人维护。

任一核心门禁不闭合即停止，不创建 checkpoint、`study.py` 或行情缓存。

## 结论

`INSUFFICIENT_EVIDENCE`

媒体压力作为风险暴露调节因子有合理研究动机，论文也公开了部分 V9 参数。但公开成果不能形成唯一、
未受结果选择污染且可重演的策略：

- 策略论文只用自然语言描述 dual moving average、trend strength、strong-bull、nonlinear
  drawdown scaling、adaptive trailing、return exit 和 recent realised variance，没有给出这些量的
  窗口、阈值、状态优先级或完整方程；附录的 11 个参数不足以生成仓位。
- 作者唯一公开策略代码是 2026-04-06 仓库中的 `step17_trading_strategy.py`：它在全样本取 BMPI
  70% 分位，并测试 long/short、long/flat 和 cash-on-high 三个简单规则，不是 2026-04-26
  论文的 V9/SHARPE_MODE。仓库没有 V9 代码、提交、tag 或逐日结果。
- 信号论文、策略论文、Python core、pipeline step09/14 和网页计算器之间，BMPI 权重、校准参数、
  tone 符号、输入分量和 preset 均不一致；不能任选一个版本后继承论文结果。
- 信号论文明确用 2015–2026 全样本选择 60/40 权重、preset 和校准；策略论文又把
  2022-12–2026-01 称为测试期。该时期已参与信号构造与早期版本评价，且论文披露 V4、V7、V9、
  SHARPE_MODE、早期 full-sample calibration 和被移除的 Fama–MacBeth 版本，却没有事前版本
  记录或完整试验表。因此 expanding-window 数值计算不能消除方法选择的未来污染。
- 论文内同名 V4 在两张表的 return/Sharpe/MDD 分别为
  `694% / 1.865 / -25.7%` 与 `431% / 1.206 / -45.2%`；一处称使用相同交易成本，另一处明确
  主表不含成本。NO_TRAIL 的 `-84.9%` MDD 也与 ablation 中增加 trailing 后 MDD 不变相冲突。
- 公开 GDELT 日表不是论文声称的 3,800 日完整输入，balanced 最终文件和 raw-object manifest
  均缺失；下载器会把网络/解压/解析失败静默写成 `0/NaN` 并把日期视为完成，补缺脚本还只取每日
  96 个 15 分钟对象中的 24 个。网页计算器改用有 250 条上限的 live Doc API，不能重演论文 GKG
  计数。
- 主表的 `+943%` 对 `+398%` 明确不含交易成本；成本压力只给 `2×/3×`，没有基础费率、spread、
  slippage、venue、成交价、现金收益、杠杆融资和逐笔换手。因此没有可核查的成本后绝对净终值。

这些是查看 Halpha 市场收益前就成立的来源与设计失败，不能通过本地调参修复。

## 个人维护与可触达性

- 两份 SSRN PDF、作者 GitHub 和 GDELT 公共入口可触达，概念级资料为 `HIGH`。
- 一个可执行的 V9 规则、完整试验历史和策略代码为 `ABSENT`。
- 论文使用的完整 balanced GDELT 输入、逐对象校验和及 PIT 可得时间为 `ABSENT`。
- 未来每天抓取 96 个 GKG 对象、校验完整性、处理修订/迟到和维护词表属于中高持续运维；现有代码的
  静默降级会把数据故障变成交易信号，当前不适合个人无人值守运行。

## 重新开启条件

只有以下条件全部满足，才值得另开冻结问题：

1. 作者发布 V9/SHARPE_MODE 的不可变 commit/release、完整配置和从输入到逐日仓位的确定性重演；
2. 公开 V1–V9、所有模式、参数、指标和人工查看的完整选择历史，并提供未参与任何选择的发布后时间段；
3. 唯一解决 BMPI 60/40 与 25/20、tone 正反号、173/379/312 校准和 balanced preset 冲突；
4. 发布全部 GDELT raw object 路径、内容哈希、成功/失败账本、UTC cutoff、迟到/修订规则和信号实际
   可行动时间，缺对象必须停止而不是写零；
5. 冻结趋势/strong-bull/volatility/drawdown/trailing/time/return exit 的全部方程、窗口、阈值、
   级联顺序、仓位单位和 terminal 规则；
6. 冻结同一 venue 的下一可成交价、手续费、spread/slippage、杠杆融资、现金收益和流动性假设，
   报告成本后策略与 1× BTC buy-and-hold 的同起止绝对终值、换手和逐期净值；
7. 在上述内容冻结后，只在真正未触碰的时间区间做一次预注册评价。

本目录没有下载或计算 BTC 行情/收益，没有运行回测、参数搜索、Demo 或真实交易操作。
