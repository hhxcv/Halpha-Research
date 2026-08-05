# BTC Cheah TSMSV 均值方差分配策略来源预检

- 研究类型：`STRATEGY_CANDIDATE`
- 开题年份：`2026`
- 来源访问截止：`2026-07-23`
- 状态：`NO_GO_EXACT_PREDICTOR_AND_ABSOLUTE_BENCHMARK_BEFORE_CHECKPOINT`
- 结论：`INSUFFICIENT_EVIDENCE_STOP`
- 市场结果数据边界：`PAPER_REPORTED_RESULTS_ONLY`
- 产品影响：`NONE`

## 冻结前问题

Cheah 等人报告的 `TSMSV`（12 日 BTC 时间序列动量经波动率缩放）能否从公开论文中被无歧义地
提取，并冻结为一个 0–100% BTC / 现金、7 日调仓、成本后与同起点 1x BTC buy-and-hold 比较的
样本后 transfer？

预检必须在查看 transfer 期行情前闭合：

1. BTC 与无风险收益的精确输入序列、日界线和复权；
2. `TSM`、`VOL`、`TSMSV` 的公式、尺度和滞后；
3. 预测回归、初始化、7 日重叠收益和递归更新；
4. 120 日方差预测在 7 日 horizon 下的缩放；
5. 权重、调仓、成交时点、现金收益和成本账本；
6. 与 1x BTC 持有的绝对终值、回撤和独立时间边界。

任一核心定义需要利用论文统计量或 transfer 结果倒推，即停止，不创建 checkpoint，不运行回测。

## 来源报告的机制

论文将 2011-10-13 至 2019-01-01 的 BTC 日频数据用于 33 个候选预测变量的比较，并把
2014-05-29（第 901 个观测）以后作为递归 forecast evaluation period。作者报告：

- `TSM` 是过去 12 日复合 BTC 超额收益；
- `VOL` 是过去 12 日 BTC 日收益标准差；
- `TSMSV` 是“TSM scaled by VOL”；
- 使用 expanding-window 单变量 OLS 预测 7、14、21、28 日平均超额收益；
- 资产权重为预测收益除以风险厌恶系数 5 和预测方差，并截断至 `[0, 1]`；
- 方差使用过去 120 日移动窗口；
- forecast horizon 与 rebalance frequency 相同；
- 7 日 TSMSV 的年化 CER gain 为 21.06%，计入作者的交易成本后为 18.91%。

这些是论文样本内/伪样本外报告，不是 transfer 的独立证据。

## 预检结论

`INSUFFICIENT_EVIDENCE_STOP`

最重要的输入 `TSMSV` 没有公式。论文只写“scaled by VOL”，既没有除法或乘法符号，也没有说明
VOL 是否年化、是否取倒数、是否设下限。其汇总统计量看起来更接近 `TSM / VOL`，但用已报告统计量
反推定义会违反 checkpoint 前冻结。正文又称该指标在低波动时缩小动量、高波动时放大动量，这与常见
反波动率缩放及其经济解释相反，使歧义不能靠术语消除。

即使假设一个 TSMSV 公式，论文的经济结果仍不能回答本项目问题：

- CER gain 的 benchmark 是使用 prevailing mean forecast 的另一个动态分配器，不是 1x BTC
  buy-and-hold；
- 没有报告同起点绝对终值、最大回撤、尾部损失或对 B&H 的胜负；
- 33 个预测变量先按全样本 in-sample 显著性和 R²筛选，再强调选中的“样本外”结果，存在变量选择
  使用评价期信息的问题；
- 原始 BTC venue/series 未指定，作者代码未公开；
- 7 日 horizon 下预测收益、预测方差和 120 日窗口的尺度没有闭合。

因此不能把 21.06% 或 18.91% CER gain 转述为“收益超过 BTC 持有”，也不能用 Binance 数据和
常见 `momentum / volatility` 实现静默补齐。

