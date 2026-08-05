# 来源与适用边界

访问日期为 `2026-07-23`。关键判断只依赖作者/机构公开稿、期刊元数据和交易场所官方文档。

## 核心论文

- Deprez, I. 与 Frömmel, M.（2024），*Are Simple Technical Trading Rules Profitable in
  Bitcoin Markets?*，International Review of Economics & Finance，
  DOI `10.1016/j.iref.2024.05.003`：  
  <https://doi.org/10.1016/j.iref.2024.05.003>
- Ghent University Academic Bibliography 元数据与作者接受稿：  
  <https://biblio.ugent.be/publication/01HY3C3S169G1N6QNYR55NZMFB>
- SSRN 首次公开记录，posted `2023-03-27`：  
  <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4401552>

本次核查的 UGent 官方接受稿原始 PDF：

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| `deprez-frommel-2024.pdf` | 1,191,236 | `65d19149fc9d46d52af73a831638f82460953139141c5c61f764ccab26ea3b8f` |

PDF 未写入仓库。正文 Table 3、Table 4、Appendix B 和 Table B.8 用文本抽取与页面渲染交叉核对。

## 论文原始数据引用

- Bitcoincharts（2022），*Complete historical trade data*，论文引用：  
  <http://api.bitcoincharts.com/v1/csv/>
- Bitcoinity（2022），论文使用的 Bitstamp 历史 bid-ask spread：  
  <https://data.bitcoinity.org/markets/spread/30d/USD/bitstamp>
- OECD，3-month T-bill cash return：  
  <https://data-explorer.oecd.org/>

论文没有为上述输入提供冻结下载包、对象路径清单、SHA-256、下载时间、修订 vintage 或完整系列
标识。当前网页或 API 可达性不能重建 2012–2021 决策时点看到的逐笔、点差和现金收益。

2026-07-23 的只读探针结果：

| 来源能力 | 实际观察 | 裁决 |
|---|---:|---|
| Bitcoincharts HTTP/HTTPS 目录与 `bitstampUSD.csv.gz` | 4 个目标均超时或 502，`0/4` | `UNREACHABLE` |
| Bitcoincharts 对象身份 | 无 cutoff、版本号、下载时刻、末笔 trade id 或 hash | `NO_REPLAY_IDENTITY` |
| Bitcoinity 页面与 `/chart_data` | HTTP 200 | `CURRENTLY_REACHABLE` |
| Bitcoinity 固定 spread 导出 | 4,970 日点，2012-11-06 至 2026-07-23 | `CURRENT_LIVE_HISTORY_ONLY` |
| 论文绑定的 2022 Bitcoinity vintage | 无版本/hash；站方说明历史导入会改变旧值 | `NO_PAPER_INPUT_IDENTITY` |
| 作者代码/数据/supplement | UGent 两个 PDF；Crossref relation 空；DataCite/GitHub 定向检索 0 | `ABSENT` |

Bitcoincharts 当前仍可解析到主机地址，但主机解析不等于文件可达。其文件名是可追加或修订的无
cutoff 对象；没有明确数据许可，也不能用第三方镜像证明与作者输入相同。

Bitcoinity 本次固定导出 URL 为：

<https://data.bitcoinity.org/export_data.csv?currency=USD&data_type=spread&exchange=bitstamp&r=day&sd=0&t=l&timespan=all>

当前导出可以在一个全新的 Halpha adaptation 中“下载即哈希”，但不能倒推论文 2022 输入，也不能
提供历史 point-in-time 点差。

## 当前 Bitstamp 官方能力边界

- Bitstamp HTTP API：  
  <https://www.bitstamp.net/api/>

当前公开 transactions 只覆盖最近 minute/hour/day；OHLC 可分页，但不是论文的 tick 清洗输入，
也没有原生 10 分钟粒度。order book 是当前快照；2026 年新增的 order-data 用于缺口恢复，也不能补成
2012 年起的公开历史 tick 合同。面向公司用途的历史/市场数据需要单独 Data License，不能把网页
公开访问推断为任意实盘许可。

费用也不能精确重演。论文固定采用 2015-03-02 前 `0.20%`、之后 `0.10%`，并主动忽略 2019 年后
折扣；当前账户费率接口不是历史费率档案。论文用重采样成交价与日均 spread/最低费率代理成本，
没有 next-actionable quote、订单类型、延迟、部分成交或中断语义。

## 公开时间与可独立评价边界

- 论文滚动评价区间是 `2014-01-01..2021-12-31`，全部已经用于作者的模型比较和公开结论，
  不是 Halpha 的独立确认期；
- 相对 SSRN 的公开后区间始于 `2023-03-27` 之后；
- 保守的期刊发表后完整月度执行区间可从 `2024-06-01 UTC` 开始；
- 截至 `2026-06-30` 只有约 25 个完整月，只能强力否定，不能证明跨完整牛熊周期稳定。

即使未来做学术复现，2014–2021 只能用于论文重演；2023 至 2024-05 只能做 warmup 和信号轨迹
核对，不得用于调参。2024-06 后才是保守发表后评价，但当前目标、成本和复杂度门已经在结果前失败，
所以本题没有打开该区间。

## 版权与复述边界

本目录只记录少量数值事实、规则结构和审计结论，不复制论文表格、公式或正文。所有规则释义均为
研究所需的转述；完整定义应回到作者接受稿核对。
