# 来源记录

核查日期：`2026-07-23`

本文件只记录 prior art、合约语义、链上身份、转换来源、成本与风险材料。没有读取 BTC 行情，
没有计算策略收益。

## Aave 机制与用户约束

1. Aave introduction  
   https://aave.com/help/aave-101/introduction-to-aave  
   供应者提供资产、取得 aToken，利息随供需动态累积。

2. Supply tokens  
   https://www.aave.org/help/supplying/supply-tokens  
   核对 supply、aToken 与供应利率的用户语义。

3. Withdraw tokens  
   https://aave.com/help/supplying/withdraw-tokens  
   核对 withdraw 受未借出流动性限制。

4. Aave app terms  
   https://aave.com/legal/app/terms-of-service  
   核对合约、第三方、流动性、链、预言机和可能全部损失等边界；审计不是无损保证。

## Aave WBTC 收益、cap 与覆盖证据

1. WBTC parameter adjustments（2024）  
   https://governance.aave.com/t/arfc-chaos-labs-risk-parameter-updates-wbtc-parameter-adjustments/19118  
   报告 Ethereum WBTC supply APY 约 `0.04%`，并说明借款需求和供应收益低。

2. WBTC transition risk discussion（2024）  
   https://governance.aave.com/t/arfc-adjusting-wbtc-parameters-to-address-bitgo-transition-risks/19096  
   核对 Aave 社区对 WBTC 托管迁移风险的正式讨论。

3. Umbrella coverage expansion（2025）  
   https://governance.aave.com/t/arfc-umbrella-coverage-expansion/23224  
   WBTC 表中 Total APY 与 Umbrella APY 相差约 `0.03%`；脚注说明 Aave APY 为一年平均值。
   同一材料显示覆盖不是无条件覆盖全部 WBTC borrow exposure。

4. WBTC supply-cap update（2026-06-01）  
   https://governance.aave.com/t/risk-stewards-supply-cap-increases-on-aave-v3-2026-06-01/25017  
   核对 supply cap 可以接近耗尽并阻止新增供应。

## 合约、地址与版本

1. Aave V3 Ethereum WBTC activation proposal 147  
   https://governance-v2.aave.com/governance/proposal/147/

2. 固定 Aave address-book commit `21004a8871ca774b8da27114cbbd74931f3a436f`  
   https://github.com/aave-dao/aave-address-book/blob/21004a8871ca774b8da27114cbbd74931f3a436f/src/AaveV3Ethereum.sol

3. Aave V3 core fixed commit `782f51917056a53a2c228701058a6c3fb233684a`  
   ReserveLogic:  
   https://github.com/aave/aave-v3-core/blob/782f51917056a53a2c228701058a6c3fb233684a/contracts/protocol/libraries/logic/ReserveLogic.sol  
   AToken:  
   https://github.com/aave/aave-v3-core/blob/782f51917056a53a2c228701058a6c3fb233684a/contracts/protocol/tokenization/AToken.sol  
   ScaledBalanceTokenBase:  
   https://github.com/aave/aave-v3-core/blob/782f51917056a53a2c228701058a6c3fb233684a/contracts/protocol/tokenization/base/ScaledBalanceTokenBase.sol

4. Current Aave V3 Origin validation/configuration references  
   https://github.com/aave-dao/aave-v3-origin/blob/main/src/contracts/protocol/libraries/logic/ValidationLogic.sol  
   https://github.com/aave-dao/aave-v3-origin/blob/main/src/contracts/protocol/pool/PoolConfigurator.sol

5. Aave protocol subgraphs  
   https://github.com/aave/protocol-subgraphs  
   仅用于交叉核验。余额是 indexing-time snapshot，需要格式化，不作为精确 terminal balance
   的唯一来源。仓库许可为 AGPL-3.0。

6. Ethereum gas  
   https://ethereum.org/developers/docs/gas/  
   实际成本应来自 receipt 的 `gasUsed × effectiveGasPrice`，再按当时可执行 ETH/BTC 路径折算。

地址簿许可为 MIT。旧 `aave-v3-core` 固定代码的 BSL 1.1 Change Date 为 `2023-01-27`、
Change License 为 MIT；实际历史解释仍需按区块绑定代理 implementation 和对应源码。当前 Origin
有自己的许可条件，不能把一个版本的源码无差别套用到全部历史。

## 本轮只读链上身份核对

通过两个公共 Ethereum archive RPC 对关键 storage/区块查询做交叉核验；未保存市场结果，
未发送交易。

