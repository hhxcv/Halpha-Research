# 来源与适用边界

访问与下载预检日期为 2026-07-23。关键判断只使用论文、中央银行/国际组织研究和官方
数据库，不用二手策略文章支撑。

## 直接 BTC—货币政策证据

### Ma、Tian、Hsiao、Deng

- *Monetary policy shocks and Bitcoin prices*，Research in International Business and
  Finance 62 (2022)，DOI `10.1016/j.ribaf.2022.101711`：  
  <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3947979>

样本为 2010-07-19 至 2020-12-31 的 83 次 FOMC。论文用 BRW 统一货币政策冲击并按
两年期国债收益率 1bp 缩放；BTC 累计响应在 `h=0...5` 依次约为
`-0.25, -0.56, -0.77, -1.23, -1.16, -0.91`。它支持多日负响应的样本内先验，但没有
预注册会后精确 72 小时，也没有论文后验证。

### BRW 统一货币政策冲击

- Federal Reserve Board, *A Unified Measure of Fed Monetary Policy Shocks*：  
  <https://www.federalreserve.gov/econres/feds/a-unified-measure-of-fed-monetary-policy-shocks.htm>

官方页面说明数据是一次性发布并只更新到 2021 年，无法直接延续 Ma 的原信号到当前或
未来会议。

### Karau

- Bundesbank Discussion Paper 35/2021, *Monetary policy and Bitcoin*：  
  <https://www.bundesbank.de/en/publications/research/discussion-papers/monetary-policy-and-bitcoin-880226>
- Journal of International Money and Finance 正式版本，DOI
  `10.1016/j.jimonfin.2023.102880`。

高频与周频结果没有给出稳定的“美国鹰派必然令 BTC 下跌”映射；美国纯紧缩结果在部分
识别中为正，说明方向依赖冲击分解和制度。

### Pietrzak

- *The response of Bitcoin to monetary policy shocks: A TVP-VAR approach*，Annals of
  Finance (2023)：  
  <https://link.springer.com/article/10.1007/s10436-023-00432-3>

纯紧缩冲击的符号随时间变化，约 2013 年后出现反转；不能把早期平均方向外推为固定规则。

### 纽约联储

- *The Bitcoin–Macro Disconnect*，Staff Report 1052：  
  <https://www.newyorkfed.org/research/staff_reports/sr1052.html>

2017–2022 的 47 次 FOMC 中，30 分钟窗口只有部分 path shock 显著为负，扩展到一小时
后不再稳健，日频结果更弱。这直接反对把瞬时反应延伸为固定 72 小时漂移。

### IMF

- *The Crypto Cycle and US Monetary Policy*，IMF Working Paper 2023/163：  
  <https://www.imf.org/-/media/files/publications/wp/2023/english/wpiea2023163-print-pdf.pdf>

紧缩使共同 crypto factor 下降，2020 后风险承担渠道更强；它支持宽泛的中期流动性机制，
不是 FOMC 后精确 72 小时策略证据。

### 较新高频证据

- Yang、Wang, *Cryptocurrency market reactions to FOMC announcements*，Finance
  Research Letters (2026)：  
  <https://www.sciencedirect.com/science/article/abs/pii/S1544612326006021>

2021-01 至 2026-01 的小时数据支持首小时绝对收益与成交量上升，但不提供鹰派方向或
72 小时负漂移。

## 冲击识别边界

- Gürkaynak、Sack、Swanson 说明政策消息至少包含 target 与 path 两个因子：  
  <https://www.ijcb.org/journal/v1n1/do-actions-speak-louder-words-response-asset-prices-monetary-policy-actions-and>
- Jarociński、Karadi 用利率与股价共同变化区分纯政策冲击与央行信息冲击：  
  <https://www.aeaweb.org/articles?id=10.1257%2Fmac.20180090>

因此加息决定、声明情绪或单一收益率上升不能无条件映射为“纯鹰派”。

## SF Fed USMPD 与公开文件身份

- 官方数据库页面：  
  <https://www.frbsf.org/research-and-insights/data-and-indicators/us-monetary-policy-event-study-database/>
- 官方货币政策意外页面：  
  <https://www.frbsf.org/research-and-insights/data-and-indicators/monetary-policy-surprises/>

2026-07-23 的结构预检只读取工作簿结构、代码和元数据，没有读取 BTC 结果。临时下载不
进入 Git：

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| `USMPD.xlsx` | 196310 | `572b4c39bdad9cb80ed798680281bc5312037431038ccc96889f54ac021afb56` |
| `monetary-policy-surprises-data.xlsx` | 301655 | `708606624de050cdaf6fd850a320b38d45099ab7c2398e01ba12dcece5743668` |
| `monetary-policy-surprises.zip` | 76366 | `b830f7f02f34fb5fda9e01305c252b8b1a2ed8a68d72898932d7f0e825721574` |

`USMPD.xlsx` 内部写明 `Last update: 18 June 2026`，Statements 与 Monetary Events
含 277 个观测，覆盖 1994-02-04 至 2026-06-17；Press Conferences 含 93 个观测，
覆盖 2011-04-27 至 2026-06-17。窗口为 statement `-10/+20` 分钟、press conference
`-10/+60` 分钟，合并事件从声明前 10 分钟到记者会后 60 分钟。字段包含 MP、FF、
ED、OIS、UST、TIPS、股票和外汇变化。

当前四个公开直链 HEAD/GET 均返回 200，只能证明当前快照可达。官方页面没有历史
WordPress 文件 archive、逐次发布时间或实时 SLA；底层高频数据来自 LSEG Tick History。

`monetary-policy-surprises.zip` 内 `mps.R` 默认对当前完整样本运行
`prcomp(..., scale = TRUE)`，再以完整样本回归一年期收益率变化；当前 `mps.csv` 因此
不是历史会议时已知的固定因子。工作簿的旧 Bauer–Swanson 更新只到 2023，也属于批量
当前版本，不能补足历史 PIT。

## 许可边界

SF Fed 条款允许注明来源的研究使用，但底层包含 LSEG 数据。原始工作簿和 ZIP 只作为
本地临时结构预检，不纳入 Git 或重新分发；研究目录只记录官方 URL、大小、哈希和适用
边界。
