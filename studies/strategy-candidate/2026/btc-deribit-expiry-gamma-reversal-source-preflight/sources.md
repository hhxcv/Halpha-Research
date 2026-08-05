# 一手来源预审

访问日期：`2026-07-23`

## 1. 最终发表论文

### Finance Research Letters

- 论文：[Bitcoin option expiration, gamma exposure, and intraday price reversals](https://www.sciencedirect.com/science/article/pii/S1544612326008688)
- DOI：[10.1016/j.frl.2026.110340](https://doi.org/10.1016/j.frl.2026.110340)
- 来源角色：最终发表版本的出版社页面。

本次可核验的摘要和 Highlights 表明：

- Bitcoin 现货日内收益在 Deribit 期权到期附近出现反转；
- 效应集中于平值期权未平仓量较高的日期，在累计 gamma exposure 为负时最强；
- Deribit 永续合约和结算指数所含现货交易所的交易活动同时上升；
- 结果与期权做市商对净空头暴露进行 delta 对冲所产生的正反馈交易压力一致；
- 论文估计期权卖方与持有者之间每年约有 5,000 万美元财富转移；
- 出版社页面的数据可得性声明为数据可按请求提供。

本次访问环境未能稳定取得出版社正文或 PDF。因此，本预审只能确认上述页面内容，不能据此断言论文正文自身没有更详细的方法。当前可核验内容没有提供完整的入场与退出时间、ATM 定义、高 OI 阈值、累计 GEX 公式及符号规则、样本边界、成交语义或成本后策略幅度。

## 2. 作者早期材料

### 官方会议摘要

- 会议页：[7th Conference on Derivatives](https://www.fernuni-hagen.de/derivatives-conference/conference2024)
- 官方会议论文集：[Book of Abstracts](https://www.fernuni-hagen.de/bwlbuf/docs/boa_derivatives_conference.pdf)
- 题名：*Bitcoin return predictability on option expiration days*
- 作者：Robert Gaudiosi、Dustin Weiss、Z. Ivy Zhou
- 来源角色：作者提供的早期会议摘要，不是最终发表论文。

会议摘要称，到期前净卖出看涨期权并伴随 Bitcoin 现货价格下降，可以预测后续现货收益；基于该可预测性的简单策略 Sharpe ratio 为 2–3；解释最符合期权做市商 delta 对冲。

摘要没有给出“到期前”“后续”、净卖出聚合、过滤阈值、成交时点和成本模型的完整定义，也没有说明 Sharpe 是毛收益还是扣除费用、点差、滑点、冲击和资金费后的结果。该内容只能作为相关早期研究线索，不能补充或覆盖最终论文规格。

### SSRN 工作论文

- 页面：[0DTE Gambits: Delta Hedging and Endogenous Market Manipulation at Bitcoin Options Expiry](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5012508)
- DOI：[10.2139/ssrn.5012508](https://doi.org/10.2139/ssrn.5012508)
- 来源角色：作者上传的工作论文记录。

本次访问只核验到元数据，未取得可审查全文，因而没有从该来源补写任何公式、样本、策略或成本结论。

## 3. Deribit 官方能力

### 到期与结算语义

- [Contract Introduction Policy](https://support.deribit.com/hc/en-us/articles/25944688876957-Contract-Introduction-Policy)：当前规则下，日度、周度、月度和季度期权的到期安排均以 08:00 UTC 为核心。
- [Settlement](https://support.deribit.com/hc/en-us/articles/29734325712413-Settlement)：当前交割价采用相关 Deribit 指数在 07:30–08:00 UTC 的 30 分钟 TWAP；文档还描述了当前到期前 30 分钟的 delta 衰减处理。
- [Inverse Options](https://support.deribit.com/hc/en-us/articles/31424939096093-Inverse-Options)：说明反向期权的欧式、现金结算和当前交割语义。

这些是当前官方规则。没有额外版本证据时，不应假设整个论文样本期始终采用完全相同的结算或 delta 处理。

### 当前链状态与历史能力

- [Options Data Collection Best Practices](https://docs.deribit.com/articles/options-data-collection-best-practices)：说明当前 ticker、全币种 book summary，以及历史成交、DVOL 和交割价等采集路径。
- [Ticker subscription](https://docs.deribit.com/subscriptions/upcoming/market-data/tickerinstrument_nameinterval)：当前期权 ticker 可含 bid/ask/mark IV、Greeks、underlying price 和 OI。
- [Get book summary by currency](https://docs.deribit.com/api-reference/market-data/public-get_book_summary_by_currency)：提供当前全链摘要，包括 OI、mark price 等字段。
- [Deribit Institutional Setup Guide](https://statics.deribit.com/files/DeribitInstitutionalSetupGuide.pdf)：说明 `history.deribit.com` 可查询自 2016 年以来的历史成交和合约信息。
- [Get last trades by currency and time](https://docs.deribit.com/api-reference/market-data/public-get_last_trades_by_currency_and_time)：成交记录可含时间、合约、taker 方向、价格、mark price、成交 IV、index price 和数量。
- [Get delivery prices](https://docs.deribit.com/api-reference/market-data/public-get_delivery_prices)：提供历史交割价。

官方资料支持获取历史成交、合约定义与交割价，也支持从现在开始采集当前完整链快照。本次找到的官方能力没有给出历史逐时点完整期权链 OI、mark IV 和 Greeks 快照的免费回填端点。成交 IV 只存在于实际发生的成交，不能补出无成交行权价的同时点链状态和 OI。

### OI 与 gamma 符号

- [Get order book](https://docs.deribit.com/api-reference/market-data/public-get_order_book)：`open_interest` 定义为未结算合约总量。

公开 OI 是合约总量，不携带做市商或客户身份，也不表示参与者净多或净空仓位。API 提供的单合约 gamma 与 OI 本身不足以直接识别“做市商累计 gamma 为负”。复原论文的累计 GEX 至少需要论文公式、仓位方向或参与者归属假设、计算时点，以及与其一致的历史输入。

### 费用

- [Fees](https://support.deribit.com/hc/en-us/articles/25944746248989-Fees)：提供访问日可见的当前费用与已公告调整。

当前费用页面不能自动代表历史事件时点的费率，也没有覆盖全部点差、滑点、冲击、资金费和成交失败条件。

## 4. 来源缺口

当前一手材料未共同提供：

- 可直接实现的完整策略公式和事件时间窗；
- ATM、较高 OI 和累计负 GEX 的固定定义与阈值；
- 论文样本边界、搜索范围及已尝试变体；
- 可重取的历史逐期限全链 OI、IV、Greeks 数据身份；
- 做市商净 gamma 的可观察字段或经作者说明的符号构造；
- 同一策略口径下的毛收益、费用、点差、滑点、冲击、资金费和成本后幅度。
