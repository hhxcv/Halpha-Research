# 来源与外部证据

访问日期：`2026-07-24`。当前只做 outcome-free 规则与可触达审查。

## 仅传输修订血缘

父版本 `BTC_NEGATIVE_FUNDING_SPOT_PERP_SUBSTITUTION_2026` 的封印研究在尚未产生或读取任何市场
outcome 时，因 official GET 抛出未被原下载器捕获的 `http.client.RemoteDisconnected` 而停止，
结论为 `INSUFFICIENT_EVIDENCE`。本目录是同一冻结问题的 `TRANSPORT_V2`，父目录完整保留。

唯一允许的实现差异是：下载器明确把 `RemoteDisconnected`、`IncompleteRead` 与连接重置作为有界
传输重试；每次 official GET 前固定等待 `0.5s`；改用全新 Git 外 data root，并继续要求不存在目标
目录、原子临时目录和 264 ZIP + 264 CHECKSUM 全量重新获取，不复用任何父版本或失败尝试残片。
HTTP 内容返回后的 checksum、ZIP、CSV schema、唯一 key、对象绑定、覆盖与 interval 校验不属于
可重试传输异常，仍按冻结来源契约停止。

来源根、全部对象路径、期间与 terminal 均未改变；状态机、账本、成本、充分性条件与 10 个经济门也
禁止改变。当前仍禁止 seal、fetch、preflight、analyze、replay、qualify 和任何 outcome 访问。

## 一手研究

1. He, Manela, Ross and von Wachter, *Fundamentals of Perpetual Futures*：
   <https://arxiv.org/abs/2212.06888>
   - 永续通过 funding 约束期现偏离，但不保证到期收敛；
   - 含交易成本时存在无套利边界，basis 风险和套利资本不能忽略；
   - 它支持研究机制，不证明本切换规则盈利。
2. Ackerer, Hugonnier and Jermann, *Perpetual Futures Pricing*，NBER 32936：
   <https://www.nber.org/papers/w32936>
   - 周期 funding 可在特定条件下锚定和复制永续；
   - 理论条件不等于 Binance 历史执行。
3. Inan, *Predictability of Funding Rates*，SSRN 5576424：
   <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5576424>
   - 对 Binance/Bybit BTC 报告一步样本外 funding level 与方向优于 no-change；
   - 局部稳定性随时间变化；
   - 当前完整 PDF 受到 SSRN 访问限制，未取得可独立核查的样本边界、特征与逐期结果，因此只把
     摘要作为“下一期可能具有持续性”的弱先验，不复制 DAR 模型或参数。

## Binance 官方来源

- 公共归档与 checksum：<https://github.com/binance/binance-public-data>
- Funding history：
  <https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History>
- 机制方向：正 funding 为 long 支付 short，负 funding 反向。

代码封印和独立预结果审查之后，只允许使用
`https://data.binance.vision/data` 下列 264 个精确 monthly ZIP 和每个 ZIP 同路径的
`.CHECKSUM`：

1. Spot BTCUSDT `1h`：
   `spot/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-YYYY-MM.zip`，
   `YYYY-MM=2021-01..2026-06`。
2. USD-M BTCUSDT contract `1h`：
   `futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-YYYY-MM.zip`，
   `YYYY-MM=2021-01..2026-06`。
3. USD-M BTCUSDT mark price `1h`：
   `futures/um/monthly/markPriceKlines/BTCUSDT/1h/BTCUSDT-1h-YYYY-MM.zip`，
   `YYYY-MM=2021-01..2026-06`。
4. USD-M BTCUSDT funding：
   `futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-YYYY-MM.zip`，
   `YYYY-MM=2021-01..2026-06`。

ZIP 内只允许消费同 basename 的 CSV。Kline 时间戳按位数识别毫秒或微秒，不得假定全期同一单位；
open time 必须为 exact UTC hour，close time 必须与该 1h bar 的官方末端精确一致，OHLC 必须有限、
严格为正且满足 `low <= open,close <= high`。每个消费的 Spot open、contract open、mark
open/low key 都必须唯一绑定到按 UTC 日期决定的上述对象。未消费行或非消费 key 的异常只作诊断，
但不得因此忽略消费 key 的缺失、重复、错对象或无效值，也不得替代任何消费 key。

Funding CSV header 必须精确为
`calc_time,funding_interval_hours,last_funding_rate`。`calc_time` 同样按毫秒/微秒识别且必须为
exact UTC hour；rate 必须有限；interval 必须为 `(0,24]` 内的整数小时。事件只在其
`calc_time` 结算时可见，不得前视。相邻消费事件严格递增且不得重复；间隔必须等于前一行或当前行
声明的 interval，以容纳官方 interval 切换但禁止静默假定固定 8h。首个 period-start 后事件距
起点不得大于其 interval，终点距最后一个终点前事件必须小于其 interval。缺失、重复、非 exact、
错误对象或无法解释的 funding 间断均停止；不填充、不重采样、不换源。

fetch manifest 必须包含所有 ZIP 和 CHECKSUM 排序后的
`path,url,size,current-byte SHA-256`，该规范化列表生成唯一 source identity，并绑定执行时的
semantic digest。preflight、analyze、replay、qualify 每次都必须从磁盘当前字节重新计算并与
manifest、semantic digest 完全一致；任何阶段间替换都停止。`2026-06` monthly 对象必须实际
提供 `2026-06-30T17:00Z` terminal 的 Spot/contract/mark key，以及 terminal 前最后一个
`2026-06-30T16:00Z` funding event。

若某类 monthly 对象/checksum 不存在，或 funding 到终点覆盖不闭合，结论为
`INSUFFICIENT_EVIDENCE`；不得改用聚合商、网页图、API 当前快照或早期研究缓存中的派生结果。

## 封印前来源驱动终点修订

`2026-07-24`，同机制 sibling 的 outcome-free 官方来源 fetch 证实
`futures/um/daily/fundingRate/BTCUSDT/BTCUSDT-fundingRate-2026-07-01.zip`
及其 `.CHECKSUM` 均返回 `404 Not Found`；该 sibling 因自身已封印而停止，未运行经济结果。
本题当时尚未 seal、未访问本题真实数据或经济 outcome，因此在结果盲态下把终点一次性冻结为
`2026-06-30T17:00Z`：它位于可用 June monthly funding 的最后一个 `16:00Z` 结算后一小时，
且 Spot/contract/mark 仍全部在 June monthly 对象内。除来源可达终点外，状态机、成本、门、
上下文起点及 development/evaluation 边界均未改变。封印后不得再移动终点或补回 daily/API。

## 已知暴露与去重

仓库已查看 2021–2026 的 BTC futures/spot/funding 大类数据，并运行过三个不同 carry 问题。
因此本题没有真正历史盲测。当前可防止的偏差只有：

- 在本精确结果前冻结阈值为零、两次进入/退出、1h 延迟、1x、成本、区间和门；
- 不继承既有研究挑出的 `1/3/5 bp`；
- 不选择有利年份或按结果改变 episode；
- 结果即使全通过，也只能进入另行授权的前向验证。

## 当前来源结论

`GO_TO_CODE_SEAL_AND_INDEPENDENT_PRE_RESULT_REVIEW`

官方来源类别可触达，外部理论和一步预测提供有限机制支撑；完整可行动结论仍取决于四条腿成本、
basis、小时账本、分期与 episode 分布。当前禁止 fetch 和经济计算。
