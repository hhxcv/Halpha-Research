# 来源

访问日期：`2026-07-24`。本目录只保存来源和规则筛选，不保存 Halpha 市场数据或经济结果。

## 主要支持来源

1. Kumar, S. (2022), *Turn-of-the-month effect in cryptocurrencies*,
   *Managerial Finance*, 48(5), 821–829.
   - DOI：<https://doi.org/10.1108/MF-02-2022-0084>
   - 出版方摘要与脚注镜像：
     <https://www.sciencedirect.com/org/science/article/abs/pii/S0307435822000386>
   - 样本：2015-08 至 2021-08，BTC、ETH、LTC。
   - 报告 BTC TOM 正向且策略年化相对 buy-and-hold 多 `21.77%`。
   - 网页脚注称累计策略回报 `18019.44%`、buy-and-hold `17693.38%`，假设每笔
     `0.30%` break-even 成本，并称 `1.00%` 时定性结论不变。
   - 限制：同一论文完成发现、检验和策略报告；没有独立发表后区间，也没有逐期成本后
     终值、回撤和换手账本。

2. Lakonishok, J. and Smidt, S. (1988), *Are Seasonal Anomalies Real? A Ninety-Year
   Perspective*, *Review of Financial Studies*, 1(4), 403–425.
   - DOI：<https://doi.org/10.1093/rfs/1.4.403>
   - 提供传统 `(-1,+3)` 定义，即月末最后交易日至随后三个交易日。
   - 它研究传统股票，不直接证明 24/7 BTC 的执行或盈利。

## 直接反证和不稳定性来源

3. Vasileiou, E. (2023), *Is the turn of the month an anomaly on which an investment
   strategy could be based? Evidence from Bitcoin and Ethereum*,
   *International Journal of Banking, Accounting and Finance*, 13(3), 388–402.
   - DOI：<https://doi.org/10.1504/IJBAAF.2023.129336>
   - SSRN：<https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4230561>
   - 出版方摘要：
     <https://www.inderscience.com/info/inarticle.php?artid=129336>
   - 扫描多个四日月内窗口，而不是预先只检验标准 `(-1,+3)`。
   - 摘要明确表示 TOM 策略并不总能超过 buy-and-hold；建议的杠杆或延长窗口尚待后续
     研究，不能当作已验证结果。
   - SSRN PDF 入口在本次访问中返回 403/重定向，未把不可独立取得的全文内容作为证据。

4. Can Ergün, Z. (2024), *Calendar Anomalies in NFT Coins*,
   *Journal of Research in Economics, Politics & Finance*, 9(1), 43–60.
   - DOI：<https://doi.org/10.30784/epfad.1393529>
   - 开放 PDF：<https://dergipark.org.tr/en/download/article-file/3549002>
   - 数据：2019-10-30 至 2023-10-19，Yahoo Finance 日收盘价；论文说明日界为 UTC。
   - 表 10 的 dummy 在月末最后一天和下月连续三天为 1。
   - BTC TOM 系数 `-0.002927`，z 值 `-1.088011`；只有 STX 显著为正。
   - 作者据此指出此前 BTC TOM 异常在较近期已经减弱。

5. Kaiser, L. (2019), *Seasonality in cryptocurrencies*, *Finance Research Letters*,
   31, 232–238.
   - DOI：<https://doi.org/10.1016/j.frl.2018.11.007>
   - 对所研究加密资产没有发现一致且显著的 TOM 证据。

6. Qadan, M., Aharon, D. Y. and Eichel, R. (2022), *Seasonal and calendar effects
   and the price efficiency of cryptocurrencies*, *Finance Research Letters*, 46, 102354.
   - DOI：<https://doi.org/10.1016/j.frl.2021.102354>
   - 在多类日历效应中报告 BTC TOM，但样本到 2020，仍不是 Kumar 发表后的独立时期。

## 来源结论

标准规则可以定义，官方 BTC 日频数据也可获得；阻断点是经济现象的近期稳定性和独立
验证，而不是技术可触达率。当前选择结论为：

`NO_GO_EXTERNAL_STABILITY_BEFORE_CHECKPOINT`

