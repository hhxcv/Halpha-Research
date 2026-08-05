# 来源与证据边界

访问日期：2026-07-23。

## CFTC 一手来源

1. [About the COT Reports](https://www.cftc.gov/MarketReports/CommitmentsofTraders/AbouttheCOTReports/index.htm)
   - COT 反映每周二持仓；
   - futures-only 与 futures-and-options-combined 通常在周五 15:30 ET 发布；
   - 历史 COT 数据由 CFTC 公开。
2. [Explanatory Notes](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ExplanatoryNotes/index.htm)
   - 期权按交易所 delta 转成 futures-equivalent long/short；
   - combined-long/short 是期货与期权 futures-equivalent 方向仓位之和；
   - spreading 是同一交易者等量 long/short 的抵消量；
   - 变化字段是当前报告与前一报告已发布值之差；
   - futures-only 和 combined 百分比使用不同 OI 分母，不能直接相减当作精确
     option share。
3. [TFF Explanatory Notes](https://www.cftc.gov/sites/default/files/idc/groups/public/%40commitmentsoftraders/documents/file/tfmexplanatorynotes.pdf)
   - TFF 同时以 futures-only 与 futures-and-options-combined 格式发布；
   - Asset Manager/Institutional 是按交易者主要业务划分的机构投资者类别；
   - long、short 与 spreading 的计算规则，以及分类变化和判断性限制均被明确说明。
4. [TFF field definitions](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalViewable/cotvariablestfm.html)
   - 固定字段包括 `Open_Interest_All`、
     `Asset_Mgr_Positions_Long_All`、
     `Asset_Mgr_Positions_Short_All` 和 `FutOnly_or_Combined`。
5. [TFF Futures Only dataset `gpe5-46if`](https://publicreporting.cftc.gov/Commitments-of-Traders/TFF-Futures-Only/gpe5-46if)
   - 官方过滤视图，字段类型和 API 名称公开。
6. [TFF Combined dataset `yw9f-hn96`](https://publicreporting.cftc.gov/Commitments-of-Traders/TFF-Combined/yw9f-hn96)
   - 官方 futures-and-options-combined 过滤视图。
7. [TFF_All dataset `udgc-27he`](https://publicreporting.cftc.gov/Commitments-of-Traders/TFF_All/udgc-27he)
   - 官方提醒必须按 futures-only/combined 正确过滤，避免重复计数。
8. [Historical Compressed](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm)
   - 提供年度 TFF futures-only 与 combined 压缩文件。
9. [Historical Viewable](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalViewable/index.htm)
   - 官方明确页面日期是 report date 而不是 release date；
   - 后续 checkpoint 应逐期使用同一报告日期的 futures-only 与 combined 页面。
10. [Release Schedule](https://www.cftc.gov/MarketReports/CommitmentsofTraders/ReleaseSchedule/index.htm)
    - 常规 15:30 ET 发布时间；
    - 节假日可能延迟一至两天。
11. [COT Historical Special Announcements](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm)
    - 2020-12-21 报告在 2020-12-28 发布；
    - 2021-06-15 报告因新联邦假日改至 2021-06-21；
    - 2023 年 ION 事故造成从 2 月初至 3 月下旬的顺序补发；
    - 2025 年国家哀悼日造成一次周一发布；
    - 2025 年拨款中断造成 2025-09-30 起多份报告延迟至 11–12 月发布。

## 外部研究线索

- Shen, J., Li, Y. and Luo, X. (2026),
  *Option positions, non-momentum trading, and Bitcoin futures returns*,
  *Finance Research Letters* 106, 110300.
  [DOI](https://doi.org/10.1016/j.frl.2026.110300)
- [University of Hull repository record](https://hull-repository.worktribe.com/output/5680567/option-positions-non-momentum-trading-and-bitcoin-futures-returns)

论文元数据与摘要支持研究对象、样本边界、“第二周 ahead”目标以及预测内容集中在
`nonMOM` 成分。它们不能确认原始 option-position change 的回归符号，也不能确认
`nonMOM` 的精确定义、残差构造、归一化、变量正负方向或完整主回归。当前环境未取得
可逐式核验的 accepted manuscript，故精确复刻与这个 Halpha 邻近变量的方向性 checkpoint
均为 `NO_GO`。

ScienceDirect 搜索索引曾暴露一个 `nonMOM` 变量在局部稳健性段落中的“negative”
片段；由于变量定义、主回归和符号约定缺失，该片段只用于确认仍需查正文的问题，不能
映射为本题 `x_t` 的可交易方向。

## 已有项目反证

- `research/studies/predictive/2026/btc-cftc-leveraged-money-next-week`

该研究用官方逐期页面和真实 `Updated` 日期重做 futures-only leveraged-money 变化。
开发期方向收益为正，但 HAC 显著性和相对动量/始终做多的增量价值门失败，后续阶段保持
封存。这不是对本期权变量的直接否定，却要求后续 checkpoint 把“超越 BTC beta 与简单
动量”作为硬门，而不能只看命中率或方向收益。

## 不允许替代的来源与做法

- 搜索摘要、媒体转述或常见 COT 教程不能替代 CFTC 字段语义；
- Socrata 当前 API 的系统更新时间不能当作每期历史发布时间；
- `report_date + 3 days`、`report_date + 7 days` 或美国节假日日历不能覆盖技术事故和
  政府停摆；
- combined 与 futures-only 的 CFTC 百分比字段分母不同，不得直接相减；
- 不读取当前数据值来选择 long/short/gross/net、分母、差分阶数、类别、阈值或期限。
- 不以双向显著性检验、development 期学习符号或经济叙事替代外部未闭合的预测方向。
