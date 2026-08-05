# 来源与访问核查

访问日期：2026-07-23。

## 一手入口

1. Shen, J., Li, Y. and Luo, X. (2026), *Option positions, non-momentum trading, and Bitcoin futures returns*：
   - [DOI](https://doi.org/10.1016/j.frl.2026.110300)
   - [ScienceDirect 正文入口](https://www.sciencedirect.com/science/article/pii/S1544612326008287)
   - DOI 与出版商元数据确认论文身份、作者、期刊和文章号。
   - 当前环境访问正文页及 PDF 入口返回 Cloudflare 挑战，无法逐页核验公式。

2. University of Hull Research Repository：
   - [论文记录](https://hull-repository.worktribe.com/output/5680567/option-positions-non-momentum-trading-and-bitcoin-futures-returns)
   - [Accepted manuscript 落地入口](https://hull-repository.worktribe.com/5680567/1/Accepted%20manuscript)
   - 记录确认存在 461 KB Accepted manuscript，并标明 CC-BY 4.0、2026-06-11 公开。
   - 当前环境访问记录、作者稿和常见预览/OAI 路径均被 Cloudflare 阻断；公开元数据没有给出可独立取得的真实 `OutputFile` 标识。没有枚举或暴力猜测文件 ID。

3. Elsevier 官方内容 API：
   - [PII XML 入口](https://api.elsevier.com/content/article/PII:S1544612326008287?httpAccept=text/xml)
   - 匿名访问只返回书目信息；请求完整视图需要 API key 或机构权限，因而未取得正文。
   - Crossref 暴露的 Elsevier text-mining 链接没有提供匿名完整正文。

4. Crossref：
   - [DOI 元数据](https://api.crossref.org/works/10.1016/j.frl.2026.110300)
   - 元数据的 `relation` 为空，没有补充材料、代码、数据或作者稿关系。
   - 对 Elsevier 常见公开 supplementary-material 路径进行有限检查，未发现该 PII 的公开附件；不据此推断论文没有内部补充材料。

5. 作者一手身份页：
   - [Youwei Li ORCID](https://orcid.org/0000-0002-2142-7607)
   - [Xingguo Luo 浙江大学主页](https://person.zju.edu.cn/en/xingguo)
   - ORCID 仅指向 DOI；机构主页未提供本文作者稿、代码或 data dictionary。
   - 本预审没有代表用户联系作者或发送外部消息。

6. CFTC 官方说明：
   - [Commitments of Traders 入口](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm)
   - [About the COT Reports](https://www.cftc.gov/MarketReports/CommitmentsofTraders/AbouttheCOTReports/index.htm)
   - 官方材料可核对报告类别、报告时间和 futures/options-combined 的原始含义，但不能确认论文采用的 long/short/net 组合、归一化、`Δ`、MOM/nonMOM 分解或预测回归。

## 公开聚合器与存档核查

- [OpenAlex work W7163512789](https://api.openalex.org/works/W7163512789)：只指向 Hull 作者稿落地页，没有缓存 PDF、GROBID XML 或其他全文地址。
- Semantic Scholar DOI 记录：开放全文地址同样指向 Hull，没有独立缓存副本。
- CORE 对精确 DOI 查询返回零条结果。
- OpenAIRE、DataCite 和 Zenodo 对精确 DOI 或题名查询均未发现独立全文、代码或数据记录。
- SSRN、ResearchGate、Academia、OSF 和 Figshare 未发现精确题名的作者副本。
- Internet Archive Wayback 对 Hull 记录、Hull 作者稿入口和 ScienceDirect PII 未返回快照。
- Common Crawl `CC-MAIN-2026-25` 对上述精确 URL 没有索引命中。
- BASE 拒绝当前 IP 的 API 查询；Dissemin API 在当前环境发生 TLS 连接失败；Open Access Button 已退役。它们不构成“全文不存在”的证据，只说明本次访问未取得副本。

## 搜索索引片段的证据等级

公开搜索索引曾暴露论文引言、数据段落开头、部分收益定义和稳健性目标，并出现如下控制变量线索：滞后 futures returns、滞后 option/futures asset-manager positions、滞后 hedging pressure、滞后 realized volatility，以及可得时的 basis/carry。

这些片段没有可核验页码或完整上下文，可能经过截断、重排或搜索服务生成。它们仅用于识别仍需向原文或作者确认的问题，不作为实现、checkpoint 或正向结论的来源。

## 向作者确认的最小问题

1. 请提供每个 futures/options position variable 的完整数据构造式：combined-minus-futures 的 long、short、net 或 gross 口径，spreading 处理，归一化分母，单位、标准化/winsorization，以及 `Δ` 的定义和时点。
2. 请提供 MOM/nonMOM 一阶段完整方程：因变量、全部解释变量、收益跨度和滞后、截距或固定效应、全样本/滚动/扩展估计方式、窗口长度与最小观测，以及 MOM 拟合值和 nonMOM 残差是否再次标准化。
3. 请提供 benchmark 与 augmented `R_{t+h}` 预测回归完整方程：`h`、全部变量和滞后、是否按 focal variable 分别估计、估计器、HAC/Newey-West lag 及样本外递推方式。
4. 请澄清信息可得性：周二 COT 持仓和周五公开发布怎样索引；nearby contract 的选择/换月规则；TradingView 采用的价格字段、时刻及时区。
5. 请提供可访问的 Accepted manuscript 直链、相关方程/表格页码，或代码与 data dictionary；无需提供任何未公开结果数值。
