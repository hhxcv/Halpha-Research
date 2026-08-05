# 来源与先验

## 直接研究依据

1. James Yae、George Zhe Tian，[Sequential Learning, Asset Allocation, and Bitcoin Returns](https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/576990/George-Tian-NZ_2021.pdf)。
   - 使用 DCC(1,1)-GARCH(1,1) 估计 BTC 与 S&P 500 的动态条件相关性。
   - 报告相关性变化而非水平对下一日 BTC 收益的负向预测，并进行逐日递归样本外预测。
   - 机制是投资者收盘后更新跨资产相关性判断，随后分拆执行组合再平衡；论文也明确原样本忽略了美股收盘与 BTC UTC 日界线约 3–4 小时的错位，本题必须更保守处理。
2. James Yae、George Zhe Tian，[Volatile safe-haven asset: evidence from Bitcoin](https://doi.org/10.1016/j.jfs.2024.101285)，Journal of Financial Stability 2024。
   - 同一学习与资产配置机制的同行评审版本；本题不把论文结论当成 2021 年后仍成立的证明。
3. James Yae、George Zhe Tian，[Out-of-sample forecasting of cryptocurrency returns: A comprehensive comparison of predictors and algorithms](https://doi.org/10.1016/j.physa.2022.127379)，Physica A 2022。
   - 在多类公开变量和预测方法的比较中，相关性变化是唯一有意义的样本外预测变量；简单、机制驱动的稳健回归优于其机器学习集合。
4. Robert F. Engle，[Dynamic Conditional Correlation](https://doi.org/10.1198/073500102288618487)，Journal of Business & Economic Statistics 2002。
   - DCC 的原始方法依据；约束要求相关矩阵合法且 DCC 参数非负、和小于 1。

## 数据与实现依据

5. FRED，[S&P 500 (SP500)](https://fred.stlouisfed.org/series/SP500)。
   - 日频收盘价，通常为美东 16:00 收盘；页面说明 FRED 仅保留十年日历史，数据来自 S&P Dow Jones Indices LLC，并有再分发限制。
   - 当前最终快照不能单独证明某一历史时点实际可见的值。
6. FRED API，[fred/series/observations](https://fred.stlouisfed.org/docs/api/fred/series_observations.html) 与 [Real-Time Periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)。
   - 官方定义 `output_type=4` 为 initial release only，并以 `realtime_start` 表达首次可得日；API 同时明确 `api_key` 为必填。
   - 本题资格探测在无 key 时得到 HTTP 400；ALFRED 的 `SP500` series/download/graph 页面得到 HTTP 404，因此没有形成可执行的 point-in-time 来源。
   - [ALFRED Download Data Help](https://alfred.stlouisfed.org/help/downloaddata) 也定义 initial release 输出；同一无 key 表单协议对 `M1SL` 可达、对 `SP500` 不可达。
7. Binance，[Public Data](https://github.com/binance/binance-public-data)。
   - 官方现货 K 线归档、校验和与时间戳规则；用于形成严格晚于信息时点的 BTC 执行价格和目标。
8. CRAN，[rmgarch 1.4-2](https://cran.r-project.org/package=rmgarch)。
   - 提供 DCC、GO-GARCH 和 Copula-GARCH；本题只资格验证并使用固定的 DCC(1,1)-GARCH(1,1)，不搜索模型家族。
9. R Project，[R for Windows](https://cran.r-project.org/bin/windows/base/)。
   - 隔离研究运行时来源；运行时和包缓存不进入产品依赖。

## 反证与边界

- 外部论文的主要数据止于 2020 年，不能证明 ETF 后、2021–2022 风险资产联动或当前市场结构仍有同样增量。
- 原论文把非交易日间的 BTC 收益合并为一期间，并忽略两个市场的收盘错位；本题的结果只有在保守的可得时点和统一开闭区间下仍成立才有意义。
- 日频预测即使统计成立，也可能被延迟、价差、手续费和换手吞没；这些只能在预测通过后由独立策略研究判断。
