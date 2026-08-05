# 来源与筛选依据

访问日期：2026-07-23。

1. Shanaev, S., Vasenin, M. and Stepanov, R. (2023), *Turn-of-the-candle effect in bitcoin returns*, Heliyon 9, e14236。
   - [期刊全文（PubMed Central）](https://pmc.ncbi.nlm.nih.gov/articles/PMC10015199/)
   - [DOI](https://doi.org/10.1016/j.heliyon.2023.e14236)
   - 使用七家交易所 1 分钟 K 线，样本截至 2021-12-31；Bitfinex 的样本外检验为 2022-01 至 2022-08。
   - 模拟规则是在每小时第 0、15、30、45 分钟持有 BTC，每天产生极高换手。2021 年 Bitfinex 结果依赖滚动成交量推动账户从新户费率进入零费率等级，并只纳入费率与 Bitcoinity 买卖价差。
   - 未提供逐笔可成交报价、排队优先级、限价单成交概率、延迟、冲击或逆向选择模型；代码和数据仅称可向作者索取。

2. Kim, C. and Hansen, P. R. (2026), *The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictability in Cryptocurrency Futures*, arXiv:2607.09426v2。
   - [arXiv 摘要](https://arxiv.org/abs/2607.09426)
   - [arXiv HTML 正文](https://arxiv.org/html/2607.09426v2)
   - 使用 Binance 官方 USDT 永续 `aggTrades`，六个合约，样本 2021-01-01 至 2024-10-31；样本外期为 2021-07-01 至 2024-10-31，六个月滚动训练、月度重估、训练窗内按时间顺序调参。
   - BTC 的 `Lag + TI28` 首 10 秒方向预测 AUC 为 0.6035、命中率为 57.30%；附录经济量表给出 BTC 样本外按预测方向毛收益 `0.375 bp/次`。
   - 论文明确指出预测成分小于交易成本，标准档 taker/maker 单边费率分别为 `5/2 bp`，边界参考价未必可成交；因此只建议用于调整报价、撤单、延迟提交或流动性供给，而不提供净成本交易策略。
   - arXiv 页面和源码包未提供复现实证分析所需的代码或逐文件数据 manifest；官方原始数据虽可获得，但完整逐笔处理的计算与存储负担很高。

3. [Binance 官方公共市场数据说明](https://github.com/binance/binance-public-data)
   - 说明 USD-M 永续逐笔聚合成交数据的公开归档路径与字段来源。

这些检查只审查已有研究的规则、时点、样本外设计、经济量级与可执行性；没有读取或运行本地 BTC 结果。

