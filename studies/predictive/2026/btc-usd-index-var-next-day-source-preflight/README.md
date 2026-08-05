# BTC 美元指数 VAR 次日收益候选筛选

状态：`NO_GO_SOURCE_TIMING_AND_COST_ARITHMETIC_BEFORE_CHECKPOINT`

本候选源自 Arain 与 Snudden（2026）的日频 BTC 回报预测研究。原拟问题是：美元指数的日变化能否在逐日扩展窗口二元 VAR 中，对下一可交易 24 小时 BTC 回报提供独立、成本后且优于 BTC 自身历史与现有宏观状态的增量信息。

候选在 checkpoint 之前停止。论文中的 exact DXY 数据身份、时点与免费一手重演路径不能闭合；论文报告的成本后收益还存在确定性的十倍扣费错误。论文发现期已经比较 12 个 predictors、多个执行规则和多个阈值，未见相应的整体多重选择校正，因此不能把 DXY 获胜行直接带入 Halpha。

未下载或计算本地候选收益、预测或仓位，未创建 checkpoint。产品影响：`NONE`。

