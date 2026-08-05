# 来源登记

## 研究内已有一手证据

- 前一 Core/Binance 来源预检：
  [`../btc-core-cltv-base-30d-reward-to-btc-source-preflight/`](../btc-core-cltv-base-30d-reward-to-btc-source-preflight/)
  - 只复用协议问题、当前 Core schema 和已披露来源缺口；
  - 不复用其失败兑换路径，也不打开其外部策略 outcome。
- Core 官方合约：
  <https://github.com/coredao-org/core-genesis-contract>
- Core BTC staking 设计：
  <https://docs.coredao.org/docs/stake-and-delegate/btc-staking/design>
- Core BTC staking 工作原理：
  <https://docs.coredao.org/docs/stake-and-delegate/btc-staking/btc-staking-working>
- Core system contract 集成说明：
  <https://docs.coredao.org/docs/stake-and-delegate/dual-staking-integration-guide>
- BIP-65：
  <https://bips.dev/65/>

## G1 唯一允许请求的 OKX 来源

- `CORE-USDT` 当前现货 instrument：
  <https://www.okx.com/api/v5/public/instruments?instType=SPOT&instId=CORE-USDT>
- `BTC-USDT` 当前现货 instrument：
  <https://www.okx.com/api/v5/public/instruments?instType=SPOT&instId=BTC-USDT>
- OKX 官方 Public Data / Get instruments 文档：
  <https://www.okx.com/docs-v5/en/#rest-api-public-data-get-instruments>

G1 不允许请求 ticker、order book、trades、candles、账户、fee、currency、deposit、
withdrawal 或 order 接口。

## 后续候选来源（未启封）

- OKX Market Data / Get candlesticks history：
  <https://www.okx.com/docs-v5/en/#rest-api-market-data-get-candlesticks-history>
- OKX Trading Account / Get fee rates：
  <https://www.okx.com/docs-v5/en/#rest-api-trading-account-get-fee-rates>
- OKX Funding Account / Get currencies：
  <https://www.okx.com/docs-v5/en/#rest-api-funding-account-get-currencies>
- OKX 全球现货费率框架：
  <https://www.okx.com/en-gb/help/updates-to-global-fee-framework>
- OKX 现货费用计算规则：
  <https://www.okx.com/en-us/help/trading-fee-rules-faq>
- OKX 充提费用说明：
  <https://www.okx.com/en-us/help/do-i-need-to-pay-fees-for-deposit-and-withdrawal>
- Core 主网公共 RPC：
  <https://rpc.coredao.org>

这些 URL 的登记不等于获准调用。只有 [preregistration.md](preregistration.md) 中前一
来源门通过，且新 checkpoint 明确列出方法、参数与有界范围，才可请求。

G2 最终只阅读了上述 OKX 官方文档，没有调用未启封 endpoint。由于历史充提路径
不可公开重演，后续候选来源保持未启封。

## 来源政策

- 协议和 API 语义只采用官方文档、官方仓库、链上原始数据及审计方原文；
- 二手聚合站只能发现来源，不能证明 reward、价格、fee、listing 或协议语义；
- 保存原始响应，不只保存解析结果；
- 每个请求记录 UTC、URL/请求体哈希、HTTP 状态、字节数与 SHA-256；
- current endpoint 只证明当前 schema/current status，不能回填历史。
