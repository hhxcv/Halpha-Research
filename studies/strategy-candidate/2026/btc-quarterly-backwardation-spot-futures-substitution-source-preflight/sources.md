# Sources

访问截止：2026-07-24。以下只记录本次预检实际采用的官方规则、原始研究和仓库内现有证据。动态页面只证明访问时状态；账户、地区和未来规则仍需在每次决策时重新核对。

## Binance 官方合约、结算与接口来源

| 来源 | 本次使用的事实 | 适用边界与缺口 |
|---|---|---|
| [USDⓈ-M Futures Common Definition](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/common-definition) | `CURRENT_QUARTER`、`NEXT_QUARTER` 等 `contractType`，以及 `TRADING`、`PRE_DELIVERING`、`DELIVERING`、`DELIVERED` 等状态是官方枚举。 | 定义当前 API 语义，不保存每个历史时点的完整规则版本。 |
| [USDⓈ-M Futures REST Market Data catalog](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data) | `exchangeInfo` 提供 symbol、pair、contractType、deliveryDate、status、marginAsset 和过滤器；`premiumIndex` 提供 mark/index/estimatedSettlePrice；`delivery-price` 提供交割价历史；公开 basis 接口只返回最近 30 天。 | 本轮只读文档，未调用 basis、premium、delivery-price、kline、trade 或 order-book 历史。`estimatedSettlePrice` 也不是可执行现货回补保证。 |
| [当前 USDⓈ-M `exchangeInfo`](https://fapi.binance.com/fapi/v1/exchangeInfo) | 2026-07-24 只读元数据中过滤得到 `BTCUSDT_260925`：`pair=BTCUSDT`、`contractType=CURRENT_QUARTER`、`status=TRADING`、`deliveryDate=2026-09-25 08:00 UTC`、`marginAsset=USDT`、数量步长 `0.001 BTC`、当前单笔市价数量上限 `1 BTC`。同时存在的 `BTCUSDT_261225` 是 `NEXT_QUARTER`，不属于规则候选。 | 动态快照会变化；没有读取任何价格。每次决策必须重新解析，不能把本次值永久写死为合约规范。 |
| [当前 Spot `exchangeInfo`：BTCUSDT](https://api.binance.com/api/v3/exchangeInfo?symbol=BTCUSDT) | 2026-07-24 当前现货状态为交易中，数量步长 `0.00001 BTC`。与季度合约的共同精度要求替代数量按 `0.001 BTC` 对齐。 | 动态快照会变化；没有读取任何价格或成交。 |
| [Binance Futures Clearing Procedures](https://bin.bnbstatic.com/static/cms/cg08ou2ak0tn7mcplvfg/file/53197b612332da02c20b5b7d19b81ff53ee5f4938c6330c72a30a1ca4f91049f.pdf) | 交割合约按季度末月最后一个星期五 12:00 UTC+4（08:00 UTC）现金结算；实际处理可稍晚数秒。结算价格为交割前 30 分钟内价格指数逐秒值的算术平均。最后 10 分钟不能新开仓。极端指数操纵或市场情形可延期结算。USD-M 为线性现金 P&L；交割结算费按适用 taker fee。文档还规定标记价格、指数异常处理、清算和 ADL 机制。 | 官方法律/清算文件的实体、地区和账户适用性必须结合用户服务实体及当时条款确认；不能假定一份当前 PDF 覆盖所有历史或未来版本。文件没有保证交割指数等于结算后的 Binance 现货可执行卖盘，也没有给差额下界。 |
| [What Are USDⓈ-Margined Futures and COIN-Margined Futures?](https://www.binance.com/en/support/faq/detail/85eac2bba0b342819122dc9bd4745e9b) | USD-M 合约以 USDT/USDC 等资产计价和结算，提供 perpetual 与 quarterly，线性合约单位以基础资产表示，并支持 isolated/cross 等保证金方式。页面提示具体条款、规则和规格优先。 | 教育性 FAQ 不能代替用户所属实体的法律条款或实时合约规格。 |
| [How to Calculate Futures Trading Fees](https://www.binance.com/en/support/faq/detail/360033544231) | 线性 USD-M 手续费按合约数量、执行价格和用户费率计算；费率受 VIP、maker/taker 和折扣影响，并可变化。 | 页面示例不是本账户的费率承诺。精确当前值需签名 USER_DATA；未来交割与回补时的费率金额不能在入场时由该页面封顶。 |
| [USDⓈ-M Futures REST Account catalog](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/account) | 签名接口分别提供账户余额/保证金、仓位、用户杠杆与维持保证金档位、用户佣金率、订单、成交和账户流水。维持保证金和佣金具有用户特异性。 | 公开市场档案不能替代 USER_DATA。当前 API 响应也不能自动重建历史账户模式、隔离保证金变动、实际费用或当时风险档位。 |
| [Binance Public Data repository](https://github.com/binance/binance-public-data) | Binance 公布 Spot 和 USD-M 的日/月档案、校验文件及更新记录；期货 kline 对应官方市场接口。归档文件可能修订。 | 本轮没有下载或读取任何档案。公开档案不完整保存用户费率、账户状态、保证金划转、风险档位、历史规则版本，亦不提供某一用户在结算后回补 `q` BTC 的实际可执行结果。 |

### 结算—回补缺口

官方清算规则给出的是 `I_T`：交割前 30 分钟、多来源价格指数的时间平均。研究需要的是 `S_T_buy`：结算完成后、具体数量在 Binance BTCUSDT 现货卖盘上的实际成交价。两者的差异同时包含：

- 指数成分与单一 Binance 现货市场的 venue 差异；
- 30 分钟时间平均与结算后瞬时执行的时间差；
- 指数中间价语义与可执行 ask、数量深度和滑点的差异；
- 交割延期、指数异常处理、规则或账户可用性变化。

这是从官方定义推导出的适用性判断，不是某个历史样本的结果。没有官方来源为 `I_T - S_T_buy` 给出有限下界。

## 收敛理论与原始经验研究

| 来源 | 支持或反证 | 不能外推的部分 |
|---|---|---|
| [CFTC Glossary — convergence / basis](https://www.cftc.gov/LearnAndProtect/AdvisoriesAndArticles/CFTCGlossary/index.htm) | 官方术语把 convergence 定义为现金价和期货价在到期临近时趋近，把 basis 定义为两者差额。 | “趋近”不是某个执行价格相等的契约保证，也不覆盖 Binance 的现金结算后现货回补。 |
| [CME — The Importance of FX Futures Pricing and Basis](https://www.cmegroup.com/education/courses/introduction-to-fx/importance-of-fx-futures-pricing-and-basis) | 说明 cost-of-carry 与期货向现货收敛的基本逻辑，收敛方向不取决于初始 basis 正负。 | FX 市场和 CME 合约不是 Binance BTCUSDT USD-M 的直接执行证据。 |
| [CME OpenMarkets — Spot ETFs Give Rise to Crypto Basis Trading](https://www.cmegroup.com/openmarkets/equity-index/2025/Spot-ETFs-Give-Rise-to-Crypto-Basis-Trading.html) | 明确描述正基差的 long spot/short future，以及负基差时反向为 sell spot/buy future；并指出现货 ETF NAV 与期货使用相同 CME CF 参考率有助于可靠收敛。 | 文中例子是假设性的且未计交易成本。由“相同参考率有助于收敛”反推本题的缺口是本研究推论：Binance 交割指数与稍后现货可执行 ask 并非同一基准。 |
| [BIS Working Paper No. 1087 — Crypto carry](https://www.bis.org/publ/work1087.htm)（2023，2025 修订） | 原始研究显示 crypto basis 大且易变，市场分割、趋势需求和套利资本稀缺重要；保证金摩擦、缺少 cross-margin 和期货腿大幅波动可在收敛前触发流动性压力或强平。 | 机制证据不能给 Binance 当前账户的清算保证，也不能证明本替代规则有正终值。 |
| [Lee, El Meslmani & Switzer — Pricing Efficiency and Arbitrage in Bitcoin Spot and Futures Markets](https://www.sciencedirect.com/science/article/pii/S0275531919309808), *Research in International Business and Finance* 53 (2020), DOI `10.1016/j.ribaf.2020.101200` | 使用 2018-01 至 2019-03 的 CME/CBOE 与现货数据；发现长期联系同时存在持续偏离，市场摩擦与异常事件会扩大 no-arbitrage 区间。 | venue、时期、合约和结算基准都不同；不能作为 Binance USD-M 的收益或可执行性证据。 |
| [Fassas et al. — Price discovery in bitcoin futures](https://www.sciencedirect.com/science/article/pii/S0275531919305628), *Research in International Business and Finance* 52 (2020), DOI `10.1016/j.ribaf.2019.101116` | 原始经验研究发现其样本中期货在信息吸收上更重要，现货与期货存在强双向日内波动传导。 | 不能推出结算时单一 spot venue 与指数相等。 |
| [Baur & Dimpfl — Price Discovery in Bitcoin Spot or Futures?](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3171464), *Journal of Futures Markets* 39(7) (2019), DOI `10.1002/fut.22004` | 作者稿在其样本中得到现货领先期货的相反结论，提示 venue、交易时段和样本选择会改变 price-discovery 判断。 | 同样不是 Binance USD-M 交割或终值增量证据。与 Fassas et al. 的差异是重要反证，不应挑选单一论文替代本地验证。 |

最强理论支持是：负 basis 的反向 carry 方向有标准经济含义，到期机制通常推动期现关系收敛。最强反证是：经验研究记录了显著摩擦和 venue 依赖，而 Binance 官方规则把本题的终点拆成现金指数结算与稍后现货执行；“通常收敛”不足以支持严格的绝对终值锁定。

## 仓库内现有证据

| 文件 | 本次采用内容 | 边界 |
|---|---|---|
| [`btcusdt-quarterly-basis-cash-carry/README.md`](../btcusdt-quarterly-basis-cash-carry/README.md) 与 [`result.md`](../btcusdt-quarterly-basis-cash-carry/result.md) | 固定开发名单共 12 个季度合约；官方档案使其中 11 个具备完整观察窗。相反方向的正基差规则只在 2 个合约入场，且都在 2021 年。 | 没有打开或读取该研究的历史价格输入；只引用它已报告的范围、来源缺口和计数。正基差触发不是负基差触发证据。 |
| [`btc-negative-funding-spot-perp-substitution-overlay/README.md`](../btc-negative-funding-spot-perp-substitution-overlay/README.md) 与 [`result.md`](../btc-negative-funding-spot-perp-substitution-overlay/result.md) | 已有同类 1x 现货—衍生品替代 carry 的问题定义、成本和终值比较边界。 | 该研究没有形成可移植的经济结果；funding 时钟与季度到期不同。 |
| [`btc-negative-funding-spot-perp-substitution-overlay-transport-v2/README.md`](../btc-negative-funding-spot-perp-substitution-overlay-transport-v2/README.md) | 进一步确认该重试仍停留在结果打开前，来源或传输缺口不能被误写为经济结果。 | 不是独立机制或本问题的有效样本；本轮没有读取其代码、checkpoint 或预结果文件。 |

## 来源可触达性

| 证据层 | 可触达情况 | 本次含义 |
|---|---:|---|
| 当前当季合约身份 | 1/1 可识别 | `BTCUSDT_260925` 是当前唯一映射；没有读取价格。 |
| 现有季度研究的公开市场观察窗 | 11/12 | 这是相反方向现有研究已报告的官方档案覆盖，不是本题的贴水信号样本。 |
| 本题历史贴水触发 | 未测量 | 本轮读取 0 条历史或当前价格观察，不得推断触发率。 |
| 仅靠公开来源完成继承 12 合约的端到端实际账户审计 | 0/12 | 缺少用户订单/成交/费率/保证金/风险档位/资金划转，以及实际结算后数量深度与回补证据。这个比率描述来源合同，不描述市场机会。 |
| 当前映射通过“入场时可证明正终值”门槛 | 0/1 | 原因是官方来源没有提供结算—回补差额下界和全部未来成本上界，不是观察到价格不利。 |

## 本轮明确未读取的来源

- 未调用 Binance kline、aggTrades、trades、depth、basis、premiumIndex 或 delivery-price 历史。
- 未读取或下载 `binance-public-data` 的任何 ZIP、CSV、校验文件或行情缓存。
- 未读取用户账户、订单、成交、income、资金划转或费用历史。
- 未读取现有研究的价格数据、checkpoint、缓存或运行输出；只读取其 README/source/result 层的已报告边界。
- 未使用二手行情文章、论坛、聚合数据或搜索摘要支撑关键规则。
