# 启封前预注册

## 一次性候选

只检验：

```text
BTC_COINMETRICS_MVRV_MOMENTUM_365D_LONG_CASH_D2_V1
```

研究类型为 `STRATEGY_CANDIDATE`，子类型为
`EXTERNAL_RULE_TRANSLATION_SOURCE_TRANSFER`。

研究者选择数记为 1；外部文章展示过多个 MVRV 用法，因此结论不能声称消除了外部选择偏差。

## 事件顺序

每个窗口独立运行：

1. 对数据标签 `D`，先用 `PriceUSD_D` 执行此前日 `D-1` 安排到该标签的动作。
2. 执行后记录该 fixing 的 equity 和 BTC exposure。
3. 然后读取包含 `D` 在内的连续 365 个完整日 `CapMVRVCur`，计算日 `D` 目标。
4. 日 `D` 目标只能安排到 `PriceUSD` 标签 `D+1`；实际 fixing 时点为
   `D+2 00:00 UTC`。
5. 若目标未变，不交易；若已有待执行动作，不用后来的信号覆盖或排队。
6. 终点只盯市，不强平；终点后待执行动作只报告，不进入收益。

首个窗口信号日为 `D`。候选和 B&H 的共同首个评价 fixing 都是 `PriceUSD_(D+1)`：
候选目标为 BTC 时买入，为现金时保持现金；B&H 总是在该 fixing 买入。该定义避免用策略
何时首次转多来选择基准起点。回撤 running peak 从动作前 `1.0` 初始化，首笔转换成本
必须进入回撤。

零轴判定固定为：

```text
s_d = exact Decimal sum(m[d-364], ..., m[d])
BTC iff 365 * m_d > s_d; equality -> cash
```

禁止 float、epsilon 和信号舍入。诊断除法、财富与 `ln` 使用 precision 80、
`ROUND_HALF_EVEN`，中途不量化；Decimal 输出为普通非指数十进制字符串。

## 情景

- base：每次目标变化扣 0.15%。
- stress：每次目标变化扣 0.50%。
- 固定执行延迟敏感性：只对 `POST_PUBLICATION` stress 把执行价格标签从 `d+1`
  改为 `d+2`，即实际时点再晚一天；其 B&H 在该敏感性的首个延迟后 actionable
  fixing 买入。pending 在两天等待期内保持锁定；中间信号照常计算并记录为 discarded，
  但不覆盖、不排队、执行后也不补做。它只能否证，不能替代主规则。
- 现金收益 0；无杠杆、做空、资金费、借贷、止损或税务。

## 主窗口与门

`MATURE_MARKET` 信号起点 `2017-08-17`，终点 `2026-06-30`：

- base/stress terminal return `> 0`；
- base/stress relative to same-cost B&H `>= 0.25`；
- stress MDD improvement `>= 0.15`；
- stress exposure `[0.35, 0.90]`；
- completed long episodes `>= 3`；
- positive completed episode fraction `>= 2/3`；
- largest positive log episode concentration `<= 0.60`。

完成 episode factor 为退出后现金除以入场前现金，含两次转换成本；终点仍持 BTC 的开放
episode factor 为终点盯市权益除以入场前现金，含入场成本、不含虚构退出成本。只有
`factor > 1` 的 `ln(factor)` 进入集中度；现金且 pending buy 不算开放 episode，
持 BTC 且 pending sell 仍算。无正贡献时门失败。

`POST_PUBLICATION` 信号起点 `2023-02-23`：

- stress terminal return `> 0`；
- stress relative to B&H `>= 0.10`；
- one-more-fixing-delay stress relative to B&H `> 0`。

协议时钟段：

- `2017-08-19` fixing 至 `2020-05-11` fixing；
- `2020-05-11` fixing 至 `2024-04-20` fixing；
- `2024-04-20` fixing 至 `2026-07-01` fixing。

日期均为实际 `00:00 UTC`，不是数据行标签。每段 factor 用终点 post-execution equity
除以起点 post-execution equity；相邻段共享边界 mark 但不重复收益区间，边界转换成本
进入以前一边界为起点的段。stress 相对 B&H 正段数必须 `>= 2`。

## 诊断但不救援

只有 qualification 完成后才可输出：

- 每次 MVRV/SMA365 穿越、安排日、执行 fixing、成本和 episode 收益；
- 三个窗口的 terminal、B&H、relative、MDD、exposure 和 transition count；
- 三个协议时钟段的候选/B&H factor；
- 穿越时 `abs(osc)` 小于 1% 与 3% 的数量，用于显示 current-vintage 边界脆弱性；
- 每个自然年候选/B&H factor；
- 最后一个状态和终点后 pending action。

不得从诊断选择 EMA、均线窗口、确认天数、阈值、成本、起点或仓位。

## 数据门

绑定文件必须与冻结的路径、字节数和 SHA-256 完全一致。解析后必须：

- 5827 个唯一、连续 UTC 日；
- 第一日 `2010-07-18`，最后日 `2026-06-30`；
- `asset == "btc"`；
- `CapMVRVCur`、`PriceUSD` 均存在、有限、严格为正；
- 两个度量必须是 JSON decimal string，数字 token 和 `null` 均失败；
- timestamp 恰为 `YYYY-MM-DDT00:00:00.000000000Z`；
- 根对象无未声明分页，行无重复对象键；
- 根对象只允许必需的 `data` 及可选的 `next_page_token`、`next_page_url`，分页值必须
  缺失或为 `null`；
- 行只允许四个必需字段，以及两个度量各自可选且成对出现的 `-status`、
  `-status-time`；status 只允许 `reviewed/revised`，`flash` 因截止后已超过 23 日而
  视为来源质量失败。status-time 必须是以 `Z` 结尾、0–9 位小数秒的 ISO 8601 UTC
  时间，且不早于行标签 `D+1 00:00 UTC`、不晚于固定获取时间。

任一失败即 `CANNOT_DETERMINE`，不删除、填充、插值、重取或换源。

## 结论映射

- 来源或重放身份失败：`CANNOT_DETERMINE`。
- 任一经济门失败：`DOES_NOT_SUPPORT`。
- 全部门通过：`SUPPORTS_WITHIN_SCOPE`，只支持 current-vintage 历史压力结果和另行申请
  append-only forward validation；不授权 Demo 或真实交易。
- 未有效 seal、协议审查失败或尚未运行分析：`INSUFFICIENT_EVIDENCE`。
