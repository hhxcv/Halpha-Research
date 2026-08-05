# 来源与适用边界

访问日期：2026-07-30。文中时间统一换算为东八区（UTC+8）。

## MYX 身份、原始线索与交叉核验

- MYX Finance 官方 tokenomics：<https://myxfinance.gitbook.io/myx/protocol/tokenomics>
  - 固定总量和分配语义；分配地址、vesting 与当前自由流通量仍需按历史区块独立解析。
- BscScan token 页面：<https://bscscan.com/token/0xD82544bf0dfe8385eF8FA34D67e6e4940CC63e16>
- DexScreener token pairs API：<https://api.dexscreener.com/token-pairs/v1/bsc/0xD82544bf0dfe8385eF8FA34D67e6e4940CC63e16>
  - 固定主 MYX/WBNB 池 `0x6eC31Af1Bb9a72aaCEc12E4dED508861b05F4503`；当前 API 不是历史 holder 证据。
- 原始六钱包分析帖：<https://x.com/ai_9684xtpa/status/1952678986116722966>
  - 发布时间 `2025-08-05 18:32:03+08:00`；提供六个完整地址、2,240 笔和 672 万 MYX 的公开主张。
- PANews 转述：<https://www.panewslab.com/en/articles/1d749a5b-af56-40ec-8684-094dca20746c>
- Odaily 转述：<https://www.odaily.news/en/newsflash/441942>
- 正确共同收件地址的 Bitget 关系交叉证据：
  - PolygonScan 地址页：<https://polygonscan.com/address/0x0303e4fe3d5a3d4f225e7690f038786648657b2b>
  - Base 上 Bitget 3 向该地址转账：<https://basescan.org/tx/0xcc29c19479956714d8eac3b942bf7e19dc9e1336cc889f9aa24fcd9f360b33f1>
  - BSC 上该地址向 Bitget 6 转 MYX：<https://bscscan.com/tx/0x37edc287de7462a66eb7a26f197633de4de8fa7322293d6df5a5ca2cc1e51209>

Explorer 标签可以支持“与 Bitget 充值体系有关系”的判断，但地址可能是用户专用 deposit endpoint，不等于由交易所或项目方受益控制。

另有 100 个新钱包领取 MYX 空投的 Bubblemaps 案例。它发生在另一时段、使用另一地址集合，不能与本研究六钱包的后续建仓案例合并：
<https://finance.sina.com.cn/blockchain/roll/2025-09-10/doc-infpytxp9555913.shtml>

## COAI 身份、原始线索与反解释

- ChainOpera 官方 tokenomics：<https://paper.chainopera.ai/tokenomics-and-protocol-design/coai-tokenomics>
- BscScan token 页面：<https://bscscan.com/token/0x0a8d6c86e1bce73fe4d0bd531e1a567306836ea5>
- Bubblemaps 原始 X 主帖：<https://x.com/bubblemaps/status/1978865917552660795>
  - 发布时间 `2025-10-17 00:49:34+08:00`。
- Bubblemaps 官方博客摘要：<https://blog.bubblemaps.io/from-cex-liquidations-to-dex-liquidations/>
  - 称 60 钱包在 `2025-03-25 约 19:00+08:00` 从 Binance 同额得到 1 BNB，之后执行大量 Binance Alpha 自动化交易。
- Bubblemaps LinkedIn 线程：<https://www.linkedin.com/posts/bubblemaps_breaking-one-entity-controls-half-of-the-activity-7384631621204901888-hE90>
- BeInCrypto 报道：<https://beincrypto.com/coai-wallets-bubblemaps-analysis/>
  - 明确写出 Bubblemaps 没有建立这些钱包与 ChainOpera 核心团队的直接联系。
- 外部套利/量化团体反解释：<https://t.signalplus.com/crypto-news/detail/on-chain-coai-alpha-arbitrage-quant-group>
  - 二手转述链上分析者余烬的判断：这些地址长期跨数百 Alpha 代币交易，更符合外部套利/量化团体。原始地址清单仍不可得，因此本研究把它当反解释，不当独立事实。

## 方法与研究

- Bubblemaps V2 工作原理：<https://wiki.bubblemaps.io/bubblemaps-v2/how-does-it-work>
  - 默认显示 Top 250 holder 和直接 token transfers；会隐藏部分交易所/合约节点；snapshot 时间会改变图。图上的 link 不是共同所有权证明。
- Kamat, *Coordinated Sniper Cohorts on Pump.fun*：<https://arxiv.org/abs/2607.02795>
  - 用首批买家窗口和跨 launch co-occurrence/union-find 检测 1,012 个 persistent cohorts；activity-matched placebo 的买流提升反而更大，直接提示选择偏差与朴素因果解释风险。
- Cernera et al., *Serial Scammers and Attack of the Clones*：<https://arxiv.org/abs/2412.10993>
  - 在 Ethereum/BSC 上用 funding、star/chain 和跨 scam 重复关系识别约 38.4 万个 scammer addresses，支持图模式可规模化，但标签和研究目标不同。
- Torres et al., *Token Spammers, Rug Pulls, and SniperBots*：<https://arxiv.org/abs/2206.08202>
  - 证明 Ethereum/BSC 的 token 创建、rug pull 和 sniper-bot 行为可用大规模链上模式研究。
- Mazorra et al., *Unfair Trades in Decentralized Exchanges*：<https://arxiv.org/abs/2401.11547>
  - 提供 DEX 非公平交易与交易顺序分析背景；不能直接证明持币集群导致 CEX 上的拉升。

Halpha 相邻 UAI 研究已整理更偏市场微结构与 pump-detection 的研究，见：
`research/studies/predictive/2026/uai-multifactor-ignition-signal-source-preflight/sources.md`。

## 数据源契约

- BNB Chain 官方 JSON-RPC：<https://docs.bnbchain.org/bnb-smart-chain/developers/json_rpc/json-rpc-endpoint/>
  - 官方主网公共端点不支持常规 `eth_getLogs`；不应把本研究的 filter 兼容路径设计成产品 SLA。
- Dune BNB decoded logs：<https://docs.dune.com/data-catalog/evm/bnb/decoded/logs-decoded>
- Dune EVM token transfers：<https://docs.dune.com/data-catalog/curated/token-transfers/evm/token-transfers>
- Bitquery BSC 数据：<https://docs.bitquery.io/docs/cloud/bsc/>
- Subsquid EVM API：<https://docs.devsquid.net/subsquid-network/reference/evm-api/>
- Binplorer API：<https://github-wiki-see.page/m/amilabs/Binplorer/wiki/Binplorer-API>
  - 免费公共 key 历史通常仅 30 日，个人免费 key 最多约一年；适合当前 watchlist 辅助，不适合长期完整回填。

本研究没有评价上述付费服务的价格、限流稳定性和法律条款。进入产品前需要一次有凭据的 source bake-off，并固定 point-in-time、reorg、标签版本和缺失语义。

