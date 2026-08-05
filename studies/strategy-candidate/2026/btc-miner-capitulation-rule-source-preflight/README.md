# BTC 矿工投降/恢复 long/cash 规则来源预检

- 研究类型：`STRATEGY_CANDIDATE_SOURCE_PREFLIGHT`
- 访问日期：`2026-07-24`
- 产品基准：`60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- 状态：`NO_GO_UNIQUE_RULE_AND_PIT_DATA_BEFORE_CHECKPOINT`
- 结论：`INSUFFICIENT_EVIDENCE`
- 产品、Demo、账户、资金和订单影响：`NONE`

## 问题与门禁

本次只核查一个问题：是否已经存在一个矿工投降/恢复类公开规则，可以在完全不查看其首次公开日
之后的 BTC 结果前，原样冻结为独立的 BTC spot long/cash transfer。

候选必须同时满足：

1. 首次公开日和首次公开版本可核查；
2. 入场、退出、重复触发和现金状态均由唯一规则定义，而不是只标注“买入区”；
3. 参数在结果之外固定，并披露完整搜索，不能从历史周期事后挑选；
4. 指标身份、日界线、确认延迟、发布时点和历史修订足以 point-in-time 重演；
5. 作者或独立复现报告同一起止区间的 1×BTC buy-and-hold、适用交易成本和完整策略结果。

按用户边界排除 Puell/PU ratio、只有买点没有退出的规则，以及需要拼接另一个未冻结顶部指标才能
补齐退出的组合。本题只做来源预检，不读取 Halpha 市场结果。

## 与已有研究的关系

`research/studies/predictive/2026/btc-hashrate-recovery-next-180d/` 已经研究过单独的
HashRate 30/60 日恢复交叉。该题在 predictor-only preflight 因独立事件不足而停止，没有计算事件
收益；它明确没有测试完整 Hash Ribbons，也不是 long/cash 策略。本题不重演该问题，只审查外部
文献是否已经给出一个可直接冻结的完整策略母规则。

## 预检结论

没有候选通过全部门禁：

- Willy Woo 的 Difficulty Ribbon 和 Glassnode Difficulty Ribbon Compression 只定义压力/买入区，
  没有完整退出；
- Charles Edwards 的 2019 年 Hash Rate Capitulation 与 Hash Ribbons 都是入场研究，结果采用
  “持有至今”或事后可知的 cycle peak，不是可执行退出；
- King、Dale 与 Amigó 把 30/60 日交叉称为 long/short 信号，但没有定义本题要求的连续
  long/cash 账本，也没有 PIT 数据契约、同区间 1×BTC B&H 和适用成本；其 21 个链上指标及调整
  变体均在同一全样本中比较，不能充当无结果择参的独立冻结依据。

因此不创建 checkpoint、代码、数据下载、市场回放或收益结果。把任一买点指标与另一个顶部指标
拼成退出，将产生一个新的、尚未由外部证据固定的策略家族，不是对成熟规则的复现。

## 允许重新开启的证据

只有出现以下证据之一，才值得另开冻结问题：

- 作者在结果揭示前公开注册一个完整 long/cash 状态机、不可变输入身份、可行动时间和成本模型；
- 数据供应商提供可核验的历史版本/发布时间档案，使每个信号可按当时可得信息重建；
- 独立研究原样复现同一规则，并在未参与选参的时期报告成本后结果与同区间 1×BTC B&H。

