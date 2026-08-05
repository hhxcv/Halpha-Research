# 预注册：BTC DVOL 是否增量预测未来 30 日实现方差

## 唯一可证伪问题

在每个周一 `00:05 UTC` 的预测时点，仅使用保守判定为已经完成的数据，固定候选 `HAR_RV_DVOL` 相对固定基线 `HAR_RV`，是否把从周二开始的未来 30 个完整 UTC 日 BTC 年化实现方差的样本外平均 QLIKE 至少降低 5%，并且改善不依赖单一时间段、块长度或完整年份？

该问题来自“期权市场的隐含波动包含增量风险信息”的外部先验。它不是涨跌方向或价值估计问题，也不测试任何交易规则。

## 数据、时间与可得性

### Deribit DVOL

- 生产端点：`public/get_volatility_index_data`；`currency=BTC`；`resolution=3600`。
- 固定研究区间：小时标签 `2021-04-01T00:00:00Z` 至 `2026-07-21T23:00:00Z`。
- 只使用每个 UTC 日 `23:00` 小时蜡烛的原始 `close`；不依据数量级猜测乘以 100。
- 时间戳 `τ` 仅作桶标签，数值一律到 `τ + 1小时 + 5分钟` 才视为可得。因此周日 `23:00` 的 DVOL 只能在周一 `00:05` 及以后使用。
- API 没有历史 vintage 或 revision 字段；结论只能称为 `current-vintage sequential replay`，不得称真正 PIT。
- 按 `continuation` 向后分页；continuation 必须严格递减。相同时间戳且 OHLC 完全一致可去重，冲突立即停止。允许接口最后一页返回研究起点之前的行，但必须在任何分析前排除；研究终点之后的行立即停止。
- 不插值、不前填、不后填。

### Coinbase Exchange BTC-USD

- 官方端点：`GET /products/BTC-USD/candles`，`granularity=3600`。
- 固定所需小时标签：`2021-03-31T23:00:00Z` 至 `2026-07-21T23:00:00Z`；第一小时只是计算 `2021-04-01T00:00` 收益的前值。
- 每块固定接受不超过 250 个小时标签；请求包络固定为 `start=首个接受标签`、`end=末个接受标签+1小时`，不依赖服务端 end 是否包含末端边界。接口可能返回请求 `start` 之前的桶，统一合并后只保留全局固定区间。
- 数组语义固定为 `[time, low, high, open, close, volume]`，只用 `close` 计算收益。相同时间戳完全一致可去重，冲突停止。
- 时间戳 `τ` 的 close 到 `τ + 1小时 + 5分钟` 才视为可得。
- 固定区间必须是逐小时完整网格；任一缺小时、冲突、非有限/非正 OHLC、非有限/负 volume，或不满足 `low <= open,close <= high`，均失败即停止，禁止填补。零 volume 只作结构字段接受，不进入任何特征。

两类原始响应均逐页保存请求 URL、抓取时间、原始字节数和 SHA-256；下载前强制当前时刻不早于最后小时桶结束后 5 分钟。已有 raw 只有在同路径 acquisition sidecar 同时存在，且其 URL、抓取时间、字节数、SHA-256、已封存 checkpoint SHA 与 canonical digest 全部一致时才可复用，否则立即停止；冻结前取得的样本不能进入研究。Deribit 方法可能变化且历史可能修订，因此不作“全时期同方法”或“不可修订”声明。

## 特征和目标

对 UTC 日 `d`，以 Coinbase 小时 close 计算：

```text
r_h = log(close_h / close_(h-1))
raw_var_d = sum over d's 24 hourly buckets of r_h^2
RV_1d(d)  = 365 * raw_var_d
RV_7d(d)  = (365 / 7)  * sum(raw_var_(d-6..d))
RV_30d(d) = (365 / 30) * sum(raw_var_(d-29..d))
Y_30d(d)  = (365 / 30) * sum(raw_var_(d+2..d+31))
```

候选特征为周日 `d` 的 `DVOL_LOGVAR(d) = 2 * log(raw_DVOL_close_d)`。这使 DVOL 的固定倍数缩放被模型截距吸收，不需要猜测 API 的百分数单位。

