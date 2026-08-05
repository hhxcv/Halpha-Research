# BTC 递归幂律偏离对未来 30 日收益分布的增量预测

## 研究问题

本研究只回答一个 `PREDICTIVE` 问题：

> 在每个完整 UTC 月末，按当前版本 Coin Metrics BTC `PriceUSD` 历史顺序重放并递归计算时间幂律残差分数，将它加入相同的“365 日动量 + 90 日实现波动率”滚动分位数模型，能否稳定改善未来 30 日 BTC 对数收益分布预测，而且改善并非普通价格水平与时间年龄就能解释？

这不是 PRESS 论文的精确复现。公开材料没有提供足够的代码、数据身份和若干实现细节；本题只检验其最小经济主张——幂律去趋势偏离是否在成熟价格状态基线之外提供增量信息。

它也不把幂律趋势称为公允价值、牛顶、熊底、内在价值或必然价格路径，不产生仓位、订单、交易成本、Demo 或产品策略授权。

## 身份与边界

- 开题产品基准：Git `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`。
- 当前正式策略：`ONE_SHOT_DONCHIAN_ATR_BREAKOUT 1.0.1`，参数 schema `1.3.0`。
- 研究数据截止：`2026-07-21`；当前 BTC 历史已在项目中多次暴露，只能称 current-vintage sequential replay。
- 产品效果：`NONE_UNTIL_OWNER_SELECTS_RESULT`。
- 原始响应写入 Git 外 `${HALPHA_RESEARCH_DATA_ROOT}/btc-powerlaw-sigma-incremental-next-30d/`。

## 冻结方法

完整方法见 `preregistration.md` 和 `checkpoint.json`。核心规则如下：

- Coin Metrics `PriceUSD` 日频记录按其 UTC 日区间结束后的次日才视为可得。
- 主时间原点为 Bitcoin Genesis Block 日期 `2009-01-03`；另有前移/后移 365 日的预注册敏感性，但只有主原点参与主门。
- 每日递归拟合 `log10(P) = a + b * log10(age_days)`，仅使用截至当日的价格；至少 730 个价格观测。
- 本题分数为当日残差除以该递归回归的残差标准误 `sqrt(SSE / (n-2))`。它包含当日观测、没有 leverage/studentization 修正，因 PRESS 公开规格不足而明确称作 **Halpha 自定义递归幂律残差分数**，不是经核实的 PRESS `sigma`。
- 基线特征固定为 365 日对数动量和 90 日年化实现波动率；候选只增加一个 `sigma`。
- 固定负控 `GENERIC_PRICE_TIME_STATE` 在相同基线上加入 `log(price)` 与 `log(age)`；候选还必须严格优于该负控，避免把普通价格水平或时间趋势误称为幂律贡献。
- 预测目标为 `log(P[t+30] / P[t])`；模型使用最近 1,460 个已经成熟的日频标签。
- 只在实际 UTC 自然月最后一天评分；不把截止日所在的不完整月份当作月末。预测在该日记录完成后的次日 `00:00 UTC` 才视为可用。
- 每个训练窗必须是 1,460 个连续日历日的共同成熟行，不插值、不前向填充、不靠跳过缺失日凑足行数。
- 七个分位数固定为 `0.05/0.10/0.25/0.50/0.75/0.90/0.95`；使用 scikit-learn `QuantileRegressor(alpha=0, solver="highs")`，每个训练窗内 Robust median/IQR 缩放。
- 主指标是七个分位数等权平均 pinball loss；基线、负控与候选使用相同训练行、窗口、求解器和后处理。
- 原始分位数交叉先记录，再统一单调重排；不得按结果选择是否重排。

## 执行顺序

```powershell
.\.venv\Scripts\python.exe `
  studies/predictive/2026/btc-powerlaw-sigma-incremental-next-30d/study.py --phase fetch

.\.venv\Scripts\python.exe `
  studies/predictive/2026/btc-powerlaw-sigma-incremental-next-30d/study.py --phase preflight

.\.venv\Scripts\python.exe `
  studies/predictive/2026/btc-powerlaw-sigma-incremental-next-30d/study.py --phase lock

.\.venv\Scripts\python.exe `
  studies/predictive/2026/btc-powerlaw-sigma-incremental-next-30d/study.py --phase analyze

.\.venv\Scripts\python.exe `
  studies/predictive/2026/btc-powerlaw-sigma-incremental-next-30d/study.py --phase replay

.\.venv\Scripts\python.exe `
  studies/predictive/2026/btc-powerlaw-sigma-incremental-next-30d/study.py --phase qualify
```

`preflight` 只允许输出数据身份、覆盖、连续性和可评分数量，不输出价格、收益、系数或损失。`lock` 绑定 checkpoint、代码、来源 manifest 和 preflight 的 SHA-256；只有锁定后才允许 `analyze`。

## 停止规则

预测门任一项失败即 `DOES_NOT_SUPPORT_STOP`：不改变时间原点、暖机期、窗口、分位数、基线、阈值或样本边界，不转入仓位研究。门同时要求 3/6/12 月成对块检验、各时期样本与覆盖、删年、分位数多数、通用价格时间负控和时间原点保留率。全部通过也只支持另立一个策略问题；不得直接移植 PRESS 的 Kelly 曲线。
