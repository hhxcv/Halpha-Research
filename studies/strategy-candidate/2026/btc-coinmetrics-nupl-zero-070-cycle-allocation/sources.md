# 来源与证据边界

## 外部实证锚点

- Grobys, K., Näsman, S., & Sandretto, D. (2026), *Using on-chain data to predict Bitcoin cycles*, Research in International Business and Finance 89, 103486，DOI `10.1016/j.ribaf.2026.103486`。开放版本：<https://osuva.uwasa.fi/items/d5993292-4a47-4162-89d7-7ddf676ba319>
- 论文样本为 2013-12-07 至 2025-04-12；NUPL 三个版本均在 `<0` 入场，分别在 `0.67/0.70/0.73` 退出。本题只采用论文称为中央、且作者称由指标创建者建议的 `0.70`，不把另两个阈值当候选或诊断。
- 论文 Appendix Table A1 冻结的中央 NUPL2 已公开日期为：2014-10-05 入场、2017-05-24 退出；2018-11-20 入场、2021-01-02 退出；2022-06-14 入场、2025-04-12 样本末盯市。最后一个日期不是退出。
- 论文的第三笔 2022–2025 交易在样本末仍未退出；主分析忽略成本，脚注称 2%/trade 的未报告敏感性结论不变。作者明确承认退出阈值可能含 hindsight。
- 论文从 2013 高点回撤至少 50% 后才开始 B&H。`EARLIEST_AVAILABLE` 窗口是本题预先冻结的反样本选择检查。

## 指标与 API 一手来源

- Coin Metrics NUPL 官方定义：`(CapMrktCurUSD - CapRealUSD) / CapMrktCurUSD`，日频：<https://docs.coinmetrics.io/network-data/network-data-overview/economics/valuation>
- Coin Metrics `CapMVRVCur` 官方 metadata 定义为当前供应市值除以当前供应已实现市值，因此 `NUPL = 1 - 1/CapMVRVCur`：<https://community-api.coinmetrics.io/v4/reference-data/asset-metrics?metrics=CapMVRVCur>
- Coin Metrics `PriceUSD` metadata 定义为该 UTC 日在下一日 `00:00 UTC` 的固定收盘价：<https://community-api.coinmetrics.io/v4/reference-data/asset-metrics?metrics=PriceUSD>
- Coin Metrics timestamp FAQ 说明 `PriceUSD` 与日频网络指标采用 start-of-interval 标签：<https://docs.coinmetrics.io/resources/faqs>
- Coin Metrics API v4 文档说明分页、日频、空值与 community rate limit：<https://docs.coinmetrics.io/api/v4/>
- Coin Metrics Status Page 文档说明历史重算与清洗记录：<https://docs.coinmetrics.io/status-page>

2026-07-23 的只读 catalog metadata 预检显示，BTC 的 `CapMVRVCur` 与 `PriceUSD` 均为 community `1d`，共同最早时间为 `2010-07-18T00:00:00Z`，当时 catalog 最大时间为 `2026-07-22T00:00:00Z`。该预检只读取 metadata，没有请求任何 time-series 数值。

论文使用 Bitcoin Magazine Pro 的 NUPL 与 Investing.com 价格，并以 circulating supply 描述其指标；本题使用 Coin Metrics 的 current-supply MVRV 与 `PriceUSD`。因此这是规则层面的跨供应商压力复现，不是论文数值的精确复制。阈值日期差异是固定诊断，不得据此更换供应商或选择更接近论文的序列。

## 冻结 time-series 请求

封存后才允许请求：

`https://community-api.coinmetrics.io/v4/timeseries/asset-metrics`

固定参数：

- `assets=btc`
- `metrics=CapMVRVCur,PriceUSD`
- `frequency=1d`
- `start_time=2010-07-18`
- `end_time=2026-06-30`
- `start_inclusive=true`
- `end_inclusive=true`
- `timezone=UTC`
- `status=all`
- `paging_from=start`
- `page_size=10000`

必须保存首个请求与 API 返回的每个 `next_page_url` 原始字节、URL、响应头、取得时间和 SHA-256；不自行重构分页 URL。所有日期必须连续、唯一、UTC `00:00:00.000000000Z`，两指标非空、有限且严格为正。缺一日即停止，不填充。

若 `status=all` 返回 `CapMVRVCur` 或 `PriceUSD` 的 `-status` / `-status-time` 附属字段，只允许官方 `flash/reviewed/revised` 状态字符串与合法 UTC RFC3339 状态时间；它们不参与信号或收益，只作为已哈希原始响应的一部分保留。其他字段、类型、重复 JSON 对象键或非固定宽度日标签均使结构预检失败。

## 已知暴露与限制

- 外部论文已公布前两轮精确交易日期和截至 2025-04 的第三笔状态；本题不能把这些历史称为独立验证。
- 搜索结果已暴露其他供应商对 2024–2026 附近 NUPL 水平和 0.70 穿越的近似说法，而且与论文“第三笔未退出”可能冲突。只有封存后的 Coin Metrics 原始快照决定本题结果；供应商差异本身不得触发换源。
- Coin Metrics 快照是查询日的 current vintage。其 status page 明示网络数据可能历史重算；没有逐日原始发布版本，故不能证明无修订、当时可交易的历史表现。
- `D+1/D+2` 只对 current-vintage 指标施加合成价格滞后；它不能替代逐日指标发布时间或 point-in-time vintage，也不能证明信号在历史成交时点已经可得。
- `PriceUSD` 是多市场 fixing，不是具体账户可成交报价；20bp/1% 是每次 BTC/现金转换扣除一次的单边全包执行压力代理，不是任何具体场所的可成交成本估计。
- stress 的 1%/transition 是本研究独立冻结的压力情景，完整买卖往返的纯成本约为 1.99%；它不能被表述为复现论文实现未公开的 “2% per trade”。
- 早期 BTC 流动性、交易场所可得性、托管、税务、现金利息和稳定币风险均未建模。
- 只有少数完整周期；不使用日收益样本量伪造统计显著性。
