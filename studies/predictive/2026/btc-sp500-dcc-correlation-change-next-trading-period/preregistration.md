# 已停止的未封存草案：BTC–S&P 500 DCC 相关性变化预测下一交易期间收益

> `CANNOT_DETERMINE — NO_GO_SOURCE_AUTH_UNAVAILABLE_BEFORE_CHECKPOINT`。本文件从未 seal，且包含审计中发现但因来源前置否决而未继续修订的时间线、模型和统计门问题；禁止据此执行。当前从未获取本题研究区间的时序输入或计算结果，正式停止理由见 `result.md`。

## 唯一主张

在只使用每个美股交易日当时已经公开的信息、逐日起点扩展的 Normal DCC(1,1)-GARCH(1,1) 和逐日起点扩展的中位数回归时，条件相关性变化 `delta_rho` 对下一美股交易日期间 BTCUSDT 现货收益的预测，能否稳定改善不含 `delta_rho` 的价格 ARX 基线。

预期符号固定为负。通过只支持一个短周期、跨资产再平衡预测候选；不支持长期估值、牛熊顶部/底部识别、超过 Buy & Hold、成本后可交易或 Demo/实盘资格。

## 数据与严格时点

### S&P 500

- 唯一来源：FRED `SP500`，日频、收盘、非季调。
- 请求快照固定在 checkpoint seal 后一次获取，区间 `2016-07-01` 至 `2026-06-30`；实际最早/最晚日期以原始响应为准。
- FRED 页面说明这是通常美东 16:00 的市场收盘值，并只保留约十年日历史。原始响应只保存在 Git 外；manifest 保存完整 URL、获取时点、HTTP 身份、字节数和 SHA-256。
- `.`、空值和非交易日不填充。交易日集合完全由响应中有限、正的 `SP500` 记录定义；不另接假日日历。
- 因没有逐日历史发布时间，本题不声称 FRED 是实盘实时 feed。S&P 收盘值本身在市场收盘后公开；研究统一延迟到下一 UTC 日 12:05，远晚于通常收盘，也晚于 2026-07-22 页面所示的次日 00:02 UTC 更新实例。未来产品化仍需另行验证可运营数据源。

### BTCUSDT

- 唯一来源：Binance 官方 `data.binance.vision` Spot `BTCUSDT` 1h kline 月归档及官方 `.CHECKSUM`。
- 需要的完整 UTC 小时网格从 `2017-08-17 00:00` 至 `2026-06-30 23:00`。不使用 REST、其他交易所、永续合约、日线或插值补缺。
- 每个归档及 checksum 原文保存在 Git 外；manifest 保存 URL、获取时点、字节数、官方 checksum、实算 SHA-256 和 checkpoint identity。
- 只读取 open time 与 open price；open time 必须落在整 UTC 小时、唯一且连续，open 必须有限且严格为正。任何要求范围内缺小时、重复小时、非法值、官方 checksum 不符或时间戳单位不一致，均 `INSUFFICIENT_EVIDENCE_STOP`。

### 配对收益、决策与标签

令 `d` 为 FRED 中一个有效美股交易日，`prev(d)`、`next(d)` 为相邻有效交易日。所有时间均为 UTC。

```text
btc_boundary(d) = (calendar date d + 1 day) 00:00
btc_pair_return(d) = 100 * log(BTC_open[btc_boundary(d)] /
                               BTC_open[btc_boundary(prev(d))])
spx_return(d) = 100 * log(SP500_close[d] / SP500_close[prev(d)])

decision(d) = (calendar date d + 1 day) 12:05
target_entry(d) = (calendar date d + 1 day) 13:00
target_exit(d) = (calendar date next(d) + 1 day) 12:00
target(d) = log(BTC_open[target_exit(d)] / BTC_open[target_entry(d)])
```

- `btc_pair_return` 把周末和美股假日期间 BTC 收益并入下一个美股交易日，复现外部研究的交易日配对语义。
- 决策晚于 BTC 00:00 边界和对应 S&P 收盘；目标从下一完整小时开始，在下一个决策前 5 分钟结束。因此前一个 origin 的标签在下一个 origin 决策时已经成熟。
- 目标可为通常 23 小时，或跨周末/假日的更长期间；不按时长标准化。它回答的是“下一美股交易期间”，不是固定 24 小时。
- 训练标签必须满足 `target_exit <= decision(current_origin)`；不满足的行禁止使用。缺少 `next(d)` 或任一边界小时的 origin 不评分；若缺失来自要求范围内的 Binance 网格，整题按数据失败停止，而不是静默删行。

