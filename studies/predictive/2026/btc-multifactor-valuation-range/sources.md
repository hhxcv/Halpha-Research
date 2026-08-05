# 资料调研与采用决策

访问日期：2026-07-23。只列实际影响本研究设计的资料；外部结论均不直接移植为 Halpha 结论。

## 链上估值与 BTC 项目状态

1. [Coin Metrics：Market Capitalization、MVRV 与 Realized Cap](https://docs.coinmetrics.io/network-data/network-data-overview/market/market-capitalization)
   - 定义 `CapMVRVCur = CapMrktCurUSD / CapRealUSD`，realized cap 按币最后移动时的价格计值。
   - 采用：从公开字段推导 `realized_price = PriceUSD / CapMVRVCur`，将其称为最后链上移动成本代理。
   - 未覆盖：托管内部换手、OTC、丢失币、自转账和完整点时修订历史，因此不称内在价值。

2. [Coin Metrics Community API 约定](https://docs.coinmetrics.io/api)
   - 免费非商业 API 不需密钥，说明分页、UTC 时间和限速。
   - 采用：原始响应保存在 Git 外，记录请求、获取时间、SHA-256 与 catalog 覆盖。
   - [时间戳约定与修订 FAQ](https://docs.coinmetrics.io/resources/faqs)说明 UpperCamelCase 日频记录覆盖从时间戳开始的完整日区间，且部分 reference-rate 历史会重算；因此月末记录按次日可用，历史只称当前版本 replay。

3. [Coin Metrics：Hash Rate](https://docs.coinmetrics.io/asset-metrics/mining/hashrate)
   - 哈希率由难度与出块间隔估计，不是直接观测。
   - 采用：30 日均值的同比增长只作网络安全/投入状态修正。
   - 排除：不把矿工投入或生产成本当价格硬底。

4. [Hayes：A Cost of Production Model for Bitcoin](https://arxiv.org/abs/1805.07610) 与 [The Price and Cost of Bitcoin](https://arxiv.org/abs/2204.13102)
   - 支持生产成本和价格存在经济联系，也显示价格可反向驱动算力/成本。
   - 采用决策：生产成本模型只作为被排除的替代解释，不进入首轮价格锚。

5. [Metcalfe 扩散估值模型](https://doi.org/10.1016/j.econlet.2018.02.007) 与 [样本外加密估值模型检验](https://doi.org/10.3390/jrfm17100443)
   - 网络采用模型可高拟合价格水平，但非平稳共同趋势与样本外收益能力是主要风险。
   - 采用决策：排除地址平方、时间幂律、stock-to-flow 和直接美元价回归。

6. [Grobys、Näsman、Sandretto：MVRV cycle strategy](https://doi.org/10.1016/j.ribaf.2026.103486)
   - 提供固定 MVRV Z-score 周期规则的外部候选。
   - Halpha 已独立复现出顶部阈值跨周期不稳定；本研究改为条件分位数，不再扫描固定阈值。

## 宏观、流动性与制度状态

7. [Liu 与 Tsyvinski：Risks and Returns of Cryptocurrency](https://www.nber.org/papers/w24877)
   - 较早样本中，加密自身动量和注意力比传统资产/宏观因子更稳定。
   - 采用：价格状态是必要基准；宏观块必须证明增量，不能先验主导估值。

8. [纽约联储：The Bitcoin–Macro Disconnect](https://www.newyorkfed.org/research/staff_reports/sr1052.html)
   - 2017–2022 的宏观新闻事件影响多数不稳定。
   - 采用：不人工编码 FOMC/CPI 利多利空，宏观变量只作连续市场状态。

9. [IMF：Crypto Cycle and US Monetary Policy](https://www.imf.org/-/media/Files/Publications/WP/2023/English/wpiea2023163-print-pdf.ashx)
   - 2020 年后加密与全球风险资产和美国货币政策联系增强。
   - 采用：预注册 2020 前后分段，要求宏观关系不能只由一个制度期支配。

10. Federal Reserve Board [H.15 Selected Interest Rates](https://www.federalreserve.gov/releases/h15/current/h15.htm)、[H.15 DDP](https://www.federalreserve.gov/datadownload/Choose.aspx?rel=H15) 与 [H.10 Nominal/Real Indexes](https://www.federalreserve.gov/releases/h10/summary/default.htm)
    - 采用：H.15 日度 10 年 TIPS constant-maturity yield 与 H.10 日度 nominal broad dollar index 的 90 日变化。
    - 可得性：H.15 日度观察滞后 1 个 UTC 日、H.10 日度观察滞后 7 个日历日后才进入面板；这是偏保守的发布近似。
    - 限制：下载文件是 2026-07-23 冻结的当前版本历史，不等同于完整历史 vintage；H.10 权重和历史值可能调整，因此只能称 sequential replay。
    - 持久性：Federal Reserve 已公告 DDP build/package 入口准备退役；本研究将原始 CSV、下载时点和哈希视为不可替代快照，并记录官方 XML 作为未来迁移入口，而不假定重新下载字节相同。

11. [ALFRED real-time period](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html) 与 [vintage dates](https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html)
    - 说明经济数据会修订，今天下载的历史不等于当时已知值。
    - 采用决策：没有 API key/vintage 快照时，NFCI、M2、WALCL 等不进入主预测门。

12. [Coin Metrics：Stablecoin current supply](https://docs.coinmetrics.io/asset-metrics/supply/ser)
    - 采用：USDT+USDC 市值供给增长只在真实覆盖期做卫星消融。
    - 限制：gross supply 不是净法币流入，也不是必然购买 BTC 的现金。

13. [Griffin 与 Shams：Is Bitcoin Really Untethered?](https://doi.org/10.1111/jofi.12903) 与 [Lyons、Viswanath-Natraj：What Keeps Stablecoins Stable?](https://www.nber.org/papers/w27136)
    - 对稳定币发行的价格推动、需求响应与套利机制给出不同解释。
    - 采用：稳定币只作为待证修正变量，不赋予单向因果。

14. [BIS：Crypto trading and Bitcoin prices](https://www.bis.org/publ/work1049.htm)
    - 价格上涨可驱动零售采用，提示活跃度和关注度高度内生。
    - 采用决策：不把地址/下载/项目关注量当独立价值锚。

15. [Dallas Fed/BIS：Cryptocurrency Market Reactions to Regulatory News](https://www.dallasfed.org/~/media/documents/institute/wpapers/2020/0381.pdf)
    - 法律地位和监管新闻可产生市场反应，但事件选择和跨法域比较复杂。
    - 采用：政策只预留客观事件/生效状态层，不进入首轮监督模型。

16. [Federal Reserve：Crypto ETPs liquidity and NAV premium](https://www.federalreserve.gov/econres/notes/feds-notes/crypto-etps-an-examination-of-liquidity-and-nav-premium-20250328.html)
    - 现货 ETP 自 2024 年才形成显著样本。
    - 采用决策：ETF 只作当前/未来需求层，不回填旧周期；不用 AUM 变化冒充流量。

## 概率预测、评估与时间依赖

17. [Koenker 与 Bassett：Regression Quantiles](https://doi.org/10.2307/1913643) 与 [scikit-learn QuantileRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.QuantileRegressor.html)
    - 分位数回归直接最小化 pinball loss；scikit-learn 实现带 L1 正则。
    - 采用：可解释线性核心，只允许三个预注册 alpha，并全目标共享选择。

18. [scikit-learn GradientBoostingRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.GradientBoostingRegressor.html) 与 [quantile interval example](https://scikit-learn.org/stable/auto_examples/ensemble/plot_gradient_boosting_quantile.html)
    - 成熟实现支持 `loss="quantile"`，官方示例同时警示测试区间会欠校准。
    - 采用：唯一浅层非线性挑战者，固定小搜索；不能以训练覆盖率证明有效。

19. [Gneiting 与 Raftery：Strictly Proper Scoring Rules](https://doi.org/10.1198/016214506000001437) 与 [Bracher 等：Weighted Interval Score](https://doi.org/10.1371/journal.pcbi.1008618)
    - proper score 同时约束校准和尖锐度；WIS 可由有限分位数计算。
    - 采用：WIS 是唯一模型选择主指标，覆盖率与宽度为必要诊断。

20. [Tashman：Out-of-sample tests of forecasting accuracy](https://doi.org/10.1016/S0169-2070(00)00065-0)
    - 支持 rolling-origin/expanding-window 评价。
    - 采用：逐月前进预测，不用随机 K-fold。

21. [Hansen 与 Hodrick：overlapping observations](https://doi.org/10.1086/260910) 与 [Diebold–Mariano](https://doi.org/10.1080/07350015.1995.10524599)
    - 长期重叠目标会使损失差高度序列相关。
    - 采用：训练标签成熟门、非重叠相位与 horizon-length block bootstrap；小样本 p 值不作为唯一证据。

22. [Chernozhukov、Fernández-Val 与 Galichon：Quantile and Probability Curves Without Crossing](https://doi.org/10.3982/ECTA7880)
    - 单调重排可处理分位数交叉。
    - 采用：保留原始交叉率，再作固定排序重排，不按结果选择修复。

23. [Timmermann：Forecast Combinations](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=878546)
    - 小样本中估计最优组合权重常受估计误差影响。
    - 采用：固定等权组合，不学习权重。

24. [Romano、Patterson 与 Candès：Conformalized Quantile Regression](https://proceedings.neurips.cc/paper_files/paper/2019/hash/5103c3584b063c431bd1268e9b5e76fb-Abstract.html) 与 [Adaptive Conformal Inference](https://arxiv.org/abs/2106.00170)
    - conformal 可校准区间，但标准保证依赖交换性；漂移/重叠下只能谨慎解释。
    - 采用决策：只有固定基础模型先通过信息门，才可用滚动 conformal 作校准层；不能以加宽区间挽救无预测力模型。

25. [Deribit DVOL methodology](https://insights.deribit.com/exchange-updates/dvol-deribit-implied-volatility-index/)
    - DVOL 是固定 30 日前瞻波动率，不给 6/12/18 月方向或路径极值。
    - 采用决策：期权只保留为未来外部基准；没有历史同期完整曲面时不进入回放。

## 明确未采用

- 固定 MVRV/MVRV-Z 顶底阈值、NUPL 与 MVRV 重复、多个年龄带堆叠；
- 自制全球 M2、把 `WALCL-TGA-RRP` 称为全球流动性；
- 人工政策情绪、全球法规新闻计数、ETF AUM 流量；
- 直接美元价回归、power law、stock-to-flow、固定减半曲线；
- HMM/Markov 平滑状态、EVT、深度学习、Bayesian MCMC、学习型组合权重；
- 用今天的期权曲面、地址标签或修订宏观序列回填过去。