```yaml
chain_id: 1
pool: 0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2
pool_configurator: 0x64b761D848206f447Fe2dd461b0c635Ec39EbB27
wbtc: 0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599
wbtc_decimals: 8
aethwbtc: 0x5Ee5bf7ae06D1Be5997A1A72006FE6C607eC6DE8
initial_variable_debt_token: 0x40aAbEf1aa8f0eEc637E0E7d92fbfFB2F26A8b7B
initial_rate_strategy: 0x24701A6368Ff6D2874d6b8cDadd461552B8A5283
reserve_initialized_block: 16496800
reserve_initialized_block_hash: 0x3c2c667bbaf71c8464614664ae575542768e04f2b7666d1c64f9fb118e059411
reserve_initialized_utc: 2023-01-27T07:56:47Z
reserve_initialized_tx: 0x55440835991ceffab06a1f33871ca2a629d99d6fa73a223e46cc10049a374113
```

公共 archive RPC 当前能够返回 2023 历史 call、logs 和 EIP-1967 storage，但它们是第三方接口，
没有本研究可依赖的永久 SLA。若曾进入正式重演，必须：

- 保存逐请求原始响应、请求参数、区块 hash 与 SHA-256；
- 至少双源对账或使用受控 archive node；
- 逐区块绑定 Pool、aToken implementation 与 codehash；
- 冻结 block-end 或交易内顺序，不把同一块末状态用于块内更早动作；
- 按实际版本执行 ray 舍入、reserve flags、cap 和 available-liquidity 检查。

本题已被成本、尾险和完整路径来源门否决，因此没有继续构建该数据集。

## WBTC 转换、托管与公开数据

1. Mint/burn mechanism  
   https://docs.wbtc.network/how-wbtc-works/mint-burn-mechanism  
   核对 approved merchant、KYC、BTC 确认、custodian mint、Ethereum 确认和 BTC 释放路径。

2. BTC to WBTC  
   https://docs.wbtc.network/using-wbtc/how-to-convert-btc-to-wbtc

3. WBTC to BTC  
   https://docs.wbtc.network/using-wbtc/how-to-convert-wbtc-to-btc

4. Merchant directory  
   https://wbtc.network/merchants

5. Wrapped Tokens whitepaper  
   https://www.wbtc.network/assets/wrapped-tokens-whitepaper.pdf  
   核对 custodian/merchant 角色与费用存在；不提供统一历史用户费率。

6. WBTC Open API v1  
   https://docs.wbtc.network/resources/api-reference  
   current/best-effort 聚合接口；可用于 mint/burn/PoR 核对，不含逐用户转换价差、费用、账户层级、
   结算延迟和不可变 PIT 条款。

7. WBTC multi-jurisdictional custody announcement  
   https://www.bitgo.com/en-eu/resources/blog/bitgo-to-move-wbtc-to-multi-jurisdictional-custody-to-accelerate-global/

8. BitGo SEC filings  
   https://www.sec.gov/Archives/edgar/data/1740604/000162828025050721/bitgoholdingsincs-1a.htm  
   https://www.sec.gov/Archives/edgar/data/1740604/000162828025058587/bitgoholdingsincs-1a3.htm  
   核对跨司法辖区密钥、监管、运营、admin key、合约漏洞和资产不可访问风险。

9. WBTC Ethereum token contract/explorer  
   https://etherscan.io/token/0x2260fac5e5542a773aa44fbcfedf7c193bc2c599

proof-of-reserves 和聚合 mint/burn 不能替代某一用户的兑换成本、法律受偿与及时退出证据。

## 可触达率

| 所需证据 | 当前可触达率 | 判定 |
|---|---:|---|
| Aave Pool/WBTC/aWBTC 身份与 activation | 高 | 可按固定区块核对 |
| normalized income、scaled balance、ray 舍入 | 高 | 固定版本后可重演 |
| 历史代理 implementation/codehash | 中 | archive RPC 可查，但需自行固化与双源 |
| reserve flags、cap、available liquidity | 中高 | 链上可查，仍需交易内时点合同 |
| 原生 BTC↔WBTC 统一零售费率与价差历史 | 缺失 | 完整 terminal BTC 不可唯一计算 |
| merchant/CEX 账户资格、限额、SLA、失败历史 | 缺失/账户特定 | 不能假设可执行 |
| wrapper/protocol 尾部损失概率 | 不可由短史识别 | 不能以“未出事”置零 |
| 收益覆盖完整成本和尾险 | 极低 | 官方收益量级已触发停止门 |

## 未发生

- 没有 BTC/WBTC 价格或收益回测；
- 没有下载完整链上历史或构建 checkpoint；
- 没有钱包、approve、supply、withdraw、mint、burn 或交易所动作；
- 没有 Demo、真实账户、资金或订单操作；
- 没有产品或 L4 当前事实变更。
