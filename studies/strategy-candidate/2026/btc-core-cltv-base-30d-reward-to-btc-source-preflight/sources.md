# 启封前来源登记

访问日期为 2026-07-24。外部网页和 API 是可变资料；源码必须绑定 commit，链上
system contract 必须绑定 block/codehash。

## 官方机制与奖励

- Self-Custodial Bitcoin Staking Design  
  <https://docs.coredao.org/docs/stake-and-delegate/btc-staking/design>
- How Self-Custodial Bitcoin Staking Works  
  <https://docs.coredao.org/docs/stake-and-delegate/btc-staking/btc-staking-working>
- Self-Custodial Bitcoin Staking Guide  
  <https://docs.coredao.org/docs/stake-and-delegate/btc-staking/stake-btc-guide>
- Redeem and Claim Guide  
  <https://docs.coredao.org/docs/stake-and-delegate/btc-staking/Redeeming-Guide>
- Validator Rewards  
  <https://docs.coredao.org/docs/Node/validator/rewards>
- Validator Overview and Penalties  
  <https://docs.coredao.org/docs/Node/validator/overview>
- Dual Staking Integration Guide  
  <https://docs.coredao.org/docs/stake-and-delegate/dual-staking-integration-guide>

这些来源支持 CLTV、两链协调、每轮奖励、commission、active/jail、base/dual 层和
当前 API 语义；它们不证明历史策略收益。

## 官方 API

- Staking API index  
  <https://docs.coredao.org/docs/api/mainnet-staking-api-docs>
- Current round  
  <https://docs.coredao.org/docs/stakingAPI/mainnet/retrieve-latest-staking-round>
- Validator details  
  <https://docs.coredao.org/docs/stakingAPI/mainnet/retrieve-validator-details>
- Reward rate  
  <https://docs.coredao.org/docs/stakingAPI/mainnet/retrieve-staking-reward-rate>
- Dual staking grade  
  <https://docs.coredao.org/docs/stakingAPI/mainnet/retrieve-current-dual-staking-grade>
- Overall staking data  
  <https://docs.coredao.org/docs/stakingAPI/testnet/retrieve-overall-staking-data-on-core-blockchain>
- Mainnet RPC  
  <https://rpc.coredao.org>

API 只先用于 current schema 和可达性。历史 PIT 能否恢复必须另行证明。

## 固定源码

- Core genesis/system contracts  
  <https://github.com/coredao-org/core-genesis-contract>
  - master HEAD observed:
    `fffcb020eed582daaf60796775eda857ab7705e7`
  - latest public tag observed: `v1.1.11`
  - docs-referenced branch observed:
    `branch_v1.1.12` at
    `7d6e91fdd953f1d0a5626baed4e0fdb9276c4a6a`
- Bitcoin staking transaction sample  
  <https://github.com/coredao-org/btc-staking-tool>
  - main HEAD observed:
    `6fbd21b1b66c89dca313fc9683115b0031201a27`
  - README 明确标为教育/测试用途且不建议生产使用。

本地只读 clone 位于：

```text
<local-temporary-source>
```

## 合约地址

固定源码 `contracts/System.sol` 声明：

```text
ValidatorSet:  0x0000000000000000000000000000000000001000
BtcLightClient:0x0000000000000000000000000000000000001003
CandidateHub:  0x0000000000000000000000000000000000001005
GovHub:        0x0000000000000000000000000000000000001006
StakeHub:      0x0000000000000000000000000000000000001010
BitcoinAgent:  0x0000000000000000000000000000000000001013
BitcoinStake:  0x0000000000000000000000000000000000001014
```

地址固定不表示 bytecode 固定；必须按历史 block 取 code 并绑定升级边界。

## 奖励兑换与价格

- Binance Spot REST API  
  <https://developers.binance.com/en/docs/products/spot/rest-api>
- 预定 symbol: `COREUSDT`, `BTCUSDT`

checkpoint 前尚未请求 symbol metadata、klines 或价格。若 `COREUSDT` 不存在、
历史不足或 Core network deposit/transfer 的 PIT 状态不可验证，本题不换事后更优
场所。

## 既有研究与采用边界

官方资料称 BTC staking 于 2024-04 上线，并披露过 TVL、ETP APY 和 dual-staking
高收益层。这些是 prior art 与 adoption 线索，不是独立回测。Halborn 的公开
BTC Staking assessment 固定在旧 commit `eaf4a64`，scope 包括旧
`PledgeAgent/BtcLightClient/BitcoinHelper`；除非能证明覆盖当前
`BitcoinStake/BitcoinAgent/StakeHub` 版本，否则不能把它当作当前完整审计。

## 启封后保存的响应

有界探针获取时间为 `2026-07-24T03:19:34.644917Z`。原始响应和完整 manifest
位于 `evidence/`。

- staking round SHA-256:
  `fbf18de79cb5dc7c14c2892f7b60520caccab94bd7870804326d2bd00b9e80d8`
- validators SHA-256:
  `64c623b9baa49ef46ceb217a54c1d4f7a562a9435b4bd35b7640d86c58414684`
- overall staking SHA-256:
  `afdccd2f04eaaeb2eac9633f051539b9f2546578e4d50c3bc7dd85103faf64f9`
- dual-staking grades SHA-256:
  `aed87b571bded4a8edda0170de51e752475ac12338f281de04790d15b3ad4f9f`
- Binance COREUSDT error SHA-256:
  `882fbec4a8b18dbba2b41cf9b2c93512b35d0a28c3a4961892d2419946857b9b`
- Binance BTCUSDT metadata SHA-256:
  `79b569a04607cb6f05e2bd4b50737390ef27f5fd037a4a99636040be3c8c6400`
- Core RPC current code batch SHA-256:
  `6fe4aa63cf88361d23790220d40e166d1c276af3900ceb5faa6737b29eb66bd4`

`COREUSDT` 返回 HTTP 400 / invalid symbol，触发预注册停止。未开启 reward rate、
历史 reward/log、kline 或价格。
