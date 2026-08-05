# 研究尝试与停止记录

## 尝试 1：预注册的三个公共端点

在保存 `checkpoint.json` 和探针 SHA-256 后，只运行一次 `source_probe.py`，访问：

1. `/v1/pool/auction/terms`
2. `/v1/pool/market/info`
3. `/v1/pool/batch/snapshots?num_batches_back=1`

原始响应、获取时间、URL、字节数和 SHA-256 已保存到 `evidence/`。该尝试发现：

- 端点和主要 schema 可用；
- 最新已成交批次存在，但已明显陈旧；
- snapshot 不含历史逐参与者 execution/account/close 成本；
- snapshot 不含反事实成交所需的未匹配订单、顺序、资格和失败批次。

按预注册规则，来源门 3、4 失败，停止完整历史回测。

## 尝试 2：固定版本协议与恢复红队

只读核查 Pool `v0.7.0-beta` 及其 lnd 依赖。没有运行节点、钱包、账户或订单。

发现默认 Taproot v2 账户与 legacy-only 本地恢复扫描之间的版本缺口，且恢复测试、
CLI help 和官方文档没有形成闭环。该项触发独立的资本型验证硬停止。

## 协议偏差：独立审查越过完整历史门

并行审查者未读取本地 checkpoint，沿公开 `prev_batch_id` 遍历了完整 realized
batch 链。审查工具没有保存逐请求时间戳、opaque page id 和全部原始响应，且无法
证明访问早于禁止规则，因此：

- 将该行为记为 `SEQUENCING_DEVIATION`；
- 不把全历史统计纳入本 checkpoint 的合规结论；
- 不重跑、不下载、不根据其结果改参数；
- 仅把“realized tape 可追溯但 counterfactual fill 不可重演”作为来源边界说明。

## 停止

```yaml
stop_reason:
  - SOURCE_GATES_3_AND_4_FAILED
  - DEFAULT_TAPROOT_RECOVERY_NOT_ESTABLISHED
  - CONSERVATIVE_NET_MARGIN_NOT_ESTABLISHED
next_strategy_trial_in_this_study: PROHIBITED
```
