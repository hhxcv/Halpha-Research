# BTC / 美国日度 EPU 14 日预测来源预检

- 研究类型：`PREDICTIVE_SOURCE_PREFLIGHT`
- 访问截止：`2026-07-24`
- 产品基线：`60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- 精确论文复刻：`NO_GO_EXACT_CHEAH_REPLICATION`
- 新 PIT 转移方法：`METHOD_SEAL_YES_WITH_MANDATORY_GATES`
- 当前无密钥 ALFRED human-form 来源：`NO_GO_SOURCE_REACHABILITY`
- 市场结果数据边界：`PAPER_REPORTED_RESULTS_ONLY`
- 产品、Demo、账户、资金与订单影响：`NONE`

## 冻结前问题

Cheah、Luo、Zhang 与 Sung 报告，美国经济政策不确定性（`PU`）对未来
7、14、21、28 日 BTC 平均对数超额收益具有样本内和递归样本外预测力。14 日结果兼具
正的样本外 `R²`、显著 Clark-West 统计量与成本后 CER 增益。

本预检只回答两个先于 BTC 结果的问题：

1. 公开材料是否足以唯一复刻论文的 14 日预测与资产配置结果；
2. 若不能，官方历史版本数据是否足以另立一项保守、可重演、不得冒充论文复刻的
   Halpha PIT 预测研究。

在这两个问题闭合前，不下载或读取本题的 BTC 行情，不拟合模型，不计算信号、收益或门。

## 外部研究实际支持的内容

开放稿可以确认：

- 论文 BTC 样本为 `2011-10-13` 至 `2019-01-01`；
- `PU` 是 policyuncertainty.com 的美国 Economic Policy Uncertainty Index 水平；
- 目标为
  `y_t^(14) = (1/14) * sum(RET_(t+1), ..., RET_(t+14))`，
  即重叠的未来 14 日平均日度 BTC 对数超额收益；
- 预测回归是带截距的单变量 OLS，并采用递增窗口；
- 样本外评价从 `2014-05-29`、论文所称第 901 个 observation 开始；
- 14 日 `PU` 的论文报告样本外 `R²` 为 `0.86%`，Clark-West 统计量为 `2.58`；
- 资产配置权重写为预测收益除以风险厌恶系数与预测方差，风险厌恶系数为 5，
  权重截断至 `[0, 1]`，并使持有期与预测 horizon 一致；
- 论文报告的 14 日 `PU` 成本后 CER gain 为 `9.19%`。

这些数字只是外部筛选依据。CER gain 的比较对象是 prevailing-mean 动态分配器，
不是 1x BTC buy-and-hold；它既不是策略累计收益，也不是 Halpha 候选通过门的证据。

## 精确复刻为什么停止

公开稿不足以唯一确定以下关键语义：

1. 文中对递归估计截止写法不一致，无法唯一判断每次回归可纳入哪些已经成熟的重叠标签；
2. predictors 被标准化为一个标准差，但未说明样本外递归时使用全样本还是当时扩展窗统计量；
3. 14 日平均日收益预测进入权重前是否乘以 14；
4. 120 日预测方差是日度还是 14 日持有期方差，以及是否做 horizon scaling；
5. 具体 BTC venue/series、日界线、无风险收益、动作时间和可成交价格；
6. `2014-05-29` 被称为第 901 个 observation，但从论文日历起点到该日并非 901 个连续
   日历观察，公开材料和代码都没有解释缺失日与有效行口径；
7. policyuncertainty.com 的日度序列每天都会回改此前 30 日；论文未保存逐日历史版本；
8. ALFRED 对 `USEPUINDXD` 的可查询历史版本从 `2014-03-27` 才开始，不能还原
   2011 至该日前每个 observation 当时的版本和可达时点；
9. ALFRED 的 real-time start 只有日期，没有历史日内可用时间，不能证明同日信号在某个
   BTC fixing 前已经可见。

任何一个缺口都直接影响预测、仓位或成交。用论文汇总收益反推这些定义会形成结果驱动规格，
因此精确复刻在 checkpoint 前停止。

## 为什么允许另立 PIT 转移研究

这不等于否定 EPU 机制。官方 ALFRED 能针对 `2014-03-27` 以后任意历史日期给出
“该日期实际存在的数据版本”；无需登录的 ALFRED graph CSV 在本次预检中也已成功返回
指定 vintage，并在列名中写入 vintage 日期。

因此方法上可以另立一项新的、事前承认差异的研究：

- 每个决策时点只使用一个冻结的 ALFRED 历史 vintage；
- 为弥补没有日内时间戳，后续协议采用动作日 `t` 的 `t-4` 日历日
  as-of cutoff：即使把 ALFRED vintage date 保守解释为 America/Chicago 当日结束，
  到 `t-1 23:55 UTC` 信号时点仍约有 65 小时 55 分缓冲；`t-3` 最坏仅约
  41 小时 55 分，明确禁用；
- 每次递增 OLS 只纳入其未来 14 日标签在决策前已经完全成熟的训练行；
- predictor 的标准化不需要单独选择：带截距单变量 OLS 对同一训练窗内的仿射缩放不变，
  实现直接使用 EPU 原始水平；
- 只评估预测增量后，再评估一个独立冻结的 BTC/现金执行映射；
- 不继承论文的权重、方差缩放、CER 数字或精确复刻身份；
- ALFRED 原始响应必须在结果前保存，记录 URL、获取时间、字节数与 SHA-256；
- 当前 FRED CSV、当前 policyuncertainty.com CSV 或未来版本不得替换任一历史 vintage。

这是一项新的 source transfer。它需要单独的 protocol checkpoint 与独立审查后才能接触
BTC 结果。

后续来源可达性审查已经在任何 BTC 结果前完成。完整历史 `type=3` 修订不能通过当前
无密钥 ALFRED human-form 稳定取得，因此本次来源合同停止，未进入模型或策略计算。
这不否定上述方法定义，只表示该方法在当前冻结来源身份下不可执行。

## 本次没有发生的工作

- 未为本题下载、读取或计算 BTC 行情、收益、信号或模型；
- 未创建预测 checkpoint、策略 checkpoint、实现代码或测试用例；
- 未执行参数搜索、窗口搜索、成本敏感性或 benchmark；
- 未执行 Demo、产品、数据库、凭证、账户、资金或订单操作；
- 未 stage、commit 或 push。