## DCC 特征

- 输入列顺序固定为 `BTC`, `SP500`，均为上述百分比对数收益。
- 每个 origin `d` 仅使用首个共同配对日至 `d` 的扩展窗；至少 252 个连续有效美股交易日配对。
- 两个边际均为 constant-mean Normal sGARCH(1,1)，无 ARMA；联合模型为 Normal scalar DCC(1,1)。
- 唯一实现：隔离的 R 4.6.1、`rmgarch 1.4-2`、`rugarch 1.5-6`，solver `solnp`，`eval.se=FALSE`。运行时和全部二进制包由 `runtime_qualification.json` 锁定。
- 每个 origin 独立重估；不使用全样本参数、不热启动、不切 solver、不使用 `hybrid` 回退。
- 每个 origin 只保存该日 vintage fit 的末端 filtered 条件相关性 `rho_vintage(d)`；实时变化比较相邻两个 origin 各自在当时产生、此后不修订的 vintage：

```text
rho_vintage(d) = last filtered BTC-SP500 correlation from fit using data through d
delta_rho(d) = rho_vintage(d) - rho_vintage(prev(d))
```

不得从 `d` 的同一个事后 fit 取最后两个相关性来计算变化，也不得用 `DCCroll` 的一步预测相关替代 filtered 相关；前者会用今天的参数重写昨天的认知，后者改变了论文变量的时点语义。若相邻任一 vintage fit 失败，则 `delta_rho(d)` 缺失并计入覆盖率。

- 每次 fit 必须 `convergence == 0`；所有系数有限；两个 sGARCH 的 `omega > 0`、`alpha1 >= 0`、`beta1 >= 0`、`alpha1 + beta1 < 1`；DCC `a >= 0`、`b >= 0`、`a+b < 1`；末端及其前一相关矩阵对称、对角为 1、正定且元素位于 `[-1,1]`。
- 单个 fit 失败不允许换模型或 solver。评分只使用候选与所有基线共同存在的 origin，同时要求每阶段成功覆盖率不低于 98%、每个日历年不低于 95%、最长连续失败不超过 5 个 origin；否则结构证据不足并停止。

## 递归预测模型

所有模型在每个评分 origin 重新拟合，只使用标签已经成熟的历史行；至少 252 个成熟训练行。训练窗从第一条可用 `delta_rho` 行扩展，不滚动截断。

固定模型：

- `ZERO`：预测 0。
- `HIST_MEDIAN`：成熟训练目标的扩展中位数。
- `ARX_BASE`：中位数回归，特征为当前 `btc_pair_return` 与 `spx_return`。
- `DCC_ARX`：同一中位数回归在 `ARX_BASE` 上只增加当前 `delta_rho`。

中位数回归使用现有研究 Python lock 中 scikit-learn `QuantileRegressor(quantile=0.5, alpha=0, solver="highs", fit_intercept=True)`。每次只用训练窗 median/IQR 缩放；IQR 为 0 时固定替换为 1 并计数。禁止搜索正则化、窗口、分布、交互、非线性、阈值或模型族。

## 时间阶段与顺序开启

- 输入起点：Binance 可用起点与 FRED 共同覆盖后的首个完整配对日。
- `paper-exposed development`：首个满足 252 DCC 配对 + 252 成熟预测训练行的 origin 至 `2020-12-29`。它与外部论文和既有 BTC 历史重叠，只作为方向与实现复核。
- `evaluation`：`2021-01-04` 至 `2023-12-28`。
- `confirmation`：`2024-01-02` 至 `2026-06-26`。

阶段边界按 origin 分配，且上述末日都使目标在同一自然年内结束。先运行 development；通过并保存 gate 后才允许读取 evaluation 的预测/目标；evaluation 通过后才允许读取 confirmation。原始响应可能物理包含后段，但分析命令和阶段锁不得提前解析其 outcome 行。

