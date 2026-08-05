# 来源

访问日期均为 2026-07-24。本预检只读取论文、摘要和仓库已有研究，没有取得或分析 BTC 行情。

## 核心加密论文

- Habeli, S. M.; Barakchian, S. M.; Motavasseli, A., [Adaptive Risk Allocation in Crypto Markets: Evaluating Volatility-Scaled Portfolios](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5090097), SSRN 5090097 / DOI `10.2139/ssrn.5090097`。SSRN 页面显示：正文 15 页，written date 为 2024-12-15，2025-03-03 发布，2025-03-08 修订。公开摘要称研究把市场组合和七种加密策略按“recent volatility”缩放，部分策略尤其 momentum 和市场组合的 Sharpe 与异常收益改善，且紧杠杆约束下仍有效；摘要同时承认并非所有策略受益。
- SSRN 的 `Download This Paper` 目标 `https://papers.ssrn.com/sol3/Delivery.cfm/5090097.pdf?abstractid=5090097&mirid=1` 和 `Open PDF in Browser` 的同源 `type=2` 目标均返回 HTTP 403。用普通浏览器标识直接请求也返回 403。定向检索未找到作者公开 PDF 镜像、论文专属 GitHub 仓库、代码或数据链接。这个记录表示“当前预检无法取得”，不声称论文永远不可取得，也不声称代码绝对不存在。
- 因全文不可核查，摘要不能确定：资产和市场组合定义、样本/cutoff、幸存者与退市处理、七类策略规则、波动窗口和估计量、逆波动或逆方差缩放、目标风险或归一化常数、再平衡时钟、杠杆 cap 数值、现金/融资收益、成本、OOS 切分以及单 BTC 结果。

## 原方法

- Moreira, A.; Muir, T., [Volatility Managed Portfolios](https://www.nber.org/papers/w22208), NBER Working Paper 22208（2016；2017 年发表于 *Journal of Finance*）。
- 可公开取得的 NBER 会议[作者稿 PDF](https://conference.nber.org/confer/2016/LTAMs16/Moreira_Muir.pdf)，本次取得文件 SHA-256 为 `7acbcb15ec85ae948370306ccbd9460105cf00285bfa2e12b712fa38090a4bba`。正文的固定原方法是：用月 `t` 内日收益估计 realized volatility，月 `t+1` 的因子收益乘 `c / RV_t^2`；`c` 取使管理与未管理因子全样本无条件波动相同的常数。该常数不影响 Sharpe，但其数值使用全样本，不是一个预先固定的实时目标风险。
- Moreira–Muir 的主要对象是股票因子和外汇 carry，不是单一 BTC。其市场组合成本表检查月度权重变化下的 1bp、10bp 和高波动附加后 14bp 情景，并比较逆方差、逆波动、预测方差和只在方差高于均值时调整等多个实现。它支持机制可研究，不提供 Habeli 的唯一加密规则，也不自动提供 Binance BTC 的费用、现金收益、融资、滑点或绝对终值结论。

## 实时/OOS 反证边界

- Cederburg, S.; O'Doherty, M. S.; Wang, F.; Yan, X. S., [On the Performance of Volatility-Managed Portfolios](https://www.lehigh.edu/~xuy219/research/COWY.pdf), *Journal of Financial Economics* 138 (2020), 95–117。作者公开 PDF 本次取得文件 SHA-256 为 `5f82689700a360bed1fd371637d4a62090c6715d0cc9bd85c36fc78bc6129919`。
- 该文明确重建 `f_sigma,t = (c* / sigma^2_{t-1}) f_t`，其中上一月 realized variance 由当月日收益平方计算，`c*` 令管理/未管理组合全样本波动相同；作者明确指出 `c*` 对实时投资者事前未知。它区分直接比较、事后 spanning regression 与可实时形成的组合。
- 在 9 个因子和 94 个 anomaly、共 103 个股票策略的广泛样本中，实时 OOS 基准采用 120 个月初始训练、expanding window、风险厌恶 5 和 risky weight 绝对值和不超过 5。加入波动管理后，仅 45/103 的 Sharpe、31/103 的 CER 高于不加入版本；spanning regression 的结构断点普遍。该结果不是加密资产的直接否定，但要求任何新加密正面结论披露真正实时的缩放常数、选择边界与独立时间证据。
- SSRN 摘要页也可见：[SSRN 3357038](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3357038)。

## 仓库已有重叠研究

- `research/studies/strategy-candidate/2026/btcusdt-spot-sp-drc40-risk-control/README.md` 与 `checkpoint.json`：用公开 S&P Bitcoin DRC40 参数冻结了双 EWMA、40% 风险目标、1.0x cap、一日 lag、10 个百分点触发带、零现金收益、下一 UTC open 和显式 Binance Spot 成本。
- 同目录 `result.md`：开发期 DRC40 base 总收益 `+142.42%`，同平均敞口零成本 BTC 为 `+132.90%`，但最大回撤 `-52.33%`；相对基准 Sharpe 仅高 `0.044`、Calmar 仅高 `0.048`，30 日配对循环块超额均值为正概率 `57.0%`。它因此为 `DOES_NOT_SUPPORT_STOP`，没有启封后续期。
- DRC40 与本题不是参数完全相同的策略，但共享核心经济机制：用已实现波动反向调整 BTC/风险组合敞口。DRC40 已经提供比当前 Habeli 摘要更强的规则唯一性、BTC 映射、成本和相对低敞口解释，因此新论文至少要提供独立 OOS 或不同机制，才有重复回测价值。

