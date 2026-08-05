# 来源

访问与冻结日期：2026-07-30。

## 一手市场与项目来源

- Binance USDⓈ-M Market Data 文档：<https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data>
  - 使用 K 线、mark/index、OI statistics、taker buy/sell volume、global long/short ratio、funding history 与 ticker；
  - Binance 文档说明 OI、basis 和多空/主动量等 futures-data 历史端点通常只提供最近 30 日，不能据此回填完整上市历史。
- Bitget API 文档：
  - Spot candles：<https://www.bitget.com/api-doc/spot/market/Get-Candle-Data>
  - Futures candles：<https://www.bitget.com/api-doc/classic/contract/market/Get-Candle-Data>
  - Funding history：<https://www.bitget.com/api-doc/classic/contract/market/Get-History-Funding-Rate>
  - Open interest：<https://www.bitget.com/api-doc/classic/contract/market/Get-Open-Interest>
  - Long/short：<https://www.bitget.com/api-doc/classic/common/apidata/Position-Long-Short>
- DEX Screener API：<https://docs.dexscreener.com/api/reference>
- UnifAI 官方 token distribution / vesting：<https://docs.unifai.network/tokenomics/distribution-and-vesting/>
- UnifAI 官方 token utility：<https://docs.unifai.network/tokenomics/token-utility/>
- BNB Chain 官方公共 RPC 说明：<https://docs.bnbchain.org/bnb-smart-chain/developers/json_rpc/json-rpc-endpoint/>
  - 官方主网 endpoint 不支持 `eth_getLogs`；因此本研究没有把不完整的链上历史伪装成完整 whale/exchange-flow 特征。

固定 API 响应及其 URL、字节数和 SHA-256 见 `evidence/manifest.json`。仓库市场 universe 中的 Binance 合约身份直接由 `research/market-universe/universe.csv` 读取。

## UAI 临近事件搜索

- CoinMarketCap AI 在 2026-07-25 把当时 UAI 描述为约 `0.33` 附近且没有明确新催化：<https://coinmarketcap.com/cmc-ai/unifai-network/price-analysis/>
- CoinMarketCap AI 的后续汇总保留了 `0.29–0.33` 区间压缩、突破 `0.33` 可能扩大波动的公开技术叙事：<https://coinmarketcap.com/cmc-ai/unifai-network/latest-updates/>
- Coindar 二手事件日历把投资者解锁列为 2026-11-06，而不是本次急涨附近：<https://coindar.org/en/coin/unifai-network/calendar>

搜索没有找到能够独立核实为 2026-07-29 启动原因的官方临近公告。这个结果只表示公开检索未发现，不能证明没有私域传播、未索引消息或非公开协调。

## 业界研究

- Xu & Livshits, *The Anatomy of a Cryptocurrency Pump-and-Dump Scheme*, USENIX Security 2019：<https://www.usenix.org/conference/usenixsecurity19/presentation/xu-jiahua>
  - 对 412 次 Telegram 组织事件做实证，并证明事前市场特征具有筛选信息；年代、场所和标签机制与 2026 年 UAI 不同，不能直接移植精度或收益。
- La Morgia et al., *Pump and Dumps in the Bitcoin Era: Real Time Detection of Cryptocurrency Market Manipulations*：<https://arxiv.org/abs/2005.06610>
  - 重点是用 rush orders / trades count 快速识别已经启动的异常；更接近实时检测，而不是稳定提前数小时预测。
- Nghiem et al., *Detecting cryptocurrency pump-and-dump frauds using market and social signals*, Expert Systems with Applications 2021：<https://doi.org/10.1016/j.eswa.2021.115284>
  - 研究市场与社交特征的目标币预测，但也暴露跨时期漂移与社交资料可得性问题。
- Fantazzini & Xiao, *Detecting Pump-and-Dumps with Crypto-Assets: Dealing with Imbalanced Datasets and Insiders’ Anticipated Purchases*, Econometrics 2023：<https://doi.org/10.3390/econometrics11030022>
  - 强调极端类别不平衡、事前成交异常和阈值选择；适合作为前向告警评价设计参考。
- Karbalaii, *Detecting and quantifying cryptocurrency pump-and-dump dynamics in noisy markets*, 2026：<https://www.inderscience.com/info/inarticle.php?artid=154761>
  - 透明 EWMA/波动率调整框架，并把未匹配告警视为未标注而不是必然假阳性，适合 ground truth 不完整的正例—未标注评价。

## Halpha 内部相邻证据

- `research/studies/predictive/2026/quarter-hour-kline-order-flow-predictability/`：`DOES_NOT_SUPPORT`
- `research/studies/strategy-candidate/2026/quarter-hour-1m-order-imbalance-12h/`：`DOES_NOT_SUPPORT`
- `research/studies/strategy-candidate/2026/btcusdt-one-shot-taker-flow-alignment/`：`DOES_NOT_SUPPORT`
- `research/studies/strategy-candidate/2026/perp-premium-momentum-daily-one-shot-long/`：`DOES_NOT_SUPPORT`
- `research/studies/predictive/2026/binance-usdm-smart-money-signal-forward-value-preflight/`：`INSUFFICIENT_EVIDENCE`

这些问题不否定 UAI 的秒级或 5 分钟事件检测，但共同反对把主动买量、溢价、资金费率或“聪明钱”单独当成稳定方向 Alpha，也反对在没有前向分母时把一次成功告警改写成可交易能力。
