# 预注册：BTC 幂律 sigma 的 30 日收益分布增量

## 唯一主张

主候选 `POWERLAW_SIGMA_STATE` 相对 `PRICE_STATE` 在同一月末 origin、同一 1,460 日滚动训练窗和同一七分位模型中，将未来 30 日对数收益的等权平均 pinball loss 改善至少 5%，严格优于通用价格时间负控，且改善不依赖单一时期、分位数、年份或唯一时间原点。

公开 PRESS 材料只用于生成假设，未提供足以逐项复现的实现身份。因此本研究不得表述为对作者 34/35 单元、log score 或 Kelly 绩效的复现。

## 数据和时间

- 来源：Coin Metrics Community API，资产 `btc`，metric `PriceUSD`，`frequency=1d`。
- 请求区间：`2010-07-01` 至 `2026-07-21`，以实际返回覆盖为准；不补齐供应商不存在的早期价格。
- UTC 日记录 `t` 仅在 `t+1 00:00 UTC` 后视为完整可得；月末 `T` 的预测时点固定为 `T+1 00:00 UTC` 后。
- 预测标签：`y_t = log(P[t+30] / P[t])`，`label_end=t+30`，`label_available=t+31`。
- 对预测 origin `T`，训练行必须满足 `label_end < T`；严格小于用于避免同一日边界的先后不明。
- 评分 origin：实际 UTC 自然月最后一天的完整价格记录；截止日所在的不完整月份不算月末。只有标签完整且存在 1,460 个共同成熟、连续日历日训练行时才评分。
- 禁止插值或前向填充；若共同成熟行不连续，不允许通过向前多取若干行凑够 1,460。
- 原始文件与 HTTP 身份保存在 Git 外；仓库只保存 manifest、预检、锁、紧凑预测与结果。

## 因子

对每个预注册 shift `s ∈ {-365, 0, +365}`：

```text
age_s(t) = calendar_days(t - 2009-01-03) + s
log10(P_i) = a_t + b_t * log10(age_s(i)),  i <= t
sigma_s(t) = [log10(P_t) - a_t - b_t*log10(age_s(t))]
             / sqrt(SSE_t / (n_t - 2))
```

- `s=0` 是唯一主候选；`s=-365/+365` 仅做已冻结的时间原点敏感性。
- 每个递归回归包含当日已完成价格记录，至少 730 个观测；必须满足 `age_s>0`、回归秩为 2、残差标准误有限且正。
- 该分数不含 leverage/studentization 的 `sqrt(1-h_tt)` 修正。当日也包含在回归中，因此它是本题明确定义的 Halpha 自定义递归残差分数，不得称为已核实的 PRESS 标准化偏离。
- 禁止用全样本趋势、全样本残差标准差或结果期数据计算历史 `sigma`。

价格状态特征：

```text
momentum_365(t) = log(P_t / P_{t-365})
rv_90(t) = sqrt((365/90) * sum_{j=t-89..t} log(P_j/P_{j-1})^2)
```

## 模型

所有模型按每个评分 origin 单独重估：

- `UNCONDITIONAL`：最近 1,460 个成熟标签的经验分位数，只作必要朴素基线。
- `PRICE_STATE`：`momentum_365 + rv_90`。
- `GENERIC_PRICE_TIME_STATE`：`momentum_365 + rv_90 + log(price) + log(age_0)`，作为固定负控；用于检验候选是否只是普通价格水平与时间年龄的重新编码。
- `POWERLAW_SIGMA_STATE`：`momentum_365 + rv_90 + sigma_0`。
- `POWERLAW_SIGMA_SHIFT_MINUS_365` 与 `...PLUS_365`：仅将 `sigma_0` 替换为对应 shift，属于敏感性，不参与选择。

七个 `QuantileRegressor` 分别拟合。每次拟合仅在训练窗内按 median/IQR 缩放；IQR 为 0 时固定替换为 1 并报告退化次数。`fit_intercept=True`、`alpha=0`、solver `highs`，scikit-learn/HiGHS 运行版本在锁中固化；不搜索正则化、窗口、非线性、交互或分位数组合。

先保存原始预测交叉率，再把七个预测按数值升序重排一次；所有模型使用相同规则。

## 主指标和稳健性

分位数 pinball loss：

```text
L_tau(y,q) = max(tau*(y-q), (tau-1)*(y-q))
mean_pinball = mean over origins and seven taus
skill(A,B) = 1 - mean_pinball(A) / mean_pinball(B)
```

主 skill 为 `POWERLAW_SIGMA_STATE` 相对 `PRICE_STATE`。

固定时期：

- `early`：首个可评分 origin 至 `2019-12-31`；
- `middle`：`2020-01-01` 至 `2023-12-31`；
- `later`：`2024-01-01` 至最后成熟 origin。

稳健性：

- 每个 origin 将七个 loss 取平均得到成对 loss；分别用 3/6/12 个连续月 origin 的非循环 moving-block bootstrap，每个长度 5,000 次、seed=`1729+块长度`。每次对候选与基线的同一 origin loss 成对重采样，再重新计算 loss ratio。
- 删除任一完整日历年但不重训，重算主 skill。
- 报告每个分位数的单元 skill。
- 报告总体及每个固定时期的 50%/80%/90% 中心区间覆盖率和绝对覆盖偏差。
- 报告两个 shift 候选相对同一 `PRICE_STATE` 的总体 skill。

## 冻结通过门

以下全部满足才输出 `SUPPORTS_WITHIN_SCOPE_FOR_30D_DISTRIBUTION_PREDICTION`：

1. 来源身份、日网格、字段、时间与锁校验全部通过；主结果与重放 canonical digest 相同。
2. 至少有 96 个完全配对的评分 origin；主总体 skill 相对 `PRICE_STATE` 至少 `+5%`。
3. 主候选总体 loss 严格低于 `UNCONDITIONAL`。
4. 主候选总体 loss 严格低于 `GENERIC_PRICE_TIME_STATE` 负控。
5. `early/middle/later` 每段至少 24 个 origin，且三段主 skill 均严格为正。
6. 3/6/12 月块 bootstrap 的主 skill 5% 分位数全部严格大于 0。
7. 七个分位数中最差单元 skill 不低于 `-5%`，至少 4 个分位数为正且单元 skill 中位数严格为正。
8. 删除任一完整年份后的最差 skill 不低于 `0%`。
9. `s=-365` 与 `s=+365` 两个敏感性候选的总体 skill 均严格为正，且各自至少保留主 skill 的 50%。
10. 主候选总体 50%/80%/90% 区间的平均绝对覆盖偏差不高于 10 个百分点，任一偏差不高于 15 个百分点；任一时期的平均偏差不高于 15 个百分点，单项不高于 25 个百分点。

任一项失败即 `DOES_NOT_SUPPORT_STOP`。主门失败后不启用 PRESS Kelly、不改窗口、不挑分位数、不改时间原点、不扫描阈值。

## 搜索账本

- 预测期限：1 个（30 日）。
- 评分频率：1 个（月末）。
- 主模型：1 个；强基线：1 个；通用价格时间负控：1 个；朴素基线：1 个。
- 主时间原点：1 个；预注册敏感性：2 个。
- 分位数：7 个，但只以事前固定的等权 pooled loss 选结论；单元只作否定门。
- 超参数搜索：0。
- 结果后允许修复：只允许运输、解析、确定性或明显实现错误；必须在 `attempts.md` 留痕并重新锁定，不能根据收益或损失改语义。
