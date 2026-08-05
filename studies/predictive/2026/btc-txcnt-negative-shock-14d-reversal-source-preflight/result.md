bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 来源预审结果

```yaml
status: NO_GO_DIRECTION_HORIZON_AND_PIT_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint_created: false
predictive_rule_frozen: false
btc_price_result_opened: false
candidate_increment: 0
```

## 结论

“BTC `TxCnt` 负冲击后未来 14 日反转”不进入回测。

直接论文只锚定正向交易活跃度 VAR 创新后的 3–6 日响应；负方向、可交易阈值和 14 日
期限均是新增自由度。最直接的后续 exact-variable 研究未发现交易数预测 BTC 收益，
分位研究又显示方向取决于市场状态。当前没有足够一手依据唯一冻结该预测。

来源也只能支持 current-vintage 历史关联和未来条件式 paper 采集，不能支持历史 PIT
交易回放。真实资金使用在 Coin Metrics Community 非商业许可下仍被阻断。

## 最强支持

- 链上交易活动具有网络采用和信息到达的经济含义；
- Koutmos 报告一标准差活跃度创新后第 3 日约 `+0.30%` 的 BTC 响应；
- Coin Metrics 当前 `TxCnt` 日频覆盖连续、无凭证且结构完整；
- completion 字段允许未来前向采集采取 fail-closed，而不是猜测固定发布时间。

这些只支持继续把链上活动视为候选研究特征，不支持本题的负冲击 14 日 long/cash。

## 最强反证

- Koutmos 的增益到第 6 日已完全回吐，且 return shock 对 activity 的解释量更大；
- Hu、Oxley 与 Lang 在滚动和递归时变检验中没有发现 transaction count 预测收益；
- Hau 等得到市场状态和分位依赖，反对无条件单阈值规则；
- payment batching、Ordinals、BRC-20 与 Runes 会改变一条 `TxCnt` 的经济含义；
- 当前 API 无历史首次发布时间或 revision vintage，早期 completion 又是回填；
- Community 许可不能默认覆盖真实资金用途。

## 结果边界

没有下载、读取或计算 BTC 价格、未来 14 日收益、事件收益、费用、回撤或相对 B&H。
当前停止是规则与来源门失败，不是“链上交易活动完全没有信息”的经济结论。候选增量为
`0`，产品影响为 `NONE`。
