# Core BTC staking 协议与恢复只读审查

```yaml
review_conclusion: CONDITIONAL_GO_TO_OFFLINE_SOURCE_AND_TESTNET_RECOVERY_PREFLIGHT_ONLY
capital_bearing_validation: NO_GO
wallet_node_account_action: NONE
```

## 本金语义

canonical staking transaction 把 BTC 放在 Bitcoin P2SH/P2WSH CLTV UTXO 中，不
包装、不桥接，也不进入 Core 合约。当前未发现 validator 状态关联的 Bitcoin
花费分支；validator 被 slash/jail 时，delegator 损失的是 CORE reward，而不是
canonical script 中的 BTC principal。

但“无 slash”有严格前提：逐字节验证完整 redeem script。当前
[`BitcoinStake.delegate`](https://github.com/coredao-org/core-genesis-contract/blob/fffcb020eed582daaf60796775eda857ab7705e7/contracts/BitcoinStake.sol#L163-L205)
只检查 script 以 4-byte locktime 和 `OP_CLTV` 开头；
[`_parseVout`](https://github.com/coredao-org/core-genesis-contract/blob/fffcb020eed582daaf60796775eda857ab7705e7/contracts/BitcoinStake.sol#L500-L545)
只核对 P2SH/P2WSH output 与脚本哈希。Core 合约不保证尾部一定只有 owner
pubkey/pubkey-hash。错误或恶意构造器可加入第三方分支或不可满足条件。

因此不能只信 portal 显示的 staking address。离线资格验证必须确认：

```text
<expected timestamp> CLTV DROP DUP HASH160 <expected owner pkh>
EQUALVERIFY CHECKSIG
```

以及 output hash、derivation path、seed/hardware backup、txid 和 redeem script
的一致性。[BIP-65](https://bips.dev/65/) 只保证脚本语义，不保证网页替用户构造了
正确脚本。

## 故障边界

- relayer 漏报会造成 BTC 已锁但未正常登记或没有 reward；用户可自行向 Core
  提交，但需要控制 reward address 和支付 gas；
- Core/relayer 长期不可用不改变 canonical UTXO 到期后的 Bitcoin-only 花费
  条件，但 reward 可能丢失；
- 到期不会自动返还，本金留在 staking address 且不再计息，必须主动构造和广播
  redeem transaction；
- 当前 Ledger 路径只支持部分型号、主账户、Native SegWit 和指定 Core app。
  官方 FAQ 已记录原地址、账户或 app 错配导致赎回失败；
- 不能把专有 portal/Core app 当唯一恢复路径，必须在 Bitcoin Testnet4 验证
  标准 PSBT 后备恢复。

## 审计覆盖

- [2024 BTC Staking assessment](https://www.halborn.com/audits/coredao/coredao---btc-staking---assessment-f949a2)
  固定旧 `eaf4a64`，主要是 PledgeAgent/BtcLightClient/BitcoinHelper，不覆盖当前
  Fusion 架构全貌；
- [2025 BTC Hardfork assessment](https://www.halborn.com/audits/coredao/coredao---btc-hardfork---enhancement--update-7089ae)
  包含 BitcoinStake/BitcoinAgent/StakeHub/BtcLightClient，但只审查固定
  `551393b..c439750` 的变更并假定既有逻辑正确；当前观察 master
  `fffcb02` 更晚，尚未建立部署 bytecode、源码和审计 commit 的精确映射；
- [BTC Staking Tools assessment](https://www.halborn.com/audits/coredao/coredao---btc-staking-tools---assessment-28d9ae)
  覆盖工具问题，但当前公开 CLI 仍接受命令行裸私钥、无测试、保留旧网络配置并
  明确只供教育/测试；
- 本轮未找到当前 staking portal 或 Ledger Core app 可复核的公开源码与审计。
  这不是“不安全”的证明，但不足以支持资金承载。

## 允许继续研究的条件

该机制值得在一个具有真实 CORE 现货路径的新 checkpoint 下继续做来源研究，因为
canonical principal 的第三方花费面显著小于托管/包装方案。但在任何 Demo 前必须：

1. 按历史 block 把主网 system bytecode 映射到公开、审计过的源码；
2. 离线独立重建和校验 staking transaction 的每个字节；
3. 在 Bitcoin Testnet4 完成 portal/Core 不可用时的到期 PSBT 恢复；
4. 证明 Ledger seed/derivation 存在标准恢复后备路径；
5. 历史重建 validator、commission、active/jail/slash 和 reward；
6. 用实际 CORE→BTC 路径计算净 terminal BTC。

任一项失败即保持 `NO_GO_TO_CAPITAL_BEARING_VALIDATION`。
