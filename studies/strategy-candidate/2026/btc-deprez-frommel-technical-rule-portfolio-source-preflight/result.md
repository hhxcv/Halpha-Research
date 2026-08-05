bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 来源与目标预检结果

```yaml
status: NO_GO_OBJECTIVE_COST_SOURCE_AND_COMPLEXITY_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint_created: false
strategy_code_created: false
btc_market_result_opened: false
candidate_increment: 0
```

## 结论

Deprez–Frömmel 75,360 条技术规则组合不进入完整复现或发表后 BTC 回测。

停止发生在任何新 BTC outcome 之前，且有四个相互独立的理由：

1. **目标错配**：公开优势主要是降低风险；绝对收益未显著超过 B&H，2020–2021 牛市
   FDR-Mean/Sharpe 均落后 B&H；
2. **成本余量不足**：FDR-Mean 相对 B&H 的 break-even cost 只有约 `1 bp/次`，
   Best50-Mean 也只有 `5 bp/次`，压力情景低于 B&H；
3. **不可唯一复现**：公开材料没有代码、冻结输入、月度成员表或足以消除全部状态/FDR/组合歧义的
   最小轨迹；
4. **复杂度不成比例**：四频率、75,360 规则、月度一年回看和逐规则 bootstrap 的 HPC 级协议，
   不适合用来追逐微小且不显著的绝对优势。

## 最强正面证据

- 论文完整样本中 Best-Mean、Best50-Mean、FDR-Mean 的总对数收益分别为
  `4.22 / 4.54 / 4.19`，高于 B&H `4.15`；
- 多数组合明显降低波动、最大回撤和尾部风险；
- 论文完整公开了六类规则的参数网格，可以严谨核查研究规模和大部分信号意图；
- 月度滚动选择比一次性全样本挑选更接近可执行流程。

这些证据支持“技术规则可作 BTC 风险管理研究”，不支持“存在稳定的成本后绝对 Alpha，且在大牛市
超过持续持有”。

## 最强反证

- 作者明确认为绝对收益差异不显著；
- FDR-Mean 的相对成本余量仅约每次交易 `1 bp`；
- Daily FDR-Mean/Sharpe 总对数收益只有 `3.39 / 3.54`，低于 B&H；
- 2020–2021 B&H 为 `1.86`，FDR-Mean/Sharpe 只有 `1.82 / 1.56`；
- 高成本和更深盘口点差使 Best50-Mean 降到 `3.63 / 3.47`，低于 B&H；
- 没有作者代码、历史输入身份和月度成员表，关键实现边界不能逐位重演；
- 完整重演的维护成本远高于个人项目可接受的预期增益。

## 结果边界

本结论不是“所有技术分析均无效”，也不否定论文的风险调整价值。它只否决这个完整策略族作为当前
用户目标下的候选：它既缺少牛市绝对超额的直接证据，也没有足够成本缓冲和低复杂度可复现实现。

没有下载、读取或计算新的 BTC 市场结果；没有建立 checkpoint、策略实现或 Demo 计划。候选增量为
`0`，产品影响为 `NONE`。
