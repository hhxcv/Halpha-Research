bounded_research_conclusion: DOES_NOT_SUPPORT

# 候选筛选结果

**结论：`NO_GO_SOURCE_TIMING_AND_COST_ARITHMETIC_BEFORE_CHECKPOINT`。**

## 停止原因

- exact DXY 一手历史与逐点可得时间需要 ICE 许可，当前没有公开稳定重演路径；FRED broad-dollar 不是同一指标且有周发布滞后。
- ICE official DXY close 在周一至周四晚于论文 BTC close，论文的因果时点声明不能成立。
- weekday-only 样本使所谓“next day”包含不等长周末回报，且节假日/缺口对齐未披露。
- 论文缺少 AIC lag 上限、重选方式、DXY 变换和 BTC 场所聚合等关键复刻定义。
- 声称 0.2% 的交易成本实际按 0.02% 扣除；翻向换手、funding/borrow、margin 与成交也未正确建模。
- 获胜 DXY 和 below-threshold 规则来自同一暴露评价样本中的多重筛选，未见整体数据挖掘校正。
- 经济机制仍属于既有美元/流动性状态家族，不能凭日频改写就视为独立确认。

## 仅在新许可条件下可另立的问题

若未来取得合法 ICE DXY official-close 历史/实时许可与逐点 availability timestamp，可把论文的 2021-10-01 至 2024-02-22 完全视为 discovery，在其后从未用于选择的样本中冻结：official close 实际到达加安全缓冲、Binance 官方分钟数据构造随后 24 小时回报、`p in {1,...,5}` 的逐 origin AIC、唯一 long-only/flat 执行、实际仓位换手成本，以及 BTC-only AR、B&H 和带真实发布滞后的现有美元/风险状态基准。当前许可条件未满足，因此不建立 checkpoint。

## 未发生的工作

- 未下载或读取候选本地市场序列；
- 未估计 VAR、预测回报或计算交易结果；
- 未进入 Demo、真实账户、资金或订单操作。
