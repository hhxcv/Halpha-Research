# 来源与时点合同审计

访问截止：`2026-07-24`。

## 论文与定义

- Jeremy Cheah、Richard Luo、Ziqi Zhang、Ming Sung，
  *Predictability of bitcoin returns*，
  DOI [`10.1080/1351847X.2020.1835685`](https://doi.org/10.1080/1351847X.2020.1835685)。
- Nottingham Trent University
  [开放接受稿 PDF](https://irep.ntu.ac.uk/id/eprint/41292/1/1374791_Cheah.pdf)。
- 论文的 `PU` 来源写为
  [Economic Policy Uncertainty 网站](https://www.policyuncertainty.com/)。

论文报告的 `PU` 证据：

| horizon | 样本内 beta | 样本内 R² | 样本外 R² | CW-stat | 成本后 CER gain |
|---:|---:|---:|---:|---:|---:|
| 7 日 | 0.17 | 0.88% | 0.87% | 2.91 | 12.43% |
| 14 日 | 0.18 | 1.79% | 0.86% | 2.58 | 9.19% |
| 21 日 | 0.19 | 2.94% | 1.63% | 2.71 | -18.13% |
| 28 日 | 0.21 | 4.33% | 1.87% | 2.74 | -1.93% |

只选择 14 日不是因为 Halpha 看过自己的历史结果，而是外部论文中它同时满足正的样本外
预测证据、正的成本后 CER 与低于 21/28 日的持有周期。论文先比较 33 个 predictors，
所以外部选择偏差仍存在，后续研究不得把 14 日当成独立发现。

## 外部结果并不一致

EPU 与 BTC 的经济联系有多篇研究支持，但方向和频率并不稳定，不能把文献数量当成交易
规则已经成立：

- Demir、Gozgor、Lau 与 Vigne（2018），
  [*Does economic policy uncertainty predict the Bitcoin returns?*](https://doi.org/10.1016/j.frl.2018.01.005)，
  使用 2010-07-18 至 2017-11-15 的日频数据，报告 EPU 具有预测力；平均关系偏负，
  但在 EPU 与 BTC return 的两端 quantile 为正。
- Cheng 与 Yen（2020），
  [*The relationship between the economic policy uncertainty and the cryptocurrency market*](https://doi.org/10.1016/j.frl.2019.101308)，
  报告中国 EPU 能预测 BTC 月收益，而美国、日本与韩国 EPU 没有该月频预测力。
- Shaikh（2020），
  [*Policy uncertainty and Bitcoin returns*](https://doi.org/10.1016/j.bir.2020.02.003)，
  使用 quantile 与 Markov regime-switching，报告美国与日本 EPU 对 BTC 偏负、中国
  EPU 偏正，并强调 regime 依赖。
- Miba'am 与 Güngör（2025），
  [*Do Uncertainties in US Affect Bitcoin Returns?*](https://doi.org/10.1007/s10614-024-10842-8)，
  在月频全样本和结构断点分段中得到 EPU 与 BTC return 正相关，但其 OLS 关系不显著，
  且作者明确承认文献结果混合。

这组文献只支持“EPU 是值得严格证伪的外生机制”，不支持固定正方向、线性函数或稳定
交易收益。后续若检验 Cheah 的正向 14 日线性关系，必须冻结正方向并要求发布后预测门；
不能在看到 Halpha 结果后改成负号、quantile、regime-switching、中国 EPU 或月频。

## 原始 EPU 发布者

- [US EPU 页面](https://www.policyuncertainty.com/us_monthly.html)说明日度指标来自
  NewsBank 中的美国报纸，按经济、政策和不确定性关键词计数，并按全部报纸文章数归一化。
- 同页明确说明每天会更新此前 30 日，因此当前文件不是历史 point-in-time 数据。
- [当前日度 CSV](https://www.policyuncertainty.com/media/All_Daily_Policy_Data.csv)
  字段为 `day,month,year,daily_policy_index`。
- `2026-07-24` 预检时 HTTP `Last-Modified` 为
  `2026-07-23 23:55:08 GMT`；当前源中 `2026-07-22=149.85`、
  `2026-07-23=162.23`。同一时刻 FRED 最新显示的
  `2026-07-22` 仍为 `117.91`，说明发布、同步和 30 日回修可造成实质差异。

当前 CSV 可用于了解字段和发布机制，不得用于历史回放。

## FRED 与 ALFRED

- FRED series：
  [`USEPUINDXD`](https://fred.stlouisfed.org/series/USEPUINDXD)，
  `Index / Not Seasonally Adjusted / Daily, 7-Day`。
- ALFRED series：
  [`USEPUINDXD`](https://alfred.stlouisfed.org/series?seid=USEPUINDXD)。
- [ALFRED 帮助](https://alfred.stlouisfed.org/help)说明其保存过去日期实际存在的数据版本，
  通常在来源发布后一个工作日内更新；若无法确定源发布时间，可能使用 FRED 首次可见日期。
- [ALFRED 下载帮助](https://alfred.stlouisfed.org/help/downloaddata)定义：
  vintage date 是过去某日实际存在的数据版本；real-time period 格式包含
  observation date、value、real-time start 与 real-time end。
- [FRED observations API 文档](https://fred.stlouisfed.org/docs/api/fred/series_observations.html)
  支持按 vintage date、real-time period 和 initial release 取数，但正式 web service
  要求 API key。
- [FRED vintage dates API 文档](https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html)
  定义 vintage date 是新值发布或旧值修订的日期。

## 只涉及 EPU 的无结果探针

本次用只读 HTTP 探针检查了以下端点，未保存原始文件，也未连接 BTC：

```text
https://alfred.stlouisfed.org/graph/alfredgraph.csv
  ?id=USEPUINDXD
  &vintage_date=YYYY-MM-DD
```

观察到：

- `2013-01-01` 与 `2014-03-26` 返回零个有效观察；
- `2014-03-27` 返回 10,678 个有效观察，范围
  `1985-01-01` 至 `2014-03-27`，值列为
  `USEPUINDXD_20140327`；
- `2014-05-29` 返回 10,741 个有效观察，范围
  `1985-01-01` 至 `2014-05-29`；
- `2019-10-08`、`2019-10-09` 的最后观察与各自 vintage 相符；
- 近期工作日 vintage 通常只包含到前一日，周一 vintage 会补齐周末；
- `fred.stlouisfed.org/graph/fredgraph.csv` 的 `vintage_date` 参数被忽略并返回当前完整
  序列，不能替代 ALFRED；
- ALFRED graph CSV 不要求登录或 API key，但它不是官方承诺的稳定 web-service API。

对 `2011-10-13` 至 `2014-03-26` 的 896 个 EPU 观察做纯来源版本比较：

| 后续 vintage vs 2014-03-27 | 变化行 | 变化占比 | 变化行平均绝对差 | 最大绝对差 |
|---|---:|---:|---:|---:|
| 2014-05-26 | 58 | 6.4732% | 5.176921 | 64.707570 |
| 2019-01-01 | 893 | 99.6652% | 0.307608 | 65.258390 |
| 2026-07-23 | 893 | 99.6652% | 0.307608 | 65.258390 |

后两行的大量微小变化主要包括后续显示精度/舍入差异，但最大变化远非舍入误差。
因此 current-vintage 历史不能冒充早期信息集。

## 可用性结论

| 能力 | 可触达率 | 判断 |
|---|---|---|
| 论文开放稿与 14 日统计结果 | 高 | 可直接访问 |
| 当前 EPU 原始 CSV | 高 | 可直接访问，但会回改 30 日 |
| `2014-03-27` 以后的 ALFRED 日级 vintage | 高 | 可按日期下载并哈希 |
| `2014-03-27` 以前逐日 PIT vintage | 缺失 | 不能还原 |
| 历史日内实际可用时间 | 低/缺失 | 只有日期，必须加完整日缓冲 |
| 无凭证、一次性冻结下载 | 中高 | graph CSV 与人工 batch 可达 |
| 无凭证、受支持的长期自动 API | 低 | 正式 API 需要 owner 提供 key |
| 精确论文交易/CER 复刻 | 不可达 | 多个核心规格未公开 |
| 新 PIT predictor transfer | 可达 | 必须另立协议、名称与结论边界 |

上表的“可达”是初步 graph/vintage 能力判断。随后按完整修订历史合同做的正式
reachability 审查没有选出可用批量，最终状态以下文为准。

## 后续源合同最低要求

新的 transfer 若获独立协议审查通过，必须：

1. 在 checkpoint 中列出全部 vintage/action 日期生成规则，并把每个 origin 的
   predictor 固定为其 `origin-4` as-of state 内最新可见的非缺失 observation；
2. 对每个 raw response 固定最终 URL、HTTP 状态、content type、获取时间、字节数和 SHA-256；
3. 禁止 FRED current、policyuncertainty current、插值、补值或后续重取替换历史 vintage；
4. 若任一所需 vintage 不可取、日期不单调、字段不唯一或截止行不符合缓冲，结论为
   `CANNOT_DETERMINE`，不换源救援；
5. 若未来要持续自动更新，只能由 owner 另行提供 FRED API key，或逐次人工下载、哈希并
   重新绑定；研究任务不创建、请求或保存凭证。

后续独立协议审查还要求：`type=3` new/revised 下载必须覆盖
`1985-01-01` 至协议最大 observation date 的完整行范围；空白单元格表示该 vintage
没有新值或修订，必须继承此前 state，不能当作删除或缺失。重建 state 必须在冻结的批次
首、中、末位置与独立 `type=2` full snapshot 做精确摘要审计。近期 30 日截取即使看似
符合发布者通常的回修说明，也不能证明历史早期 observation 没有被修订，因此禁止。

## 完整来源合同的最终可达性

- 最大 information cutoff：`2026-06-09`；
- 官方 vintage 子集：3,041 个，`2014-03-27..2026-06-09`；
- listing HTML SHA-256：
  `be1e0b884bfa4b6dc56f35251f2b79cb8478de7fc79a907a33fe6134c85641ac`；
- initial `type=2` 独立身份：10,678 个连续日值，
  `1985-01-01..2014-03-27`，canonical `date<TAB>decimal<LF>` SHA-256
  `238427acd921fe88c17f71ad4a74c3336ce985b2b0f2d65b95e5c0b0e51e2079`；
- observation shards 在探针前固定为五年无缝区间，末段为
  `2025-01-01..2026-06-09`；
- vintage batch capacity 按
  `400, 200, 100, 50, 32` 由大到小事前选择，必须通过 early/middle/late
  代表探针和重复摘要；
- 所有 capacity 在包含真实 `v0` overlap 的 early shard 首批都断连或超时，
  因而 `SELECTED_CAP=None`。

结论是当前无密钥 ALFRED human-form 路径 `NO_GO`。不得通过更小批量、近期窗口、
移除 overlap、换 current FRED/EPU CSV 或跳过 snapshot audit 来救援。
