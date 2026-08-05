bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 来源预审结果

```yaml
status: NO_GO_WINDOW_AND_PIT_SIGNAL_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint_created: false
strategy_frozen: false
btc_market_result_opened: false
candidate_increment: 0
```

## 结论

“FOMC 鹰派意外后转现金 72 小时”不值得占用本轮 BTC 回测预算。

最直接的正面论文只在 2010–2020 的 83 次会议上报告日频累计响应，`h=3` 是同时查看
`h=0...5` 后的样本内最低点，不是信息完整可得后的精确 72 小时规则。方向和持续时间
又被多篇一手研究反驳或限制到更短窗口，缺少发表后制度稳定性。

数据门也独立失败。SF Fed 当前 USMPD 文件可以无凭证下载并覆盖到最近会议，但没有
历史公开 vintage、逐次发布时间或即时发布 SLA；官方 MPS 输出使用全样本 PCA 和全样本
归一化，当前历史值含未来事件信息。它适合回顾研究，不适合声称历史可交易或支持会议后
即时决策。

## 最强支持

- Ma 等报告紧缩冲击后 BTC 累计响应为负，会议日至 `h=3` 系数约 `-1.23`，为这一
  机制提供唯一直接的多日先验；
- IMF 的 crypto factor 结果支持货币紧缩通过风险承担和流动性渠道压制加密资产；
- USMPD 提供公开、持续更新且字段丰富的声明、记者会和合并事件高频观测。

这些证据支持继续关注“货币条件与 BTC 风险”这一宽机制，不足以唯一确定本题的信号和
72 小时执行规则。

## 最强反证

- Karau 和 Pietrzak 的识别结果表明美国紧缩冲击的 BTC 响应可为正，且符号随制度改变；
- 纽约联储只发现部分 30 分钟反应，扩大到一小时后不稳健；
- 较新的高频研究只支持事件后首小时波动和成交活跃，不支持固定负方向；
- BRW 原信号停在 2021；USMPD 的当前 MPS 不能按历史时点重演；
- 将利率上升简单视为纯鹰派，会混合政策冲击和央行信息冲击。

## 结果边界

没有下载、读取或计算 BTC 行情、会议窗口收益、成本、回撤或相对 buy-and-hold 指标。
该结论不是“FOMC 对 BTC 没有影响”，而是“当前证据无法冻结一个低自由度、PIT 可交易的
72 小时策略”。候选增量为 `0`。

不进入 Demo，不创建产品计划，不访问账户、资金或订单；产品影响为 `NONE`。
