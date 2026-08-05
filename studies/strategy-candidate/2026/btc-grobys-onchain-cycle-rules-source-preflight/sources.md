# 来源、身份与可维护性

访问日统一为 `2026-07-24`。本文件只记录出版物、元数据、方法文字和供应商接口/许可信息；没有请求、下载或查看任何 BTC 价格或链上历史数值序列。

## 正式论文与元数据

1. Grobys, Klaus; Näsman, Sebastian; Sandretto, Davide. “Using on-chain data to predict Bitcoin cycles.” *Research in International Business and Finance*, 89 (2026), article 103486. DOI：[10.1016/j.ribaf.2026.103486](https://doi.org/10.1016/j.ribaf.2026.103486)。
2. University of Vaasa Osuva 正式出版版记录：[item d5993292-4a47-4162-89d7-7ddf676ba319](https://osuva.uwasa.fi/items/d5993292-4a47-4162-89d7-7ddf676ba319)；[published PDF](https://osuva.uwasa.fi/server/api/core/bitstreams/6575b90c-6140-44e7-a798-011a1793d134/content)。
3. University of Turin 官方记录：[handle 2318/2141678](https://iris.unito.it/handle/2318/2141678)。该站是第二个机构记录，不作为本次 PDF 字节身份的依据。
4. Crossref 元数据：[works/10.1016/j.ribaf.2026.103486](https://api.crossref.org/works/10.1016/j.ribaf.2026.103486)。

Osuva PDF 是 12 页 Elsevier version of record，许可为 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。出版信息为 RIBAF 第 89 卷、文章号 103486；论文首页给出 `2026-02-12` 收稿、`2026-05-11` 修订、`2026-05-12` 接收和 `2026-05-15` 上线。

### 正式论文页表

| PDF 页 | 本预检使用的内容 |
|---:|---|
| 1 | 标题、作者、期刊、日期、摘要和 CC BY 4.0 |
| 3–4 | 样本起点选择、Investing.com 日收盘、Bitcoin Magazine Pro 链上来源、long-only/现金零收益 |
| 4–5 | NUPL、MVRV Z-score、CVDD 公式和阈值；未报告的 2%/trade 脚注 |
| 5–6 | CVDD 事后周期顶点退出、Monte Carlo 的窗口与 `N=100` |
| 6–8 | buy-and-hold、收益/波动/Sharpe 指标和基于全日收益序列的推断 |
| 9–10 | 讨论、指标选择、退出阈值主观性与 hindsight 限制 |
| 11 | “Data will be made available on request” |
| 12 | Appendix Table A1；只有交易日期表，没有方法补充、代码或数据 |

## 前序版本

1. Näsman, Johan Sebastian. *Using On-Chain Data to Predict Cryptocurrency Cycles*. University of Vaasa master’s thesis, issued `2025-05-09`：[Osuva item](https://osuva.uwasa.fi/items/48a4f9df-03ca-4b96-9072-07b462b14dfa)，[URN](https://urn.fi/URN:NBN:fi-fe2025050939925)，[PDF](https://osuva.uwasa.fi/bitstream/handle/10024/19883/Uwasa_2025_N%C3%A4sman_Sebastian.pdf?sequence=2)。
2. Osuva 元数据给出的首次可用时间为 `2025-06-23T05:42:09Z`。它早于期刊收稿，但晚于论文样本末 `2025-04-12`。
3. 学位论文研究相同三个指标和相同类型的手工周期/Monte Carlo；其方法章节明确把 NUPL 退出档和 CVDD 的 1% 距离描述为主观选择并承认可能含 hindsight。它是先前公开版本，不是样本前注册，也不是独立 holdout。

## 附件、代码和原始数据盘点

Osuva 文章记录的 bundles 已逐项检查：

| bundle | 内容 | 结论 |
|---|---|---|
| `ORIGINAL` | 1 个 published PDF | 有正式论文 |
| `TEXT` | 1 个系统提取文本 | 不是作者代码或数据 |
| `THUMBNAIL` | 1 个缩略图 | 非研究附件 |

没有 supplementary bundle、代码、参数文件或数据快照。Crossref relation 没有给出代码或数据对象。论文的数据可用性声明只说可向作者索取；本预检不把“可索取”记作可直接触达，也不为同一论文继续追逐非公开数据。

## 论文所用供应商

### Bitcoin Magazine Pro

- NUPL 官方图表和公式说明：[Net Unrealized Profit/Loss](https://www.bitcoinmagazinepro.com/charts/relative-unrealized-profit--loss/)。
- MVRV Z-score 官方图表说明：[MVRV Z-Score](https://www.bitcoinmagazinepro.com/charts/mvrv-zscore/)。
- CVDD 官方图表说明：[CVDD](https://www.bitcoinmagazinepro.com/charts/cvdd/)；页面明确缩放数为六百万且带任意性。
- 官方 API 文档：[Bitcoin Magazine Pro API](https://www.bitcoinmagazinepro.com/api/docs/)；列出 `nupl`、`mvrv-zscore`、`cvdd`，历史端点需要 Pro API key/Bearer 授权。
- 当前 [Terms of Use](https://www.bitcoinmagazinepro.com/terms-of-use/) 页面未提供足以确认原始数值可在仓库长期再分发的明确许可；图表页保留版权。

当前 API 可证明指标名称仍可访问，不可证明论文在 2013–2025 年间使用了哪些逐日字节、每个数值何时首次发布、之后是否重算。文档没有公开 vintage endpoint、修订账本或不可变快照身份。即便今天下载 current-vintage 数据，也不能重建论文的 point-in-time 输入。

### Investing.com

论文只写“daily closing prices from Investing.com”，没有给出导出文件、字段、具体市场、时区、日界线、抓取日期或原始哈希。本次没有打开或下载价格序列。论文价格输入的原样重演和历史可得性因此均为 `UNVERIFIABLE`。

## 只作可达性审计的替代供应商

替代供应商只能说明某些概念今天能否程序化取得，不能替换作者源后宣称复现论文。

### Coin Metrics

- 官方定义：[NUPL](https://docs.coinmetrics.io/asset-metrics/economics/rvtadj)、[MVRV Z-score](https://docs.coinmetrics.io/asset-metrics/market/capact1yrusd)、[coin-days-destroyed 相关指标](https://docs.coinmetrics.io/asset-metrics/transactions/txtfrvaladjntv)。
- [Community API](https://docs.coinmetrics.io/api) 和 [community data repository](https://github.com/coinmetrics/data) 当前可用于非商业研究，仓库说明为 CC BY-NC 4.0。
- [status page](https://docs.coinmetrics.io/status-page) 说明历史重算和清理会被记录，但没有提供论文所需的逐日首次发布值或 bit-for-bit vintage endpoint。

本预检只查询了 `NUPL`、`CapMVRVZ`、`CapMVRVCur`、市场/已实现市值和 coin-days-destroyed 的**reference-data 元数据**，没有请求 time-series。Coin Metrics 不是论文数据源；其当前定义和 D+1/D+2 合成延迟都不能证明 Bitcoin Magazine Pro 的历史值当时可得。

### Glassnode

- 官方定义：[NUPL](https://docs.glassnode.com/guides-and-tutorials/metric-guides/unrealized-profit-loss/nupl-net-unrealized-profit-loss)、[MVRV Z-score](https://docs.glassnode.com/basic-api/endpoints/market)。
- MVRV Z-score 文档把标准差定义为从首个可用点到当日的累积标准差；这是 Glassnode 的当前定义，不能反推论文省略的 Bitcoin Magazine Pro 计算口径。
- [Data Availability](https://docs.glassnode.com/data/general-information/data-availability) 和 [Data Finalization](https://docs.glassnode.com/data/general-information/data-finalization) 说明最新点可能变化，历史也可能因修正或方法改进而回溯变化。
- [Point-in-Time Metrics](https://docs.glassnode.com/data/point-in-time-metrics) 明确推荐系统研究使用 PIT，但 `computed_at` 只从 2024 年开始记录，所有指标的 PIT 覆盖从 2025 年 7 月才开始；大多数 PIT 历史有限。
- [pricing](https://studio.glassnode.com/pricing) 把 PIT 和完整 API 置于 Professional 层；[terms](https://studio.glassnode.com/terms-and-conditions) 的当前许可为临时、个人、可撤销、不可转让，复制、公开展示、自动抓取和再分发受到限制，除非另购权利。

Glassnode 不是论文源，现有 PIT 覆盖也无法为 2013–2025 全样本补出论文 vintage；许可边界不适合默认把原始付费序列固化进可共享仓库。

## 来源可维护性矩阵

| 来源 | 当前可程序访问 | 论文原始字节 | PIT / 发布时点 | 许可可固化 | 个人项目可维护性 | 作为论文复现源 |
|---|---:|---:|---:|---:|---:|---|
| Osuva VOR / metadata | 是 | 论文是；数据否 | 不适用 | CC BY 4.0 | 高 | 只支持规则审计 |
| Investing.com 论文价格 | 未请求 | 否 | 否 | 未确认 | 低 | `NO` |
| Bitcoin Magazine Pro | 付费 API 可达 | 否 | 未公开 | 数值再分发未确认 | 低 | `NO` |
| Coin Metrics Community | 是 | 否，替代源 | current-vintage；非原始逐日发布账本 | CC BY-NC 4.0 | 中 | `NO` |
| Glassnode Professional | 付费可达 | 否，替代源 | PIT 覆盖太晚且有限 | 需合同/附加权利 | 低 | `NO` |

## 本次冻结的非市场原始身份

以下哈希只覆盖正式出版物、元数据、bundle 清单和 metric reference-data；不包含任何行情或链上历史值。

| 对象 | bytes | SHA-256 |
|---|---:|---|
| Osuva published article PDF | 439,704 | `34801F1F056BD9DDDBE264CECB41F4B8C53C664420EB8546AB0A72C20A1E8C9E` |
| Osuva article item JSON | 8,873 | `ACF6F6326AA977586240685641C12E113AD921195D0E35634E554F8495CA2040` |
| Osuva article bundles JSON | 3,190 | `C107DDE82A2ABD9C80F9BA8DCD67676A38DD5456B3305E29B815371AC24F303D` |
| Crossref work JSON | 19,373 | `0ADE668E23570E76DE2B3E2F893960EBFAE729E5CD6B5AE2155D573B901AE155` |
| Näsman 2025 thesis PDF | 3,532,523 | `C25E5135BBF3C5655CA57AD7338C1484977B75B8975485E58B0D0A50813F74A3` |
| Osuva thesis item JSON | 9,928 | `5DAF32C6F04B3578286F4D85093C4F2EC039A660C79DE118F639141D772D1302` |
| Coin Metrics metric reference-data JSON | 2,996 | `A389D7D41AAD0C0E7FEBD794EC97A6055EFDCEA558977327BC104A229EFC4E2C` |
| Bitcoin Magazine Pro terms HTML | 45,242 | `BE3A71658251BEF3975869B25EADE6786A8BA73B868E9249D904363906300237` |

论文 PDF 的 Osuva bitstream 元数据另给出 MD5 `c9e90eab7cc7b35839fcf74ec28ede7e`。所有临时检查对象均位于仓库之外，未复制进研究目录。

