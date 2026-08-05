# 尝试账本

## 2026-07-23：问题生成与冻结前准备

- 从既有 BTC 多因子估值研究明确留下的“隐含/实现波动独立问题”出发。
- 完成官方 Deribit DVOL、Coinbase candle 契约审计，并同时纳入“IV 有增量信息”与“GARCH 可胜过 IV”的正反研究。
- 排除与已失败的 MVRV、幂律、NFCI、CFTC、HashRate、半方差、S&P DRC40 和季度基差问题重叠。
- 固定唯一的 DVOL→未来 30 日实现方差预测问题；尚未下载研究样本，尚未计算结果。
- 禁止结果后救援：若失败，下一研究必须是经济机制和数据源均独立的新问题。

## 2026-07-23：冻结、正式取数与结构预检

- 独立审查修复了目标完整日语义、raw acquisition/checkpoint 身份链、锁前结果防护和 Coinbase 请求包络后，checkpoint 以 canonical digest `1650d19a5bdd723ae27757b0d52e1839bedde753373c9203c40b2d1fa65724e6` 封存。
- 正式保存 47 页 Deribit 响应和 187 块 Coinbase 响应；manifest canonical digest 为 `46e9de2dc16d9434bf9d8729b59060ef4ad7274df15903fbf5e4c5196aff35db`。
- 锁前结构预检发现 Deribit 46,512 个小时标签完全连续，但 Coinbase 期望 46,513 个标签、实际 46,500 个，缺 13 小时。
- 缺口集中在 2023-03-04、2025-10-25、2026-05-08 三组，且均位于各自请求块内部而非分块边界。官方 candle 契约允许无 tick 时不产生 bucket，但本研究不推断具体停市/故障原因。
- 按冻结的 `STOP_NO_FILL` 规则输出 `INSUFFICIENT_EVIDENCE_STOP`；没有生成 pre-result lock，没有计算小时收益、实现方差、未来目标、模型预测或损失，也不以插值、其他交易所或不同粒度救援本问题。

