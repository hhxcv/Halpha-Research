# 来源与证据边界

访问日期：2026-07-23。研究状态只由 `checkpoint.json.status` 持有。

## 支持方向假设的外部来源

- Pyo, S. and Lee, J. (2020), [*Do FOMC and macroeconomic announcements affect Bitcoin prices?*](https://doi.org/10.1016/j.frl.2019.101386), *Finance Research Letters* 37, 101386。
  - 使用 CryptoCompare 的 BTC 日频价格，样本为 2010-07-18 至 2018-09-10。
  - 论文报告无公告日预期对数收益约 `+0.26%`、公告前一日额外约 `+0.96%`、公告日约 `-1%`。
  - 它没有提供 Binance 小时级 `T-25h..T-1h` 执行规则、净成本回测或真正未触碰留出期。本题是跨数据源、频率、场所与时点的操作化复核，不把论文结果当作本策略的直接证据。
- Lucca, D. O. and Moench, E. (2015), [*The Pre-FOMC Announcement Drift*](https://www.newyorkfed.org/research/staff_reports/sr512.html), *Journal of Finance* / New York Fed Staff Report。
  - 为传统风险资产的会前风险溢价、分歧或信息渐进解析提供机制锚点；不是 BTC 盈利证明。

## 强反证与限制

- Benigno, G. and Rosa, C. (2023), [*The Bitcoin–Macro Disconnect*](https://www.newyorkfed.org/research/staff_reports/sr1052.html), New York Fed Staff Report 1052。
  - 2017–2022 日内事件研究认为 BTC 与多数美国货币和宏观新闻意外近乎正交，要求不能把“宏观重要”直接当作方向预测。
- Yang, M. and Wang, Y. (2026), [*Scheduled FOMC statements and intraday macro event risk in cryptocurrency markets*](https://doi.org/10.1016/j.frl.2026.110073), *Finance Research Letters* 101, 110073。
  - 使用 2021-01-27 至 2026-01-28 的 41 次声明和小时数据，稳定结论是公告后一小时 BTC/ETH 绝对收益与成交量跳升。
  - matched-week controls、hour-matched placebos 和跨场所重放支持“可预测的风险时点”，不支持公告前方向性做多；本题只借用本地日历周匹配思想。

## 事件、发布时间与数据的一手来源

- Federal Reserve Board, [FOMC meeting calendars and information](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)：44 个定期会议日期的母表。
- 每个事件的官方声明 HTML、`For release at 2:00 p.m. EDT/EST`、纽约本地时刻、UTC offset 与 UTC 时刻逐项写在 `checkpoint.json.events`，不再以单一页面推广全部事件。示例：[2021-11-03](https://www.federalreserve.gov/newsevents/pressreleases/monetary20211103a.htm)、[2024-11-07](https://www.federalreserve.gov/newsevents/pressreleases/monetary20241107a.htm)、[2025-10-29](https://www.federalreserve.gov/newsevents/pressreleases/monetary20251029a.htm)、[2026-06-17](https://www.federalreserve.gov/newsevents/pressreleases/monetary20260617a.htm)。
- Binance, [official public-data repository](https://github.com/binance/binance-public-data)：现货月度 `BTCUSDT/1h` kline 路径、CSV 字段、校验文件与 2025 年起现货时间戳改为微秒的说明。

## 仅结构 HEAD 的来源预检

没有下载、解压或读取任何价格内容。只对冻结范围的首个 development 月、末个 development 月和末个 evaluation 月执行 HTTP HEAD：

- `BTCUSDT-1h-2021-01.zip`：HTTP 200，`Content-Length=45988`；
- `BTCUSDT-1h-2023-12.zip`：HTTP 200，`Content-Length=43309`；
- `BTCUSDT-1h-2026-06.zip`：HTTP 200，`Content-Length=42265`。

正式采集必须在 checkpoint 和实现经独立复审、封存后进行。每个阶段只取得 checkpoint 精确列出的 ZIP 与对应 `.CHECKSUM`，记录 URL、响应元数据、字节数、SHA-256、官方 checksum、CSV 成员名和封存身份。development 全部门槛与独立重放通过前，evaluation 不得 GET、解压、解析或校验。

## 证据限制

- 历史 FOMC 与 BTC 总体走势已被外部论文和其他 Halpha 研究接触；所谓 evaluation 只是本题精确事件收益尚未在本地读取，不是真正未被市场研究过的年份。
- 小样本、事件依赖和条件符号可交换假设限制统计解释；符号翻转不是日期随机化实验。
- K 线 open 是成交代理，固定成本带不能消除盘口、延迟、冲击、USDT 与交易所风险。
- 外部来源只授权冻结一个可证伪问题，不授权 Demo、真实账户、资金、订单或产品策略变更。
