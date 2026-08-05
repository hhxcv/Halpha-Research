# 来源与适用性

访问日期均为 2026-07-23。只采用原始论文、作者公开材料、交易场所或数据供应方官方文档；没有用二手文章支撑关键判断。

## 直接策略证据

### Lucic 与 Sepp：反向期权定价、对冲和系统策略回测

- 期刊论文：Vladimir Lucic and Artur Sepp, *Valuation and hedging of cryptocurrency inverse options*, *Quantitative Finance* 24(7), 851–869，在线发表于 2024-07-12。  
  <https://doi.org/10.1080/14697688.2024.2364804>
- 作者全文：  
  <https://www.researchgate.net/publication/375724301_Valuation_and_hedging_of_cryptocurrency_inverse_options>
- SSRN：  
  <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4606748>
- 作者代码库：  
  <https://github.com/ArturSepp/StochVolModels>

解决的问题：

- 推导 Deribit 反向期权的权利金调整 Delta；
- 用 BTC/ETH Deribit 全期权合约小时数据，比较未对冲卖期权和多类动态 Delta 对冲策略；
- 样本为 2019-04-01 至 2024-05-06，数据由 Tardis 提供。

适用于本预审的事实：

- 周度 ATM short call 加 BTC-PERP 小时对冲，是论文中腿数最少、报告风险调整表现最强的直接候选之一；
- 论文明确给出费用、资金费、roll、对冲频率与 coin/USD accounting；
- 未对冲 call overwrite 与 put selling 的 coin 表现均略为负，不能为本项目的牛市超越 buy-and-hold 目标提供正向依据。

未覆盖的差距：

- 论文没有保留独立盲测或论文发表后区间；
- 公开代码库提供反向期权/净 Delta 示例，但没有提供论文完整策略复演代码和原始 Tardis 数据；
- 期权以 bid/ask 中点计价并另收固定权利金比例成本，永续以最近成交价做小时对冲，不是历史盘口与限价成交重放；
- 没有对论文内广泛策略、期限、Delta 与标的搜索做正式多重比较或选择偏差修正；
- 没有按逐时真实风险引擎证明策略不会触发追加保证金或清算。

## Deribit 官方合约、执行和风险规则

- API 文档，包含 `public/get_last_trades_by_currency`、`public/get_order_book` 及实时订阅：  
  <https://docs.deribit.com/>
- 反向期权合约：  
  <https://support.deribit.com/hc/en-us/articles/31424939096093-Inverse-Options>
- 费用：  
  <https://support.deribit.com/hc/en-us/articles/25944746248989-Fees>
- 到期结算：  
  <https://support.deribit.com/hc/en-us/articles/29734325712413-Settlement>
- 保证金类型：  
  <https://support.deribit.com/hc/en-us/articles/25944811317149-Margin-types-and-usage>
- 清算：  
  <https://support.deribit.com/hc/en-us/articles/25944769313309-Liquidations>

适用于本预审的事实：

- BTC 反向期权以 BTC 抵押和结算，为欧式现金结算；到期与交割价有场所特定时间语义；
- 期权执行是限价语义；费用、标准/组合保证金和增量清算规则会直接影响裸卖期权；
- 官方接口可以提供成交历史和当前 order book，也可以从现在开始采集实时盘口。

关键数据缺口：

- 现有官方公开接口未提供可覆盖论文样本和论文后区间的历史完整期权链、历史 BBO/盘口快照及历史 open interest 快照组合；
- 只凭成交历史无法还原每次 roll 时的可成交买卖价、流动性、无成交合约或按 open interest 选履约价；
- 当前费用和风险规则不能倒推历史每一时点实际生效的规则。

## Tardis 官方数据说明

- Deribit 覆盖与数据类型：  
  <https://docs.tardis.dev/historical-data-details/deribit>
- 可下载 CSV 数据类型：  
  <https://docs.tardis.dev/downloadable-csv-data-types>
- 订阅与历史范围：  
  <https://docs.tardis.dev/faq/billing-and-subscriptions>

适用于本预审的事实：

- Tardis 从 Deribit 实时 WebSocket 捕获并保存 trades、quotes、options chain、order book 与衍生品 ticker，Deribit 覆盖可追溯到 2019-03-30；
- 免费访问仅覆盖每月首日样本；
- 按当前订阅规则，Academic、Solo 和 Pro 年付提供四年历史，Business 年付才提供完整可用历史。

边界：

- Tardis 是付费第三方采集，不是 Deribit 官方历史归档；
- 当前未购买、下载或验证该数据；
- 若继续坚持“关键执行数据必须来自交易场所官方历史源”，Tardis 不能解除本次 NO-GO；若未来由项目所有者明确接受第三方数据替代，还需另行固定许可、订阅覆盖、内容身份、缺口和质量检查。

## Covered call 的补充一手研究

- Anchorage Digital, *Systematic Covered Call Writing: Implementation Discipline and Performance Boundaries of Systematic Covered Call Writing*，2026。  
  <https://www.anchorage.com/research/synthetic-yield-on-bitcoin-implementation-discipline-and-performance-boundaries-of-systematic-covered-call-writing>

适用结论：

- 研究自身承认未过滤 covered call 在强牛市中会因上行被截断而付出大额机会成本；
- 正向过滤结果来自多个 Delta、期限和过滤组合以及大量重叠滚动窗口，未保留论文发表后的足量独立时间区间；
- 使用 Coin Metrics 专业 Deribit 波动率曲面与合成 Black-76 价格，不是 Deribit 历史可成交盘口重放；
- 因此它不能替代本预审所缺的数据和盲测，也不改变 covered call 与“完整获取下一轮牛市上行并超越 buy-and-hold”目标之间的结构冲突。
