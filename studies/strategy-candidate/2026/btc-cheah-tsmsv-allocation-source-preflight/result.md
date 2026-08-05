bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 来源预检结果

- 状态：`NO_GO_EXACT_PREDICTOR_AND_ABSOLUTE_BENCHMARK_BEFORE_CHECKPOINT`
- 结论：`INSUFFICIENT_EVIDENCE_STOP`

## 判定

TSMSV 是一个经济上可解释、复杂度有限的研究方向，但公开论文缺少它最核心的数学定义。用常见的
`12-day momentum / 12-day volatility` 代替会形成 Halpha 自己的新规则；用论文汇总统计量选择
除法、年化或 volatility floor 则属于 outcome-informed specification。

论文报告的 21.06% 和成本后 18.91% 是相对 prevailing-mean 动态分配器的年化 CER gain，不是
策略累计收益，更不是相对 1x BTC buy-and-hold 的超额终值。加上 predictor 全样本筛选、BTC
series 身份和 7 日方差尺度未闭合，当前证据不足以创建 checkpoint。

所以本方向停在 source preflight：

- 不生成 TSMSV 近似序列；
- 不使用论文结果选择乘法、除法、年化或 volatility floor；
- 不下载或查看 2019 年后的 transfer 行情；
- 不运行回测或参数敏感性；
- 不把 CER gain 计入合格候选数量。

## 重开条件

只有同时取得以下材料，才允许重新评估：

1. 作者公式或代码，唯一说明 TSMSV、VOL 尺度和零/极低波动处理；
2. 作者使用的 Bitcoincharts symbol、日界线、缺失值和价格身份；
3. 7 日 forecast、120 日 variance、权重和 rebalance 的完整 horizon scaling；
4. 可执行成交时点、现金收益和同 venue 的部分目标仓位成本账本；
5. 在查看独立结果前冻结与 1x BTC buy-and-hold 的绝对终值、回撤和时间稳定性门槛；
6. 一个未用于 predictor、公式、数据源或参数选择的真正独立区间。

如果未来直接设计一个 `momentum / volatility` 规则，应明确承认它是新机制实例，不得继承论文的
CER、显著性或“样本外”标签。

## 未发生的工作

- 未读取 2019 年后 BTC、TSM、VOL、TSMSV、权重或收益；
- 未运行回测、参数搜索、成本模拟或 benchmark；
- 未创建 checkpoint、研究代码、测试、Demo 或产品策略；
- 未改动产品代码、配置、L4、数据库、凭据、资金或订单；
- 未 stage、commit 或 push。
