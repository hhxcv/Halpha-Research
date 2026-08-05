# Sources

访问截止：2026-07-24。关键结论优先使用作者冻结复现包、交易场所官方规则和美国政府/联储
利率来源。搜索摘要只用于定位，不作为策略数值证据。

## 作者论文与冻结包

| 来源 | 本次使用 | 边界 |
|---|---|---|
| [Zenodo record 20938723](https://zenodo.org/records/20938723) | 冻结 ZIP、创建时间、文件字节与 MD5；包内 manuscript、29 个脚本、加工数据和冻结输出。 | 没有 version、Git commit、逐请求原始响应或 source manifest。 |
| [Zenodo API record 20938723](https://zenodo.org/api/records/20938723) | `created=2026-06-26`、文件 `projectresearch_replication_v1.0.zip`、`size=7972454`、`md5:349a2ffd5922859338a3ba59fbcb40df`。 | 动态 API 只描述该 deposit；不绑定稍后 SSRN 稿。 |
| [SSRN 6993978](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6993978) | 论文题名、作者、2026-07-17 发布的 11 页稿及中心主张。 | 稿件没有声明 Zenodo ZIP 哈希或 Git commit。 |
| 包内 `program.md` | 证明工作计划针对 ETH 单场所 carry，并包含 holdout 选 champion 的表述。 | 不是跨场所 BTC 问题的事前注册。 |
| 包内 `analysis/cross_venue.py` 与冻结输出 | BTC HL–Binance funding-rate 差、日占比、HAC t 和五段结果。 | 五段不是真正 walk-forward；脚本只以 rate 为收益。 |
| 包内 `analysis/realistic_cross_venue.py` 与冻结输出 | 作者所谓 basis、资本、费用敏感性和 BTC `NET` 输出。 | premium 比率日差不是真实双腿 price P&L；主表没有费用。 |
| 包内 `analysis/cross_venue_bybit.py` 与冻结输出 | 第二个 CEX 的 funding-rate 差和同类输出。 | HL 与 Bybit premium 频率、定义不同；没有真实两腿账本。 |
| 包内 `analysis/finance_stats_gen.py`、`finance_stats.json` | 短债均值、四资产逐年 spread 和作者自己对 Sharpe>4 的 plausibility 警告。 | alpha、DSR、八资产 carry 与逐年四资产数值不属于 BTC 跨场所策略。 |

本次下载 ZIP 的 SHA-256 是：

```text
3f1a7d0b693a2bae2179e4facfa39a3b09890eee52fe04e833dff6c7f1c8d46b
```

本地 MD5 与 Zenodo metadata 完全一致。

## Hyperliquid 官方规则

| 来源 | 支持的事实 | 执行缺口 |
|---|---|---|
| [Funding](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/funding) | BTC funding 每小时支付；`funding payment = position_size × oracle_price × funding_rate`；premium 由 impact bid/ask 相对 oracle 计算并在小时内采样。 | funding-rate 历史本身不能替代 oracle、实际头寸与账户 payment。 |
| [Contract specifications](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/contract-specifications) | 永续合约没有到期；合约、quote 与 collateral 语义必须按当前规格读取。 | 规格会变化；当前文档不完整保存历史版本。 |
| [Margining](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/margining) | 初始保证金为 position value/leverage；cross/isolated 语义不同；未实现 P&L 与可转移保证金受约束。 | 不能用简单 `1/L` 单日价格阈值重建账户风险。 |
| [Margin tiers](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/margin-tiers) | 维护保证金率与档位相关。 | 精确档位需要当时仓位价值与规则。 |
| [Liquidations](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/liquidations) | 清算使用 mark price、账户权益和维护保证金；资金费与其他仓位会改变清算价；可能部分/后备清算。 | 作者的 daily open-to-high 代理遗漏这些状态。 |
| [Robust price indices](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/robust-price-indices) | mark price 用于保证金、清算、未实现 P&L 和触发。 | funding premium 不是策略的实际 mark 或 fill。 |
| [Fees](https://hyperliquid.gitbook.io/hyperliquid-docs/trading/fees) | 当前基础 perp taker 费 0.045%；费率依 14 日成交量、staking 和账户状态变化。 | 作者固定 12bp round-trip 没有账户绑定。 |
| [Historical data](https://hyperliquid.gitbook.io/hyperliquid-docs/historical-data) | requester-pays S3 提供按月归档，可能包含 L2 与 asset context；官方提示目录可能缺失。 | 需要独立身份、覆盖与修订预检；也不含特定账户成交/保证金。 |
| [Risks](https://hyperliquid.gitbook.io/hyperliquid-docs/risks) | L1、oracle、流动性和其他协议风险不能由历史 Sharpe消除。 | 官方风险说明不提供概率或损失上界。 |
| [Bridge](https://hyperliquid.gitbook.io/hyperliquid-docs/hypercore/bridge) | collateral 转入/转出有桥、验证和处理流程，不是跨场所即时净额保证金。 | 历史 API 数据不能证明压力时可及时补保证金。 |

## Binance 官方规则与接口

| 来源 | 支持的事实 | 执行缺口 |
|---|---|---|
| [USD-M Funding Rate History](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History) | 公共接口提供 symbol、fundingTime、fundingRate 和 markPrice 字段。 | 公共 rate/mark 不等于某账户实际 payment、数量和余额。 |
| [Premium Index Kline Data](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Premium-Index-Kline-Data) | premium-index kline 是指数时间序列。 | 不是实际 perp fill，也不能与 HL funding premium 直接当成同一价格。 |
| [Mark Price](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Mark-Price) | mark、index、funding 与结算时间具有官方字段。 | 当前接口不自动冻结历史账户语义。 |
| [Notional and Leverage Brackets](https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Notional-and-Leverage-Brackets) | 账户风险档位和维持保证金具有用户/名义依赖。 | 签名 USER_DATA 才能恢复具体账户；作者包没有。 |
| [User Commission Rate](https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/User-Commission-Rate) | maker/taker 费用具有用户特异性。 | 公共研究不能假定具体费率。 |
| [Funding Fees glossary](https://academy.binance.com/en/glossary/funding-fees) | 正 funding 时 long 向 short 支付；价值依赖 position value。 | 教育材料不是账户结算记录。 |

本预检固定 Binance，不因作者 Bybit 结果更好或更差而选择 venue。Bybit 只用于验证描述性方向曾在
第二个 CEX 出现，不进入规则。

## 现金机会成本

| 来源 | 使用 | 边界 |
|---|---|---|
| [FRED DGS3MO](https://fred.stlouisfed.org/series/DGS3MO) | 3 个月美国国库券/国债常数期限收益率；作者包内缓存用于同样本机会成本。 | 不是每个账户可直接获得的净现金收益，但比把抵押资本机会成本设为零更保守、透明。 |
| [U.S. Treasury daily rates](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/) | 2026 年 7 月官方短端收益约 3.6%–3.7%，与 FRED 当前量级一致。 | 动态利率会变化；未来决策必须重取。 |

## 可触达性解释

`26,603/26,603` 只表示作者加工 CSV 中 funding-rate 行存在；不表示端到端策略证据完整。
核心可触达率是：

```text
可形成同步双腿真实账本的历史 funding event / 声称使用的历史 funding event
```

当前为 `0 / 未证明总数`，因为包没有完整 HL oracle/mark、实际双腿 fill、账户 funding payment、
费用、保证金和调拨记录。HL CSV 的 `price` 只有 5,000/26,603 行非空，且包内 `prepare.py`
本身不会生成该额外列，来源链也未说明。

## 明确未采用的证据

- 未把 GitHub 404 仓库补写成一个猜测 commit；
- 未用搜索摘要代替论文或官方规则；
- 未把 ETH、SOL、DOGE 或四资产等权结果当成 BTC 样本；
- 未把单场所 DSR、factor alpha 或风险调整收益移植到跨场所 BTC；
- 未读取 Halpha 账户、订单或产品数据；
- 未下载 Hyperliquid requester-pays 历史归档或新的 Binance 行情；
- 未用当前盘口、预测 funding 或单次场所报价创建交易信号。
