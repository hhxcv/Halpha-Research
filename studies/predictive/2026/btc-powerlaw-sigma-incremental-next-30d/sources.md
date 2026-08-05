# 来源与采用决定

访问日期：2026-07-23。只列实际影响本题设计的原始或方法来源。

1. [Wüstenfeld：PRESS working paper（SSRN 6447803）](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6447803)
   - 提出以 BTC 相对递归时间幂律趋势的标准化偏离预测多个期限的收益分布，并报告 4 年滚动分位数回归的样本外改善。
   - 限制：未公开可定位的研究代码、冻结环境、原始数据哈希和完整执行语义；若干关键细节无法从公开页面核实。因此本题只复用“sigma 是否有增量信息”这一假设，不声称精确复现。
2. [作者 PRESS 交互方法页](https://janwuestenfeld.github.io/pressmodel/)
   - 确认公开解释、Coin Metrics 数据来源、七分位输出、30 日展示和组合映射。
   - 页面自行说明所谓 log10 `Half-Kelly` 等价于约 1.15 倍自然对数 full Kelly 且仓位上限约 73% 时间生效；这支持把预测与策略严格拆开，不移植其组合结果。
3. [Baquero 与 Menezes：Bitcoin's Power Law: Weak Structure, Strong Forecasts](https://arxiv.org/abs/2605.21316)
   - 发现幂律指数对时间原点 shift 高度敏感，反对把时间幂律解释成不变结构规律；同时报告简单幂律在 12–24 月价格水平预测上可能优于若干基线，而 1–3 月朴素预测更强。
   - 采用：主原点固定 Genesis，同时预注册 ±365 日敏感性；本题只评价 30 日收益分布增量，不用高拟合度证明价值规律。
   - 本地忽略 PDF：`tmp/pdfs/bitcoin-power-law-weak-structure-strong-forecasts.pdf`，SHA-256 `29f3ea1525b6fb2cc47600237c59a25e9e01b3ebc49e7f5d3276eaac7e677304`。
4. [Coin Metrics Community API](https://docs.coinmetrics.io/api)
   - 无需密钥的非商业社区接口；本题保存原始响应、请求 URL、抓取时间和 SHA-256。
5. [Coin Metrics 时间戳与修订 FAQ](https://docs.coinmetrics.io/resources/faqs)
   - UpperCamelCase 日频记录覆盖从时间戳开始的完整日区间；部分 reference-rate 历史可能重算。
   - 采用：日记录按次日可得，证据只称 current-vintage sequential replay，不称历史 vintage 或 untouched confirmation。
6. [Koenker 与 Bassett：Regression Quantiles](https://doi.org/10.2307/1913643) 与 [scikit-learn QuantileRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.QuantileRegressor.html)
   - 使用成熟线性分位数回归和 pinball loss；本题不自研求解器。
7. [Chernozhukov、Fernández-Val 与 Galichon：Quantile and Probability Curves Without Crossing](https://doi.org/10.3982/ECTA7880)
   - 支持预先固定的单调重排；本题同时保留原始交叉率，避免把后处理隐藏成模型改善。
8. [Tashman：Out-of-sample tests of forecasting accuracy](https://doi.org/10.1016/S0169-2070(00)00065-0)
   - 支持 rolling-origin 评价与明确训练标签成熟边界。

