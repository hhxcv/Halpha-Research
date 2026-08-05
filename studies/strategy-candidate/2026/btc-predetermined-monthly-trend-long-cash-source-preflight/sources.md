# 来源审计

访问日期统一为 `2026-07-24`。外部证据只使用出版方、作者、大学机构库或 Binance 官方资料；没有用聚合博客或二手策略摘要代替原始来源。

## 原始规则来源

| 来源 | 可核对事实 | 对本预检的适用性与缺口 |
|---|---|---|
| Mebane T. Faber, *A Quantitative Approach to Tactical Asset Allocation*, [Journal of Wealth Management 期刊页](https://www.pm-research.com/content/iijwealthmgmt/9/4/69), Spring 2007, 9(4):69–79, DOI `10.3905/jwm.2007.674809` | 确认正式发表题名、期刊、卷期、页码和 DOI | 正式发表晚于 2006 working paper，但仍早于 Bitcoin genesis；期刊页不足以冻结所有实现细节 |
| Faber, [作者托管论文/更新版 PDF](https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf), header 记载 May 2006 working paper、Spring 2007 journal publication，并含 2009/2013 更新 | 规则为月价格高于包含当月的 10 个月 SMA 时买入、低于时转现金；每月最后一天更新；原文按信号日收盘成交；现金为 90-day T-bills；核心回报未计税、佣金和滑点。作者还展示 3–12 个月稳定性并报告传统资产的后发表更新 | 这是唯一最终机制来源。10M 是代表性选择而非由定理唯一推出；同收盘成交在观察完整月收盘后不可实施，必须明确改为 next-month actionable 1m。传统资产更新是作者报告、风险控制导向，不能证明 BTC 绝对跑赢 B&H |
| Tobias J. Moskowitz, Yao Hua Ooi, Lasse Heje Pedersen, *Time Series Momentum*, [作者 PDF](https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf), Journal of Financial Economics 104 (2012), DOI `10.1016/j.jfineco.2011.11.003` | 典型构造按过去 12 个月超额收益符号决定下一月 long/short，以逆波动率缩放并跨 58 个期货合约组合；论文报告的是组合层面的 time-series momentum | 只作对照并明确排除：2012 年晚于 BTC 诞生，且 long/short futures、波动率缩放与 1x spot long/cash 不同。把它纳入会造成第二机制和额外裁量 |

## BTC 技术规则与选择偏差证据

| 来源 | 主要发现 | 与本问题的关系 |
|---|---|---|
| Detzel, Liu, Strauss, Zhou, *Learning and Predictability via Technical Analysis: Evidence from Bitcoin and Stocks with Hard-to-Value Fundamentals*, [作者 PDF](https://apps.olin.wustl.edu/faculty/liuh/Papers/Bitcoin_Predictability.pdf), Financial Management (2021), DOI [`10.1111/fima.12310`](https://doi.org/10.1111/fima.12310) | 研究 BTC 的日频价格/移动平均比率，使用 1、2、4、10、20 周尺度；报告 alpha、Sharpe/效用和单边 break-even cost | 是 BTC 趋势可预测性的正向证据，但不是 Faber 10 个自然月、不是本次 next-month 1m 实现，主要终点也是 alpha/风险调整而非严格绝对 B&H 终值 |
| Robert Hudson, Andrew Urquhart, *Technical Trading and Cryptocurrencies*, [University of Birmingham 机构页](https://research.birmingham.ac.uk/en/publications/technical-trading-and-cryptocurrencies/), [出版方全文页](https://link.springer.com/article/10.1007/s10479-019-03357-1), Annals of Operations Research (2021), DOI `10.1007/s10479-019-03357-1` | 对约 14,919 条技术规则作多重检验；样本内有正向和风险调整结果，但年化收益超过 B&H 的比例很小，且 BTC 样本外没有可预测性证据 | 是强反证和选择偏差警告：大量规则里出现好看结果不等于一条预定规则能绝对超过 BTC B&H |
| Pierre Deprez, Michael Frömmel, *Are simple technical trading rules profitable in bitcoin markets?*, [Ghent University 机构记录](https://biblio.ugent.be/publication/01HY3C3S169G1N6QNYR55NZMFB), [accepted manuscript](https://backoffice.biblio.ugent.be/download/01HY3C3S169G1N6QNYR55NZMFB/01HY60XZGZYHNQ6188MSVJT0SG), International Review of Economics & Finance (2024), DOI `10.1016/j.iref.2024.05.003` | 检验 6 类、75,360 条日内和日频规则，使用 false-discovery-rate 选择并考察现实成本和样本外表现；结论更偏向风险收益维度 | 表明 BTC 技术规则证据高度依赖大规模搜索、校正、成本和风险调整口径；不是固定 Faber 10M 的直接复制，也不能替代绝对终值门 |
| R. David McLean, Jeffrey Pontiff, *Does Academic Research Destroy Stock Return Predictability?*, [出版方页](https://onlinelibrary.wiley.com/doi/10.1111/jofi.12365), Journal of Finance (2016), DOI `10.1111/jofi.12365` | 对股票横截面预测变量比较原样本、样本外和发表后回报，发现样本外及发表后衰减 | 只作为一般发表与选择衰减证据；它不是 BTC 或趋势规则的直接检验，不应用其数值幅度替代本策略证据 |

### 证据解释约束

1. Faber 规则的“BTC 前发表”只证明规则没有从 BTC 价格历史中直接估计；它不证明今天的候选选择未受 BTC 历史和已知研究结果影响。
2. 作者在传统资产上的 2006–2012 更新是后发表观察，但不是独立 BTC 复制。
3. BTC 文献里的 Sharpe、alpha、效用或回撤改善不等于绝对终值超过同起止点的 1x BTC buy-and-hold。
4. 多规则搜索研究可以约束先验，但不能把其中最佳规则或参数移植到本候选；本预检禁止搜索。

## Binance 官方价格、时间和执行约束

| 官方来源 | 可核对事实 | 本研究的固定用法 |
|---|---|---|
| Binance, [`binance-public-data`](https://github.com/binance/binance-public-data) | 官方 public-data 档案按日/月发布 spot klines，提供压缩文件和 checksum；支持 `1m` 与月频 `1mo`；档案可能在 changelog 中修订；自 2025-01-01 起时间戳单位存在微秒变化 | 后续只把 spot `BTCUSDT` 的官方月频文件作为信号原始快照、官方 `1m` 文件作为执行代理。保存原始字节、官方 checksum、本地 SHA-256、URL、获取时间和时间戳单位 |
| Binance Spot API, [`GET /api/v3/klines` 文档](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data) | kline 由 open time 唯一标识，支持 `1m` 和 `1M`；默认以 UTC 解释时间 | 只用于核对字段、时间语义和档案覆盖；不能在看到结果后用 API 值填补档案缺口 |
| Binance Spot API, [Commission FAQ](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/commission_faq.md) | 实际佣金可能包含 standard、tax 和 special components；账户当前费率需经认证账户端点或 test order 查询；文档示例是虚构示例 | 公开价格档案无法证明某账户历史实际费率。因此 base/stress 成本是研究假设，不得称为官方实收；真实执行前需另查当时账户 |
| Binance Spot API, [Filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md) | `LOT_SIZE`、`MIN_NOTIONAL`/`NOTIONAL` 等过滤器约束实际订单 | 单位财富研究只验证经济序列，不证明任意账户规模可下单；若未来进入产品验证，必须另做当时 `exchangeInfo` 和账户级可执行性检查 |

### point-in-time 与可重放结论

Binance 官方档案是第一方可审计来源，但官方允许后续替换文件，事后下载的文件不是天然的 point-in-time 快照。后续研究只能声称“对获取日保存的官方快照可重放”，不能声称持有每个历史日当时看到的不可修订数据。若不保存原始文件和哈希，来源审计不通过。

## 仓库内同族证据

这些不是外部来源，而是判断增量价值时必须合并的 Halpha 已有证据：

| 仓库研究 | 当前结论 | 对本候选的约束 |
|---|---|---|
| `research/studies/strategy-candidate/2026/btcusdt-daily-donchian-ensemble` | `INSUFFICIENT_EVIDENCE`；开发期候选未满足相对基准/DSR，较好变体的价值主要来自较浅回撤而非超过连续多头 | 本候选属于同一 BTC 价格趋势 long/低风险状态家族；不能当成独立 alpha |
| `research/studies/legacy/2026/btcusdt-spot-multihorizon-long-cash` | `DOES_NOT_SUPPORT`；完整新鲜确认窗口中 60/90/180 日版本均为负 | 这是更接近的 spot 月度 long/cash 反证；10M 的来源与慢速不同只足以支持一次有界复现，不足以重新开放参数族 |
| `research/studies/strategy-candidate/2026/ethusdt-daily-sma200-long-cash` | `INSUFFICIENT_EVIDENCE`；风险降低没有稳定转化为绝对终值优势 | 进一步要求把风险调整指标和本次绝对 BTC B&H 主门分开 |

## 未获取、未宣称

- 未获取任何 BTCUSDT 月线、分钟线、成交、订单簿或账户佣金数据。
- 未核对官方档案中 BTCUSDT 的首个可用月，也未推断实际 warmup 起点。
- 未计算任何收益、回撤、换手、显著性或交易次数。
- 未把论文中的资产配置绩效、BTC 技术规则绩效或作者更新数值当成本候选结果。
