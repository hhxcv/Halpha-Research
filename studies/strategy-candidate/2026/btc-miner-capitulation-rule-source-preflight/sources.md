# 来源

访问日期：`2026-07-24`。本目录没有下载或检查市场行情。

## 原始规则与正式研究

1. Willy Woo，*Introducing the Difficulty Ribbon, signaling the best times to buy
   Bitcoin*，2019-08-01：
   <https://woobull.com/introducing-the-difficulty-ribbon-the-best-times-to-buy-bitcoin/>
   - 把 difficulty moving-average ribbon 的压缩或转负解释为买入机会。
   - 正文没有唯一数值触发、退出、连续 long/cash 状态、成本或同区间 B&H。

2. Charles Edwards，*Bitcoin Bottom Fishing with Miner Capitulation*，2019-08-05：
   <https://medium.com/capriole/bitcoin-bottom-fishing-with-miner-capitulation-ad693b8a6519>
   - 入场为日 HashRate 在至少三日低于 50 日 SMA 后向上突破，并假定交叉三日后买入。
   - 报告“持有至发表日”的购买结果，并称可更策略性地退出，但没有定义退出规则、同区间
     1×BTC B&H 或成本。

3. Charles Edwards，*Hash Ribbons & Bitcoin Bottoms*，2019-10-30：
   <https://capriole.com/hash-ribbons-bitcoin-bottoms/>
   - 以 1 个月/2 个月 HashRate SMA 恢复交叉识别矿工恢复，再等待 10/20 日价格 SMA 正动量。
   - 报告入场到历史 cycle peak 以及永久持有的结果；cycle peak 不能在当时执行，正文没有退出
     或 long/cash 账本，也没有成本后同区间 B&H。

4. Edwards 的 TradingView 开源 Hash Ribbons 页面：
   <https://www.tradingview.com/script/kT7jIvqv-Hash-Ribbons/>
   - 页面记录首次发布日为 2019-10-30。
   - 2019-11-16 才修复实时数据重绘，并改为使用昨日 HashRate；这说明首次公开版本的实时信号
     语义并非最终语义。
   - 2024-02-06 因 Nasdaq 数据停止更新而把数据源改为 IntoTheBlock；当前代码不能充当 2019 年
     输入版本的不可变身份。

5. King, Dale & Amigó，*Blockchain Metrics and Indicators in Cryptocurrency
   Trading*：
   - 期刊 DOI：<https://doi.org/10.1016/j.chaos.2023.114305>
   - arXiv v1（2024-02-11）：<https://arxiv.org/abs/2403.00770>
   - 论文记录 received 2023-07-11、revised 2023-10-31、accepted 2023-11-22；数据截至
     2022-10-03。
   - 论文用 Quandl/Nasdaq 的 30/60 日均线交叉描述 long/short 信号，并在同一全样本比较
     21 个链上指标和多个调整变体。它没有 point-in-time 发布/修订账本、连续 long/cash 策略
     定义、交易所成交时点、交易成本或同区间 1×BTC B&H。

## 官方指标定义与可重演性

6. Blockchain.com，*Total Hash Rate (TH/s)*：
   <https://www.blockchain.com/explorer/charts/hash-rate>
   - 定义为根据已发现区块数和当前难度估计的过去 24 小时算力；官方同时提示日值受随机出块
     影响。
   - 页面可取得 current-vintage 历史值，但本次未找到历史发布时间、修订版本和 2019 年快照
     档案，不能据此还原原作者每个决策时点实际看到的值。

7. Coin Metrics，*Hash Rate*：
   <https://docs.coinmetrics.io/asset-metrics/mining/hashrate>
   - 对 BTC 给出由 `BlkCnt`、`DiffMean` 等推导的日均 HashRate 明确公式和日频 API。
   - 公式和当前序列可触达，不等于原作者 Quandl/Blockchain.com 序列的 PIT 历史版本；文档没有
     为该 transfer 补齐历史发布 SLA 和供应商修订档案。

8. Glassnode，*Difficulty Ribbon Compression*：
   <https://studio.glassnode.com/charts/indicators.DifficultyRibbonCompression?a=BTC>
   - 官方说明用归一化标准差量化 Difficulty Ribbon 压缩，展示阈值为 `0.05`，低值解释为历史
     买入机会区。
   - 指标没有定义完整入场/退出状态、成本与 B&H；使用该阈值再另配退出仍是新策略设计。

## 当前仓库的直接相关失败

- `research/studies/predictive/2026/btc-hashrate-recovery-next-180d/`
  已固定 Coin Metrics current-vintage 数据身份，并明确记录供应商历史修订和日内发布时点不能
  被还原。该题在不查看任何事件日期或收益前，因 30/60 日恢复事件与独立重叠簇不足而停止。

