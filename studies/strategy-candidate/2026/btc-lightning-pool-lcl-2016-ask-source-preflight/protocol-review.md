# Pool v0.7.0-beta 协议与恢复审查

## 固定对象

```yaml
pool_tag: v0.7.0-beta
pool_commit: 2b7f263efc135fd2b7daa50370613ede1f8d1209
lnd_tag: v0.19.0-beta
lnd_commit: c52a6ddeb8e596c6f4fcd61382d2a0a0f6ee9abc
review_mode: READ_ONLY_SOURCE_AND_OFFICIAL_DOCS
node_action: NONE
wallet_action: NONE
account_action: NONE
order_action: NONE
```

## 可复核源码位置

### 默认账户版本

- [`poolrpc/trader.proto#L217-L243`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/poolrpc/trader.proto#L217-L243)
  定义 lnd-dependent、legacy、Taproot 和 Taproot v2；
- [`rpcserver.go#L3119-L3162`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/rpcserver.go#L3119-L3162)
  在兼容版本上把默认值选为 `VersionMuSig2V100RC2`。

### 本地恢复分支与版本缺口

- [`poolrpc/trader.proto#L973-L1022`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/poolrpc/trader.proto#L973-L1022)
  定义恢复请求；
- [`rpcserver.go#L1158-L1259`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/rpcserver.go#L1158-L1259)
  实现 full-client 扫描；
- [`rpcserver.go#L1286-L1295`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/rpcserver.go#L1286-L1295)
  表明 false 为 server-assisted、true 为 full-client；
- [`poolscript/script.go#L237-L280`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/poolscript/script.go#L237-L280)
  的 `RecoveryHelper` 只构造 legacy witness script；
- [`account/recovery.go#L21-L46`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/account/recovery.go#L21-L46)
  固定 key window 和 `maxBatchCounter=5000`；
- [`account/recovery.go#L202-L394`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/account/recovery.go#L202-L394)
  调用没有 version 输入的 helper；
- [`account/recovery_test.go#L100-L125`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/account/recovery_test.go#L100-L125)
  和
  [`account/recovery_test.go#L210-L225`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/account/recovery_test.go#L210-L225)
  只构造 `VersionWitnessScript`。

### 文档和 CLI 漂移

- [`cmd/pool/account.go#L861-L935`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/cmd/pool/account.go#L861-L935)
  的 help text 把 `full_client` 的方向写反；
- [官方 Account Recovery 文档](https://docs.lightning.engineering/lightning-network-tools/pool/account_recovery)
  仍称当前只有 auctioneer-assisted 方法受支持。

### Lease 强制与关闭语义

- [`cmd/pool/order.go#L21-L27`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/cmd/pool/order.go#L21-L27)
  与
  [`rpcserver.go#L1545-L1556`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/rpcserver.go#L1545-L1556)
  表明 unknown/legacy 默认仍是 peer-dependent；
- [`order/batch_verifier.go#L376-L400`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/order/batch_verifier.go#L376-L400)
  与
  [`funding/manager.go#L446-L489`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/funding/manager.go#L446-L489)
  说明任一方显式要求时才创建 script-enforced lease；
- [`lnd/rpcserver.go#L2787-L2801`](https://github.com/lightningnetwork/lnd/blob/c52a6ddeb8e596c6f4fcd61382d2a0a0f6ee9abc/rpcserver.go#L2787-L2801)
  只阻止 maker 在 thaw 前发起 cooperative close，force close 分支仍存在；
- [`lnd/input/script_utils.go#L2403-L2464`](https://github.com/lightningnetwork/lnd/blob/c52a6ddeb8e596c6f4fcd61382d2a0a0f6ee9abc/input/script_utils.go#L2403-L2464)
  和
  [`#L2730-L2763`](https://github.com/lightningnetwork/lnd/blob/c52a6ddeb8e596c6f4fcd61382d2a0a0f6ee9abc/input/script_utils.go#L2730-L2763)
  给出 CLTV/CSV 与 revocation 路径。

### 成熟度和待澄清项

- [v0.7.0-beta release](https://github.com/lightninglabs/pool/releases/tag/v0.7.0-beta)
  修复 silent EOF 重连与 pending-channel stream stall；
- [`order/batch_verifier.go#L250-L270`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/order/batch_verifier.go#L250-L270)
  和
  [`order/batch.go#L183-L259`](https://github.com/lightninglabs/pool/blob/2b7f263efc135fd2b7daa50370613ede1f8d1209/order/batch.go#L183-L259)
  是 `NewExpiry` 待上游澄清的相关位置。

## 红队判定

```yaml
capital_bearing_mainnet_validation: NO_GO
offline_regtest_testnet_recovery_qualification: CONDITIONAL_GO
claim_about_confirmed_vulnerability: NONE
claim_about_fund_theft_by_auctioneer: NONE
```

本审查判定的是“恢复与运行证据是否足以承载真实 BTC”，不是宣称已确认安全漏洞。
在默认 Taproot v2 的无服务端恢复得到端到端证据前，不应把“non-custodial”简化成
“seed 足以在任何故障下立即恢复”。
