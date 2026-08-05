# 来源预检结果

结论：`INSUFFICIENT_EVIDENCE`

状态：`NO_GO_UNIQUE_RULE_AND_PIT_DATA_BEFORE_CHECKPOINT`

## GO / NO_GO 表

| 外部候选 | 首次公开版本 | 唯一 long/cash 入退出 | PIT 数据与发布时点 | 同区间 B&H 与成本 | 判定 |
|---|---|---:|---:|---:|---|
| Woo Difficulty Ribbon | 2019-08-01 可核查 | 否：压力/买入区，无退出 | 否 | 否 | `NO_GO` |
| Edwards Hash Rate Capitulation 50D | 2019-08-05 可核查 | 否：只有买入，退出未定义 | 否 | 否 | `NO_GO` |
| Edwards Hash Ribbons 30/60 + 10/20 | 2019-10-30 可核查 | 否：只有买入；cycle peak 是事后终点 | 否：首次代码后续修复重绘并更换来源 | 否 | `NO_GO` |
| Glassnode Difficulty Ribbon Compression | 官方定义和 `0.05` 展示阈值可核查 | 否：只有区域解释 | 否：无本题所需历史 vintage/发布账本 | 否 | `NO_GO` |
| King–Dale–Amigó blockchain ribbons | 正式论文与 2024-02-11 arXiv 可核查 | 否：long/short 信号研究，不是连续 long/cash 账本 | 否 | 否 | `NO_GO` |

## 最接近者仍不可冻结的原因

规则形式最接近的是 King–Dale–Amigó 的 30/60 日交叉；矿工投降语义最接近的是 Edwards
Hash Ribbons。前者缺少无结果择参、PIT 输入、long/cash 执行账本、成本与 B&H，后者根本没有
规则化退出。两者都不能通过“成熟外部规则直接复用”的门禁。

## 可触达率

- 原作者规则文章与首次发布日期：`HIGH`
- Blockchain.com / Coin Metrics 当前定义和 current-vintage 序列：`HIGH`
- 唯一且完整的 BTC long/cash 状态机：`ABSENT`
- 原作者历史信号的 point-in-time 数据版本与发布时间：`LOW / ABSENT`
- 同规则、同起止、成本后 1×BTC B&H 比较：`ABSENT`
- 值得建立 checkpoint 和本地市场回放：`NO`

## 实际边界

没有创建 checkpoint、代码、行情缓存、信号、事件日期或收益结果；没有查看首次公开后的本地市场
结果，也没有进行产品、Demo、真实账户、资金或订单操作。

