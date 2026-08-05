# 来源与适用性

访问日期均为 2026-07-27。当前页面、费率、市场和地区可用性会变化。

| 来源 | 解决的问题 | 关键假设或范围 | 对本题的用途与未覆盖差异 |
|---|---|---|---|
| [Binance Academy：A Guide to Binance Wallet Prediction Markets](https://academy.binance.com/en/articles/a-guide-to-binance-wallet-prediction-markets) | Binance 到底提供什么 | 2026-04-17 更新；Binance 集成第三方 Predict.fun，是入口而非事件创建者或交易对手方 | 固定产品身份、YES/NO 支付、市场/限价单、可提前卖出、Gas 赞助和地区限制；不提供固定费率或完整地区清单 |
| [Predict Fees and Limits](https://docs.predict.fun/the-basics/predict-fees-and-limits.md) | 当前费用与最小单 | maker 0；taker 基础费率随价格折算为 0.018%–2%；最小 1 USDT | 给出成本公式；实际订单仍要以确认页和具体合约字段为准 |
| [Predict API](https://dev.predict.fun/) 与 [Get markets](https://dev.predict.fun/get-markets-25326905e0) | 是否有可重复采集接口 | 主网 API 需要 API key；REST API 仍为 beta；市场字段含费用、变体和结算提供者 | 支持以后构建历史面板；本次没有 API key，只抓公开服务端渲染页面 |
| [Understanding the Orderbook](https://dev.predict.fun/understanding-the-orderbook-685654m0) | YES/NO 订单簿怎样对应 | 订单簿以 YES 报价；NO 由反向和互补价格推导；精度必须一致 | 说明 headline chance 不是可执行价格；本次没有深度数据 |
| [How Resolution Works on Predict](https://docs.predict.fun/knowledge-base/how-resolution-works-on-predict.md) | 一般结算叙述 | 声称 2026-03 后新市场使用 UMA 乐观预言机、可质疑与升级投票 | 作为一般流程；与技术文档和当前 `resolutionProvider` 字段存在差异，不能覆盖具体合约 |
| [Technical Overview](https://docs.predict.fun/developers/technical-overview.md) | 实际架构与权限 | off-chain CLOB、on-chain 执行；简化 UMA-compatible oracle 含白名单 proposer、无 bond/dispute；另有 permissioned emergency resolution | 暴露一般营销说明不能替代合约级规则；当前部署/市场是否逐项采用某路径仍未知 |
| [Chainlink Price Markets](https://docs.predict.fun/developers/chainlink-price-markets.md) | 高频币价题怎样结算 | Chainlink Data Streams；无报告时存在暂停后的管理员紧急结算 | 支持将 5/15 分钟题视为数据源和执行题，而非普通事件调查题 |
| [Yields](https://docs.predict.fun/the-basics/yields.md) | 持仓收益从哪里来 | USDT 抵押品进入 Venus；收益率浮动；Predict 收取收益的 10%；流动性紧张可能延迟兑付 | 量化长周期资金占用的缓冲，但同时增加 Venus、流动性和管理权限风险 |
| [How to Earn Predict Points](https://docs.predict.fun/the-basics/how-to-earn-points.md) 与 [Maker Rebates](https://docs.predict.fun/knowledge-base/maker-rebates.md) | 量和价是否被激励影响 | 挂双边限价单、收窄点差、交易和持仓可获积分；UP/DOWN maker 可获 taker fee 的 25%，试行至 2026-09-16 | 说明累计成交量和挂单量不等于独立信息；需要历史成交、账户与奖励期控制 |
| [Predict Terms of Service](https://docs.predict.fun/terms-of-service.md) | 平台准入与责任 | 明列多个受限司法辖区、禁止 VPN 绕过；自托管与链上不可逆；BVI 法与仲裁 | 只说明平台条款，不构成用户所在地法律意见 |
| [中国证监会转载八部门 2026 年通知](https://www.csrc.gov.cn/csrc/c100028/c7614318/content.shtml) | 中国大陆相关硬边界 | 境内虚拟货币相关业务活动严格禁止；境外主体不得非法向境内主体提供服务；相关损失自行承担 | 若用户位于中国大陆，执行层是硬停止条件；公开只读研究不等于获准交易 |
| Wolfers & Zitzewitz, [Interpreting Prediction Market Prices as Probabilities](https://www.nber.org/papers/w12200) | 价格何时接近概率 | 在其模型与多数实证情形中接近平均信念，但不是无条件恒等 | 支持用概率语言，也要求保留风险偏好、财富和市场结构偏差 |
| Page & Clemen, [Do Prediction Markets Produce Well-Calibrated Probability Forecasts?](https://doi.org/10.1111/j.1468-0297.2012.02561.x) | 长周期和尾部是否可能偏 | 理论与实证指向离到期更远时更强的 favorite/longshot bias | 形成尾部与期限分桶假设；不能直接移植到当前 Predict.fun |
| Berg, Nelson & Rietz, [Prediction Market Accuracy in the Long Run](https://www.biz.uiowa.edu/faculty/trietz/papers/long%20run%20accuracy.pdf) | 政治市场与民调比较 | Iowa Electronic Markets、多个美国总统选举 | 政治市场是强基准而非容易击败的散户盘；不覆盖当前链上激励和国际题 |
| Mellers et al., [Psychological strategies for winning a geopolitical forecasting tournament](https://pubmed.ncbi.nlm.nih.gov/24659192/) | 深入调查怎样变成更好概率 | 预测锦标赛；概率训练、团队与统计/心理方法共同改进表现 | 支持基准率、分解、独立估计和持续更新；不证明可覆盖交易成本 |
| Portnaya, [Do Prediction Markets Match Option Prices?](https://arxiv.org/abs/2606.19517) | 币价阈值题的跨市场基准 | 三个与 Binance 期权可匹配的 Polymarket BTC 合约；287 个小时观测 | 报告约 6.3 个百分点平均价差和边际的成本后代理证据，支持对 Predict.fun 做独立复现；样本小且不是本场所 |

## 当前合约规则样本

本次在公开市场页人工核对了下列规则，均属于已暴露描述性证据：

- Fed 7 月决议：以 FOMC 官方声明和联邦基金目标区间上限为准；
- 上海日最高温：以 Wunderground 的浦东国际机场站为准，采用整摄氏度并规定修订截止；
- Anthropic 估值：以 Nasdaq Private Market 的 NPM Price 为主，上市后才转用公开市值口径；
- 美国参议院控制权：先看席位与副总统，仍歧义时延迟到多数党领袖确定；
- MLB：官方赛果优先，延期、取消、平局存在专门处理；
- LoL：指定 gol.gg；取消、弃权、队名歧义和 7 日延迟分别规定 50-50 或胜方；
- BTC 5 分钟 UP/DOWN：以 Chainlink 的 Binance top-of-book 中间价流为准，失败时存在管理员使用 Binance 1 秒 K 线的后备路径；
- ANSEM FDV：只认指定 pump.fun 币址、交易对和 1 分钟 high；
- 中国票房：只认猫眼年度榜单，缺失时才转官方或可信报道；
- “美国确认外星人”：官方声明优先，也允许“可信报道共识”，可重复性和客观性较弱。

这些例子用于说明“题目文本和结算源是合约本体”，不是对任何结果方向的判断。
