# 预注册与启封规则

```yaml
fixed_at: 2026-07-23
primary_kind: STRATEGY_CANDIDATE
question_status: FROZEN_BEFORE_OFFICIAL_PUBLIC_API_PROBE
trial_count: 1
historical_batch_outcomes: UNOPENED_EXCEPT_LISTED_PRIOR_EXPOSURES
local_strategy_outcomes: UNOPENED
```

## 固定对象

- candidate: `BTC_LIGHTNING_POOL_LCL_2016_BLOCK_ASK_V1`
- implementation: Lightning Labs Pool `v0.7.0-beta`
- commit: `2b7f263efc135fd2b7daa50370613ede1f8d1209`
- market: mainnet 2016-block LCL ask
- channel type: `script-enforced`
- reference amount/minimum channel: `10,000,000 sats`
- reference gross premium: `0.30%` over the lease
- benchmark: same initial native BTC continuously held in self custody
- no routing-fee credit, leverage, borrowing, wrapping or cross-venue activity

## 来源门

按顺序检查，禁止跳过：

1. 官方公共端点必须返回可解析 JSON，响应原文、UTC 获取时间、URL、字节数和
   SHA-256 必须保留；
2. `BatchSnapshots` 必须能给出批次时间、交易、期限市场、清算率、匹配金额和
   channel type，并能与链上交易交叉核验；
3. 来源必须包含或能逐时点恢复历史 execution fee、maker chain-fee share、
   account 状态和最终关闭成本；当前费率不能回填历史；
4. 来源必须包含或能无歧义恢复未匹配 asks/bids、可见性、优先级、tier、在线
   状态和失败批次，否则不得重演假想 ask 的成交率与 idle time；
5. 组件成熟度、安全与恢复证据必须足以支持把真实 BTC 长期放在 LND/Pool；
6. 固定骨架的保守直接净 premium 必须在不计 routing fee 时有显著正边际，
   且一次合理损失不应吞噬不可接受年数的毛收入。

第 3 或第 4 门失败即禁止历史策略回测。第 5 或第 6 门失败即禁止把它列为
值得资金验证的候选。

## 首次 API 启封

只有 checkpoint 保存并包含探针脚本 SHA-256 后，才运行：

```powershell
.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-lightning-pool-lcl-2016-ask-source-preflight/source_probe.py
```

首次请求严格限定为：

- `https://pool.lightning.finance/v1/pool/auction/terms`
- `https://pool.lightning.finance/v1/pool/market/info`
- `https://pool.lightning.finance/v1/pool/batch/snapshots?num_batches_back=1`

该次启封只判断服务可达性、字段、最新批次时间和当前聚合活动是否非空。最新
批次的清算率属于已暴露探索证据，不用于选择 ask 费率。

## 完整历史开启规则

只有来源门 1–4 全部通过，才允许另存 checkpoint 后请求多批次历史。若
snapshot 只包含已匹配订单，或历史费用/未成交分母缺失，立即停止，完整历史
保持未开启。

## 允许修复

允许但必须记录：

- HTTP timeout、TLS、压缩或 JSON 序列化修复；
- 官方字段改名后的纯映射修复；
- 保存原始响应和 manifest 的原子性修复；
- 不改变请求范围的 User-Agent 修复。

不允许：

- 根据清算结果修改费率、期限、金额、channel type 或 tier；
- 增加 routing fee、借款、杠杆、包装资产或其他收入；
- 用当前 execution fee 回填历史；
- 把 matched orders 当作完整订单簿；
- 因市场无活动而换市场或延长样本；
- 在来源门失败后仍下载完整历史“看看是否盈利”。

## 结论集合

最终只允许：

- `SUPPORTS_WITHIN_SCOPE`
- `DOES_NOT_SUPPORT`
- `INSUFFICIENT_EVIDENCE`
- `CANNOT_DETERMINE`

即使支持，也只表示值得之后另行授权的前瞻/Demo 前验证，不改变产品策略，不
授权节点、账户、资金或订单。
