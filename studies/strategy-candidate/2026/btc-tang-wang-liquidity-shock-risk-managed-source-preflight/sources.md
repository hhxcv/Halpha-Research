# 来源与可重演性审计

访问日期：2026-07-23。

## 正式论文

- Tao Tang、Yanchen Wang，*Liquidity Shocks, Price Volatilities, and
  Risk-managed Strategy: Evidence from Bitcoin and Beyond*，
  DOI [`10.1016/j.mulfin.2022.100729`](https://doi.org/10.1016/j.mulfin.2022.100729)。
- [ScienceDirect 正式页面](https://www.sciencedirect.com/science/article/pii/S1042444X22000019)
  可核验 highlights、摘要、引言和结论。页面声明全文需要机构订阅或购买。
- [RePEc/IDEAS 记录](https://ideas.repec.org/a/eee/mulfin/v64y2022ics1042444x22000019.html)
  只提供摘要和出版元数据，并明确标注 ScienceDirect 全文受订阅限制。
- Crossref 元数据记录 DOI 创建于 2022-01-12、纸本卷期为 2022-06，样本相关参考文献包括
  Amihud（2002）、Barroso 与 Santa-Clara（2015）及 Harris 等（2011）；Crossref 没有作者稿链接。
- OpenAlex work `W4205131255` 标记 `is_oa=false`、`oa_status=closed`、
  `any_repository_has_fulltext=false`，两个 location 均没有 PDF。
- Semantic Scholar paper `ed95247108d5e08f11f1b572c8044daf3af150be` 的
  `openAccessPdf.url` 为空。
- Tao Tang 的 ORCID
  [`0000-0003-4630-8900`](https://orcid.org/0000-0003-4630-8900)
  对该论文只登记 DOI，没有作者稿或数据/代码地址。

合法公开搜索覆盖了精确题名、DOI、两位作者、`pdf`、`working paper`、`slides`、`conference`
以及作者所在暨南大学域名。未找到作者稿、补充材料、代码、数据说明或可审计演示文稿。本预检没有使用
Sci-Hub 或其他非授权副本。

## 2020 年事前公开痕迹

- 新疆财经大学发布的
  [第十八届金融系统工程与风险管理年会议程](https://www.xjufe.edu.cn/docs/2020-11/20201126010050119835.pdf)
  在第 68 页列出 2020-11-28 14:40–15:00 的报告，题名与最终论文一致，报告人为 Tao Tang，
  作者为 Tao Tang、Yanchen Wang。
- 本次在忽略目录中保存的访问副本 SHA-256：
  `43FD89AABA376BD8B69DAFDA72A67DDD80D272D1978D458738157AFDF78BD003`。

议程没有摘要、公式、参数、数据或交易规则。因此它只能证明研究题目在 2020 年已出现，不能证明待冻结
规则的任何具体语义。

## 正式页面能核验的机制

ScienceDirect 引言支持以下内容：

- 论文样本为 2014-01-01 至 2020-03-22 的日频数据；
- 市场流动性代理为 Amihud（2002）illiquidity ratio；
- 融资流动性代理为 TED spread；
- 采用 Harris 等（2011）的双因子模型，把波动率分解为长期持久分量与短期暂态分量；
- 采用分位数回归研究流动性冲击对波动率分布的影响；
- 两种流动性冲击对未来波动率的影响方向相反；
- 同向改善时开仓，同向恶化时按长期波动率变化决定多空，方向相反时不交易。

论文页面还报告 BTC 策略的样本内 Sharpe 从 0.72 提高到 1.21，并强调降低崩盘和负偏度。这些是作者
报告的样本内风险调整结果，不是同起点、成本后绝对终值超过 1x BTC buy-and-hold 的独立证据。

## 无法闭合的规则语义

公开内容没有唯一确定以下项目：

1. “shock” 是水平的一阶差分、标准化创新、回归残差还是其他变换，以及正号到底表示更高的
   illiquidity/TED 还是“更好的流动性”；
2. Amihud 分母所用美元交易量的供应商、聚合范围、缺失值与异常成交处理；
3. Harris 双因子模型的完整方程、参数估计窗、初始状态、滤波时点和长期分量变化阈值；
4. “开仓”在流动性改善情形下是做多、做空还是依据另一变量决定；
5. 恶化情形下长期波动率上升/下降分别对应多空哪一侧；
6. 信号从日 `t` 的哪个收盘后可得、在日 `t+1` 的何种价格成交，以及仓位何时退出或翻转；
7. 仓位单位、最大杠杆、现金收益、借币/做空、保证金与强平；
8. 手续费、买卖价差、滑点、融资成本和数据修订。

缺失项会改变仓位方向、可行动时间、风险和净收益，不能由研究者“采用常见实现”补齐。

## 融资流动性序列断点

- FRED 官方
  [`TEDRATE`](https://fred.stlouisfed.org/series/TEDRATE)
  定义为美元 3 个月 LIBOR 减 3 个月国库券收益率。
- 官方记录的最后观测为 2022-01-21；由于美元 3 个月 LIBOR 从 FRED 移除，该序列停止更新。
- FRED 建议 SOFR 作为某些新美元合约的最佳实践参考，但没有声称
  `SOFR - T-bill` 与历史 TED spread 在经济或统计上等价。

因此，直接换成 SOFR、LIBOR-OIS、FRA-OIS、信用利差或稳定币融资指标都会改变论文输入。任何替代
序列必须作为新的预测问题，先于结果冻结拼接日期、尺度映射、阈值和稳健性门槛。