预测 origin `O` 是周一日期，决策时点为 `O 00:05 UTC`，其特征日为 `d=O-1`；因为周一已经过去 5 分钟，预测目标不把它冒充完整日，而是覆盖 `O+1` 至 `O+30`（周二开始）的 30 个完整 UTC 日，即 `Y_30d(d)`。对任一训练特征日 `t`，只有当 `t+31 < O` 时标签才成熟；等于 origin 的边界不得使用。

## 固定模型

每个 origin 只用最近 730 个连续、共同完整、标签成熟的日训练行，逐 origin 重估。训练数据不足或不连续则该 origin 不可用；不向前多取行凑数。

- `LOG_HISTORY`：训练窗 `log(Y_30d)` 的算术均值，再直接 `exp`；不做偏差修正。
- `DVOL_ONLY`：带截距 OLS，解释变量仅 `DVOL_LOGVAR`。
- `HAR_RV`：带截距 OLS，解释变量为 `log(RV_1d)`、`log(RV_7d)`、`log(RV_30d)`。
- `HAR_RV_DVOL`：在 `HAR_RV` 上只增加 `DVOL_LOGVAR`。

回归目标为 `log(Y_30d)`。每个模型、每个 origin 只用该训练窗的 median/IQR 缩放解释变量；任一 IQR 非有限或不大于 0、带截距设计矩阵不满秩、预测非有限或非正均立即停止。所有模型共用训练行、目标、缩放规则和 `numpy.linalg.lstsq`；预测值固定为 `exp(predicted_log_variance)`，不做 smearing、截断或事后校准。超参数搜索次数为 0。

## 样本外评价

- 只评价标签在固定截止日内完整的周一 origin。
- 主损失：`QLIKE(a,f) = a/f - log(a/f) - 1`。
- 辅损失：`(log(a)-log(f))^2`。
- `skill(A,B) = 1 - mean_loss(A) / mean_loss(B)`；主比较为 `HAR_RV_DVOL` 对 `HAR_RV`。
- 按时间排序后用 `numpy.array_split` 固定三等分，不以市场周期命名或移动边界。
- 对逐 origin 成对 QLIKE loss，分别做 8 周和 13 周非循环 moving-block bootstrap；5,000 次，seed=`2718 + block_length`，报告 skill 的 5%/50%/95% 分位数。
- 删除每个完整日历年的已生成预测、不重估模型，再计算主 skill。完整年份定义为：该年份所有周一均落在首末可评分 origin 之间，且一个不缺。
- main/replay 结果 canonical digest 必须完全一致。

## 全部通过门

只有下列条件全部成立，才输出范围内支持：

1. 数据和时间结构预检通过；至少 150 个完全配对的周 origin，三个时间等分各至少 45 个。
2. `HAR_RV_DVOL` 相对 `HAR_RV` 的总体 QLIKE skill 不低于 `+5%`。
3. 同一比较的 log-MSE skill 严格大于 0。
4. 候选的总体 QLIKE 严格低于 `DVOL_ONLY` 和 `LOG_HISTORY`。
5. 三个时间等分的主 QLIKE skill 全部严格大于 0。
6. 8 周和 13 周块 bootstrap 的主 skill 5% 分位数全部严格大于 0。
7. 至少存在两个完整可删除年份，且删除任一完整年份后的主 skill 均不低于 0。
8. manifest、checkpoint、preflight、锁、代码以及 main/replay 身份校验全部通过。

任一失败即 `DOES_NOT_SUPPORT_STOP`。不得通过改用日频 DVOL、15 分钟价格、不同 HAR 窗口、不同训练窗、GARCH、非线性、交互、阈值、分段或成本/仓位规则救援。

## 搜索账本与结论边界

- 候选新增变量：1 个（DVOL）。
- 固定强基线：1 个（HAR-RV）；朴素/消融基线：2 个。
- origin 频率：1 个（每周一）。
- 预测期：1 个（30 个完整 UTC 日）。
- 训练窗：1 个（730 日）。
- DVOL 分辨率：1 个（1 小时）。
- 价格分辨率：1 个（1 小时）。
- 损失主次：事前固定 QLIKE / log-MSE，不择优。
- 超参数搜索：0。
- 最多支持：DVOL 对 30 日 BTC 实现方差有稳定增量预测信息。
- 不支持：涨跌 Alpha、牛熊转折、价值区间、可交易波动溢价、组合改善、Demo 或实盘。