BTC 市场历史已被其他研究广泛查看，因此任何阶段都不称为“从未见过的市场”；这里的独立性是本题固定特征和模型尚未在相应后段运行。

## 指标与成对稳健性

对候选与比较器严格共同的 origin：

```text
MAE = mean(abs(target - forecast))
MSE = mean((target - forecast)^2)
skill_loss(candidate, baseline) = 1 - loss(candidate) / loss(baseline)
R2_OS_zero = 1 - SSE(candidate) / sum(target^2)
R2_OS_hist = 1 - SSE(candidate) / SSE(HIST_MEDIAN)
```

主增量指标是 `DCC_ARX` 相对 `ARX_BASE` 的 MAE skill。另报告 MSE skill、相对 ZERO/HIST_MEDIAN 的 OOS R²、方向准确率、每个 origin 的 `delta_rho` 系数、日历年/固定子段贡献和 DCC 收敛诊断。

成对非循环 moving-block bootstrap：

- 对每个 origin 的候选与 ARX 绝对损失对，按顺序分别使用 5 和 20 个美股交易 origin 块；每种 5,000 次。
- 从所有合法连续块起点有放回抽块，连接后截断为原样本长度；不首尾环接。
- development/evaluation/confirmation seed 分别为 `20260723/20261723/20262723 + block_length`。
- 每次重算 loss ratio skill，保存 5% 分位数；不得用独立抽样或收益 bootstrap 替代。

删年稳健性每次删除一个完整日历年的评分 origin，不重训、不重估 DCC，只重新汇总已经按当时信息生成的预测误差。固定子段同理。

## 冻结通过门

每阶段必须全部通过：

1. 来源、checksum、时间网格、checkpoint/代码/运行时 identity 与同输入干净重演全部通过。
2. development 至少 300 个、evaluation 至少 700 个、confirmation 至少 600 个共同评分 origin；DCC 收敛覆盖满足前述 98%/95%/最长 5 个门。
3. `DCC_ARX` 的 `delta_rho` 系数中位数严格小于 0，负系数 origin 占比至少 65%。
4. 相对 `ARX_BASE`：MAE skill 至少 `+0.5%`，MSE skill 严格大于 0。
5. 5 日和 20 日块 bootstrap 的 MAE skill 5% 分位数都严格大于 0。
6. `R2_OS_zero` 与 `R2_OS_hist` 都至少 `+0.5%`。
7. 固定子段 MAE skill 均不为负：development 按可评分 2019/2020；evaluation 为 2021–2022、2023；confirmation 为 2024–2025、2026H1。
8. 删除任一完整日历年后总体 MAE skill 仍严格大于 0；任一单年贡献的候选减损不得超过全阶段总减损的 50%。若总减损非正，本门自动失败。
9. 候选相对 `ARX_BASE` 的方向准确率不得更差，且候选阶段方向准确率至少 51%。

development 失败即 `DOES_NOT_SUPPORT_STOP`；不打开 evaluation。evaluation 失败同样停止；confirmation 失败则整题不支持稳定预测。来源或实现身份无法建立为 `INSUFFICIENT_EVIDENCE_STOP`。

三个阶段全部通过才输出 `SUPPORTS_PREDICTIVE_CANDIDATE`，仅授权另开成本化策略研究。

## 搜索账本与禁止救援

- 主机制/特征：1。
- DCC 模型/分布/solver：1/1/1。
- 预测模型族：1 个候选增量；3 个固定比较器。
- 预测期间：1。
- 阶段：3 个顺序时间门，不是可择优变体。
- 超参数搜索：0。
- 失败后禁止：NASDAQ/NYSE/全球股指替代、SPY 替代、滚动相关/EWMA、aDCC/cDCC/t 分布、相关性水平、需求权重变换、改变延迟或目标期间、阈值交易、窗口扫描、只选多头/空头、删异常期、加入宏观/估值/链上变量或直接转策略。
- 只允许修复 transport、checksum、确定性的解析错误、明确 API 使用错误或不改变上述语义的实现 bug；必须在 `attempts.md` 留痕并在结果前重新 seal。

## 结果边界

研究不创建产品策略、计划、Demo 操作、资金、凭据、订单或真实账户行为。后续若进入产品 UI/API 创建计划，仍必须另有明确授权，且 AI 必须主动标记 `creator_kind: AI`。
