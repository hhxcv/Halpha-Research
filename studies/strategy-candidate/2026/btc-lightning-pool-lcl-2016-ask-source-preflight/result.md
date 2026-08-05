bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# Lightning Pool 2016-block ask 来源预检结果

```yaml
status: NO_GO_TO_CAPITAL_BEARING_VALIDATION
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
offline_recovery_followup: CONDITIONAL_GO_ONLY
historical_counterfactual_backtest: NOT_IDENTIFIED
demo_action: NONE
node_wallet_account_order_action: NONE
candidate_increment: 0
```

## 结论

固定的 `BTC_LIGHTNING_POOL_LCL_2016_BLOCK_ASK_V1` 不进入 Demo、主网节点或任何
资金型验证。它只能进入另行授权的离线、regtest 或 testnet 恢复资格验证；这不是
策略晋级，也不计入“值得实盘前验证”的候选。

停止理由至少有四个彼此独立：

1. **假想 ask 的成交不可重演**：公开 snapshot 只包含已匹配订单。未成交和私有
   密封订单、到达顺序、优先级、历史节点 tier/allowlist、在线状态、失败批次及
   历史逐参与者费用缺失，因而不能反事实重演一个普通 Tier 1 新 ask 的成交率、
   等待时间与 terminal BTC；
2. **直接净边际不足以承担未知成本**：冻结的 `0.30% / 2016 blocks / 0.1 BTC`
   示例按当前 terms 计算，毛 premium 约 `29,998 sats`。扣当前 execution fee 和
   一通道 batch fee 后只余 `19,833 sats`；若采用客户端默认允许的
   `100 sat/vB` batch 上限，只余 `3,722 sats`。这两者都尚未扣账户开改关、
   通道关闭/强关、长期在线节点、硬件、电力、备份、恢复、闲置与安全损失；
3. **当前可见市场不足以证明可重复成交**：首次合规探针的最新 finalized batch
   为 `2026-05-13T00:16:48Z`，在获取时已约 72 天没有更新。当前 open interest
   是聚合状态，不能证明冻结 ask 能成交；
4. **默认账户的无服务端恢复未闭合**：Pool `v0.7.0-beta` 在支持版本的 lnd 上
   默认创建 Taproot/MuSig2 v2 账户，但 `full_client` 本地恢复扫描器只生成
   legacy P2WSH account script，恢复测试也只覆盖 `VersionWitnessScript`。
   因此不能把 seed 加本地扫描视为“auctioneer 消失且 Pool DB 丢失”时默认账户
   已验证的恢复方案。

第 4 项单独即足以否决真实 BTC 验证；前 3 项单独也足以阻止把本题称为可回测且
具保守正净 BTC 下界的策略。

## 合规来源探针保留的事实

- 三个预注册公共 JSON 端点均可读取并已保存原文、UTC 获取时间和 SHA-256；
- 当前 2016-block 聚合状态为 175 asks、40 bids、3.432 BTC ask open interest、
  1.183 BTC bid open interest，但不含费率或 channel type；
- 最新 finalized batch 只有一笔 2016-block match，金额 1.7 BTC、clearing rate
  `1488`，双方均为 `PEER_DEPENDENT`，不是候选要求的显式 script-enforced；
- 当前 terms 为 `1 sat + 1000 ppm` execution fee、下一批
  `253 sat/kw`。这些仅用于当前报价尺度，未回填历史；
- 本轮没有开启本地 BTC 策略结果，也没有用最新 clearing rate 修改冻结报价。

## 协议与恢复红队结论

固定实现：

- Pool tag `v0.7.0-beta`，commit
  `2b7f263efc135fd2b7daa50370613ede1f8d1209`；
- 其依赖的 lnd `v0.19.0-beta`，commit
  `c52a6ddeb8e596c6f4fcd61382d2a0a0f6ee9abc`。

源码证据链：

1. `determineAccountVersion` 在兼容 lnd 上把默认
   `ACCOUNT_VERSION_LND_DEPENDENT` 解析为 `VersionMuSig2V100RC2`；
2. `RecoverAccounts` 的 `FullClient=true` 确实进入本地扫描；
3. `RecoveryHelper.LocateOutput` 没有 account version 输入，只调用
   `accountWitnessScript` 并定位 P2WSH；
4. `recreatePossibleAccounts` 没有给恢复账户写入 Taproot 版本，扫描上限还固定为
   `5000` 个 batch counter；
5. 两组恢复测试都只用 `VersionWitnessScript` 构造输出；
6. CLI 对 `full_client` 的帮助文字把 true/false 语义写反，而当前官方恢复文档
   仍称只有 auctioneer-assisted 方法受支持。

这不是对资金可被 auctioneer 窃取的指控。账户在到期后仍有用户单方 CLTV 路径；
问题是默认 Taproot 账户在本地 DB 丢失、auctioneer 不可用时，当前公开实现和测试
没有证明能定位并恢复该输出。到期前正常协作退出也依赖 auctioneer。

此外：

- `channel_type` 未显式指定时仍映射为 peer-dependent；只有显式
  `script-enforced` 才能触发 `SCRIPT_ENFORCED_LEASE`；
- script-enforced 不保证通道持续到期。maker 可 force close，但其输出继续受
  CLTV/CSV 约束；taker 可提前关闭，maker 虽保留 upfront premium，通道服务仍可
  提前结束；
- 最新 release 修复了订阅流静默 EOF、重连和 pending-channel stream stall，
  说明控制面可靠性仍在演进；固定 README 仍把客户端/主网市场标为 alpha；
- 源码中 `NewExpiry` 的客户端上限约束未在本轮确认，只记录为待上游澄清风险，
  不定性为漏洞。

## 独立全历史审查的协议偏差

另一只读审查在未读取本地 checkpoint 的情况下遍历了公开 BatchSnapshots 全链。
审查者无法证明遍历发生在“来源门 1–4 全过才允许完整历史”的约束生效之前，因此
本轮按最保守口径记为顺序越界：

- 其全历史批次数、年度成交量、历史 channel type 分布和近期收益统计不用于本
  checkpoint 的合规决策，也不用于救援候选；
- 只保留不依赖参数选择的边界结论：公开链可以追溯已清算批次，但仍不能恢复未
  成交密封订单，所以“realized tape 可追溯”不等于“假想 ask 可回测”；
- 不在本轮重新下载全历史，也不补造缺失的逐请求时间戳、opaque page id 或原始
  响应哈希。

## 唯一允许的后续门

若以后另行授权，只能先做不含真实资金的恢复资格验证：

1. 固定签名构建和校验和；
2. 用默认 Taproot v2 账户，在隔离 regtest/testnet 中模拟 auctioneer 断联、
   删除本地 Pool DB，并仅凭预先声明的 seed/备份恢复；
3. 证明 expiry 后可独立 sweep，并覆盖超过当前 batch counter 范围的边界；
4. 覆盖 maker/taker 的 pre/post-maturity cooperative/force-close、高费率和
   HTLC 场景；
5. 要求上游澄清或修复恢复、CLI/docs 漂移及 `NewExpiry` 边界。

这些门全部通过后，也仍须另开一个前瞻只读经济性研究，事先冻结 QuoteOrder、
Tier 1 资格、等待/成交分布和完整开关/运维成本。当前候选增量为 `0`，产品影响
为 `NONE`。
