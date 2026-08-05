# Sources

来源访问日期：2026-07-23。

## 原始规则与支持证据

- Capriole, *Hash Ribbons & Bitcoin Bottoms*:
  <https://capriole.com/hash-ribbons-bitcoin-bottoms/>
- King, Dale & Amigó, *Blockchain Metrics and Indicators in Cryptocurrency Trading*:
  <https://arxiv.org/abs/2403.00770>；期刊 DOI
  <https://doi.org/10.1016/j.chaos.2023.114305>
- Coin Metrics HashRate definition:
  <https://docs.coinmetrics.io/asset-metrics/mining/hashrate>

Capriole 在 2019-10-30 明确提出 1/2 月 HashRate SMA 恢复交叉，随后把哈希恢复后首次
10/20 日价格 SMA 转强称为完整 Hash Ribbons 买点。King 等固定为 30/60 日 HashRate
SMA，并报告链上 ribbon 对买入信号有价值；但其样本内模拟、稀疏事件和未独立验证不足
以证明成本后策略。本题只检验前一个哈希恢复组件，不把价格确认组合藏在候选中。

Coin Metrics 的 `HashRate` 是根据区块数量、平均难度等估算的日均网络算力，不是直接
观测；BTC 单位为 TH/s。原始文件同时含 `PriceUSD`，本研究只读这两个字段。

## 强反解释

- Fantazzini & Kolodin, *Does the hashrate affect the bitcoin price?*:
  <https://mpra.ub.uni-muenchen.de/103812/1/MPRA_paper_103812.pdf>

该研究在其样本中发现因果方向主要是价格领先 HashRate，滞后约 1–6 周。这意味着
HashRate 交叉可能只是已经发生的价格恢复的滞后映射。因此本题把固定的 10/20 日价格
恢复事件列为必须战胜的基线；仅“事件后上涨”不算独立网络信息。

## 固定数据身份

- 复用缓存：
  `${HALPHA_RESEARCH_DATA_ROOT}/btc-multifactor-valuation-range/2026-07-23-v3`
- `raw/coinmetrics-btc.json` SHA-256：
  `a3db438f73d903d22a4260be36b85da784e2d3a5f5122b62ea21199b870f874d`
- 父 source manifest SHA-256：
  `2cdd23b899ff2e9c8917a300a1a3cbe205e6e228a977f55dc874416d5fd72310`
- 原始请求覆盖 2010-07-18 至 2026-07-21，连续 5,848 日；URL、获取时间和文件哈希由
  父 manifest 保存。

这是 current-vintage Community API 快照。供应商修订、日内发布时间和早期参考价
可得性无法被历史还原；`t+2` 预测标签降低日期边界风险，但不能把数据升级为 PIT 证据，
也不能视作可执行成交价。本次没有找到同定义、同日历、可固定版本的第二官方 HashRate
序列做事件日稳定性复核，因此结论始终限定于该 Coin Metrics 快照。
