# 结果：DOES_NOT_SUPPORT

## 结论

发布后初始化的 CoinDesk BTIS1 `0–1x` Binance Spot 迁移没有通过冻结的八项经济门，不值得进入
Demo/paper 前向验证。

来源、消费 key、语义封印和确定性重放全部通过；失败来自经济结果，不是数据缺口：

- full base 相对同成本 Spot B&H：`+8.4184%`；
- full stress 相对 Spot B&H：`-4.2037%`；
- EARLY stress 相对 Spot B&H：`-36.0716%`；
- LATE stress 相对 Spot B&H：`+50.4313%`。

它通过 full base 终值、stress 绝对终值、base/stress 回撤改善和 LATE stress 门，但未通过：

1. full stress 终值严格高于 B&H；
2. full stress 相对 B&H 至少 `+10%`；
3. EARLY stress 相对 B&H 严格为正。

## 关键解释

完整期 base 终值为 `2.2413`，B&H 为 `2.0673`；stress 终值为 `1.9760`，B&H 为 `2.0627`。
策略 full stress 最大回撤 `-35.50%`，优于 B&H 的 `-52.87%`，但该风险改善以强趋势期明显降仓为
代价。EARLY stress 终值 `2.1617`，同期 B&H `3.3814`；这直接违反“下一轮大牛市总财富超过
持续持有”的核心目标。

122 次实际权重变化使 full 年化换手约 `11.56x`；full stress 成本约为初始资本的 `31.37%`。
不能通过降低冻结成本、挑选 LATE 区间、改变五档映射或增加第三个 sibling 变体救援。

## 可复核证据

- semantic digest：
  `b03fc4fa17e3d48b0ba1f1c684ed937ecea10ef6b59a060fe0c10b21eee2e3ef`
- source identity：
  `cd47e4c2f09357989c22e98d61256cc2b2931d4f12f9b31182c7c7a4b2f31e1d`
- expected-key digest：
  `77a493ff37dc1466f52cb6a872f38276ef8a088aee79fec53ea3c47eaad6492a`
- analysis/replay canonical digest：
  `f353ec9fca893d27972e03b8d7509515979371137b74e3ab2a4d3765f87c4afb`
- 官方对象：80；冻结消费 key：3,145；严格来源问题：0；
- replay：与 analysis core 完全一致。

本结论不授权 Demo、产品、账户、资金或订单操作，产品影响为 `NONE`。
