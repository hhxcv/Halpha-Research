# 来源登记（启封前）

访问日期均为 2026-07-23。外部市场状态是可变资料；实现固定到列出的 tag 和
commit。

## 官方机制与接口

- Pool 产品页  
  <https://lightning.engineering/pool/>
  - 说明以 sats 获得回报、批量开通道和 mainnet alpha 费用范围；
  - 营销性“earn a return”不作为成本后盈利证据。
- Pool overview  
  <https://docs.lightning.engineering/lightning-network-tools/pool/overview>
  - 非托管、uniform clearing-price、固定 block maturity 的 LCL。
- Orders and Asks  
  <https://docs.lightning.engineering/lightning-network-tools/pool/orders>
  - ask 字段、2016-block 默认期限、script-enforced、execution fee、chain fee；
  - 教学示例不是当前价格或完整成本证明。
- Batch Execution  
  <https://docs.lightning.engineering/lightning-network-tools/pool/batch_execution>
  - sealed-bid、可能不清算、snapshot 链和本地 lease 费用示例。
- Account Recovery  
  <https://docs.lightning.engineering/lightning-network-tools/pool/account_recovery>
  - 当前数据丢失恢复依赖 auctioneer 的支持边界。
- FAQ  
  <https://docs.lightning.engineering/lightning-network-tools/pool/faq>
  - 提前关闭、force close、费用、LSAT 和在线要求。
- First Steps  
  <https://docs.lightning.engineering/lightning-network-tools/pool/first-steps>
  - LND、outgoing capacity、账户和链上动作前提。
- BatchSnapshot API reference  
  <https://lightning.engineering/api-docs/api/pool/trader/batch-snapshot/>
  - 本地 RPC 需要 Pool macaroon；
  - 字段只有已清算批次和 matched orders。
- Pool 技术白皮书  
  <https://lightning.engineering/lightning-pool-whitepaper.pdf>
  - 账户、shadowchain、批次签名和 channel lease 脚本语义；
  - 2020 年设计材料不能代替当前实现核查。

## 固定实现

- 官方开源客户端  
  <https://github.com/lightninglabs/pool>
- tag: `v0.7.0-beta`
- dereferenced commit:
  `2b7f263efc135fd2b7daa50370613ede1f8d1209`
- release:
  <https://github.com/lightninglabs/pool/releases/tag/v0.7.0-beta>
- protocol:
  <https://github.com/lightninglabs/pool/blob/v0.7.0-beta/auctioneerrpc/auctioneer.proto>
- README:
  <https://github.com/lightninglabs/pool/blob/v0.7.0-beta/README.md>
  - 官方仍称 client 为 early alpha；
  - mainnet alpha marketplace fee 为 matched amount 的 5–25 bp；
  - sealed orders 不向其他参与者公开。

## 官方公共市场页

- Pool Market Statistics  
  <https://pool.lightning.finance/>
  - 页面源码调用：
    - `/v1/pool/auction/terms`
    - `/v1/pool/market/info`
    - `/v1/pool/batch/snapshots?num_batches_back=1`
  - 端点是否长期、完整、可回溯仍需探针；网页不是 SLA。
- Lightning Terminal Pool market  
  <https://terminal.lightning.engineering/pool>
  - 动态页面的静态抓取失败或零值不能当作市场无活动证据。

## 预先识别的来源差距

- `BatchSnapshotResponse` 列出 matched orders、clearing rate、batch tx、fee rate
  和 timestamp，但不列出全部未匹配订单；
- `MarketInfo` 只有当前按 tier 的 ask/bid 数量和 open-interest units；
- `OrderMatchPrepare` 对参与者包含 execution fee 和 charged accounts，但公共
  历史 snapshot 没有等价的逐参与者费用字段；
- sealed-bid 结构使假想 ask 的队列、竞争报价和未清算尝试不在链上；
- 本地 `ListLeases` 可记录本人费用，不能重建一个从未提交的历史 ask；
- 当前文档、当前 terms 与旧批次不能混用为 point-in-time 成本。

## 启封后保存的公共响应

合规探针只访问 `checkpoint.json` 中预先允许的三个端点。原始 JSON 和 manifest
位于 `evidence/`，关键 SHA-256 为：

- `auction-terms.json`:
  `ca128c3a04f0cad4d75ad3c30ae37c1479bf060a9912ced7f323541c4e2b69ee`
- `market-info.json`:
  `cb19496a0d70024a749d522985e323d6b8d8a4108107a42c0e29cfaf53a2df84`
- `latest-batch.json`:
  `b63462e9f60de833341540e6ed7bdc1d65460b7615562aa47a60ef5cb836e1ea`

分析结果见 `results.json`。由于来源门 3、4 失败，本研究没有合规开启完整历史。

## 独立协议审查来源

固定 commit 的源码位置、lnd 依赖和官方恢复文档见
[`protocol-review.md`](protocol-review.md)。该审查是只读的，没有运行节点或访问
钱包。

## 顺序越界披露

并行审查者在未读取本地 checkpoint 的情况下遍历了公开 realized-batch 全链，
且没有保留足以证明访问时序的逐请求日志。本研究不把这些全历史统计作为合规证据，
不保存或重建其缺失的响应；详见 `attempts.md`。
