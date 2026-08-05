bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# JoinMarket NG maker 来源预检结果

```yaml
status: NO_GO_DATA_SECURITY_AND_SELECTION_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
legacy_client: NO_GO_ARCHIVED_AND_NOT_RECOMMENDED
joinmarket_ng_source_followup: CONDITIONAL_ONLY_AFTER_DATA_AND_AUDIT_CHANGE
checkpoint_created: false
strategy_code_created: false
local_strategy_result_opened: false
candidate_increment: 0
```

## 结论

JoinMarket 主网存在真实 CoinJoin 需求和 BTC 计价的 maker 费池，但现有公开资料
不能证明一个预先冻结的新 maker 规则可以稳定取得正的净 BTC。本题不建立
checkpoint，不进入回测、Signet、Demo 或真实资金验证。

停止理由彼此独立：

1. **选择不可重演**：公开链上结果与单个 watcher 的 offer feed，不能恢复
   同时点完整报价、在线状态、拒绝、超时、taker 请求及 bond 加权选择分母；
2. **收益量级依赖成交频率**：默认 `20 ppm` 下，`1 BTC` 完整成交一次只产生
   约 `2,000 sats` 毛费。每天一次也只有约 `0.73%/年`，而“每天一次”本身
   没有可重演依据；
3. **全本金口径会压低收益**：fidelity bond 和等待资金必须计入分母，不能只
   用实际成交金额计算年化；
4. **安全成熟度不满足**：legacy 客户端已归档且明确不建议使用；NG 虽在维护，
   但外部审计仍在进行，当前不能作为长期承载真实 BTC 的成熟核心组件；
5. **尾部风险不对称**：热钱包、实现、备份、Tor/节点运维和 UTXO 管理的一次
   损失可吞噬多年低费率毛收入。

## 保留的高价值事实

- 外部主网研究识别一年约 `5.6088 BTC` 的聚合 maker 费用，证明该机制不是
  纸面收入；
- 该费池不能按 maker 数量平均分配，bond 权重高度集中；
- maker 单笔费用的计算语义可在固定版本源码中精确复算；
- 前瞻 watcher 能改善报价历史，却仍不能用无资金测试证明 taker 选择和主网
  实际成交；
- Signet 只适合协议和资金守恒验证，不是经济性证据。

## 可重开条件

只有同时满足以下条件，才可另开新的 NG 研究，而不是修改本结论：

- 固定一个已完成可核验外部审计的 NG 版本；
- 取得覆盖率预先声明且可量化的逐时点报价、金额范围、bond、在线与选择分母；
- 在读取收益结果前冻结最多两个规则，其中一个必须是默认 `20 ppm` 规则；
- 用全部初始 BTC 为分母，纳入链上、节点、硬件、电力、恢复和压力损失；
- 无需先投入真实资金即可证明保守净 BTC 下界有继续验证的价值。

当前候选增量为 `0`，产品影响为 `NONE`。
