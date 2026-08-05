# 预注册：Coin Metrics NUPL 0 / 0.70 BTC 周期仓位复现

动态状态只以 `checkpoint.json` 为准；本文只拥有冻结语义，不复制动态状态。

## 冻结问题

在 current-vintage Coin Metrics 数据、完整日后延迟执行和显著成本下，外部锚定的 NUPL `<0` 入场、`>=0.70` 退出规则，能否在共同最早历史与论文起点扩展窗口两套现金起步模拟中都产生比同起点 buy-and-hold 更高的财富和更低的日频最大回撤，并且不由单一交易 episode 主导、在冻结日历分段中达到最低稳定性？

## 数据与时点

- 唯一信号：`CapMVRVCur`；报告值 `NUPL=1-1/CapMVRVCur`。
- 唯一价格：Coin Metrics `PriceUSD`。
- 日期标签 `D` 代表完整 UTC 日；只能在该日结束后使用。
- base 在标签 `D+1` 的 fixing 执行，成本每次转换 `0.002`。
- stress 在标签 `D+2` 的 fixing 执行，成本每次转换 `0.01`。
- 缺失、空值、重复、非连续日期、非正指标/价格，或执行日位于模拟窗口内却缺少该日价格，均为 `CANNOT_DETERMINE`；执行日严格晚于窗口末日的末端待办合法保留并报告，不补取未来价格，也不延后到下一可用日。

## 状态机

每个模拟从 `cash=1, btc=0, pending=None` 开始。

对每个日期标签 `D`，严格且唯一的事件顺序是：

1. 若有执行日为 `D` 的待办，先用 `PriceUSD_D` 执行：BUY 以 `cash*(1-cost)/PriceUSD_D` 取得 BTC，SELL 以 `btc*PriceUSD_D*(1-cost)` 取得现金，并清空待办；
2. 用执行后的 `cash + btc*PriceUSD_D` 记录当日收盘权益与是否持有 BTC；
3. 若待办为空，立即用同一标签 `CapMVRVCur_D` 和执行后的持仓评估恰好一次：空仓且 `<1` 安排 BUY，持仓且 `3*CapMVRVCur_D>=10` 安排 SELL；
4. 新待办的执行日固定为 `D+lag`；未到期期间不评估新信号，也不允许第二张待办；
5. 样本末不强制卖出，BTC 以末日 `PriceUSD` 计价；末端未执行订单只报告；
6. 现金收益为 0，无杠杆、做空、分层仓位、再平衡或风险过滤。

`D+1/D+2` 是 current-vintage 上的合成价格滞后，不是历史信号发布时间证据。缺少逐日 point-in-time 指标版本意味着本题不能支持“历史上当时已可见且可交易”的结论。

每个窗口的 B&H 在首日 fixing 以 `1*(1-cost)/PriceUSD_start` 买入并一直持有，末日不强制卖出。

## 固定窗口与日历分段

- `EARLIEST_AVAILABLE`：2010-07-18 至 2026-06-30；
- `PAPER_START_EXTENDED`：2013-12-07 至 2026-06-30；只复用论文起点，末日比论文样本晚，不是精确论文窗口。

`EARLIEST_AVAILABLE` 固定四个连续日历分段：

1. `PRE_PAPER_CALENDAR`：2010-07-18 至 2013-12-06；
2. `CALENDAR_2013_2017`：2013-12-07 至 2017-12-31；
3. `CALENDAR_2018_2021`：2018-01-01 至 2021-12-31；
4. `CALENDAR_2022_2026H1`：2022-01-01 至 2026-06-30。

分段收益使用分段开始前一日权益作为分母；首段使用初始权益。这样四段连续分割全部日度变化，不在边界重置仓位。分段是在已知历史后设置的判断性稳健性切片，不是独立发现的牛熊周期，也不制造独立样本。

## 指标定义

- 终值：样本末现金加 BTC 市值；
- 相对 B&H：`strategy_terminal / bh_terminal - 1`；
- 日频 MDD：`min_t(E_t / max(1,E_1,...,E_t) - 1)`；首次买入成本后的当日权益包含在序列中；改善为 `strategy_mdd - bh_mdd`；
- 完整交易：一次 BUY 后已有 SELL；交易收益包含两次场景成本；
- 末端开放 episode：一次 BUY 后截至样本末仍未 SELL，以末日盯市权益除以该次 BUY 前投入现金减一；包含买入成本，不虚构卖出或卖出成本；
- 暴露率：每日收盘持有 BTC 的天数 / 总评估天数；
- 正 episode 集中度：所有正的完整交易和正的末端开放 episode 的自然对数财富贡献 `ln(1+r)` 中，最大值 / 正贡献总和；少于三笔正完整交易仍直接失败，末端开放 episode 不能绕过集中度门；
- 分段相对 B&H：分段策略财富因子 / 同分段 B&H 财富因子 `-1`。

所有计算固定使用 Python `Decimal`、精度 `80`、`ROUND_HALF_EVEN`；对数是同一上下文的 `Decimal.ln()` 自然对数。所有门使用未舍入值。落盘数值使用固定点十进制、去除无意义尾零、小数点和负零，禁止指数形式。主实现与独立解析/状态机重放必须逐日终值、订单、完整交易、末端开放 episode、指标和门布尔值完全一致，无容差。

## 冻结门

只有以下全部通过才为 `SUPPORTS_WITHIN_SCOPE`：

1. 原始请求、分页、哈希、完整日期和逐字段身份闭合；
2. base 与 stress 的 `EARLIEST_AVAILABLE` 相对 B&H 均 `>=0.25`；
3. base 与 stress 的 `PAPER_START_EXTENDED` 相对 B&H 均 `>=0.25`；
4. stress 下两窗口的日频 MDD 改善均 `>=0.15`；
5. `EARLIEST_AVAILABLE` stress 至少三笔完整交易，且每笔完整交易净收益严格 `>0`；
6. `PAPER_START_EXTENDED` stress 至少两笔完整交易，且每笔完整交易净收益严格 `>0`；
7. `EARLIEST_AVAILABLE` stress 至少三个固定日历分段相对 B&H 严格 `>0`；
8. `EARLIEST_AVAILABLE` stress 的完整交易按 BUY 信号日所属分段归属，至少覆盖三个不同固定日历分段；
9. `EARLIEST_AVAILABLE` stress 暴露率在 `[0.35,0.85]`；
10. `EARLIEST_AVAILABLE` stress 至少三笔正完整交易，包含末端开放 episode 的正自然对数利润集中度 `<=0.50`；
11. 主实现与重放的来源身份、逐日状态摘要、订单、交易、未舍入指标、门和结论完全一致。

两个窗口从 2013-12-07 起高度重叠，只是起点敏感性检查，不是两份独立证据。25%、15 个百分点、35%–85% 与 50% 都是已接触外部历史后冻结的判断性经济门槛，没有经过统计显著性、数据窥探或多重选择校正；它们分别要求足够经济余量、实际回撤改善、非退化暴露和非单一 episode 主导，但不构成统计置信保证。

## 结果顺序与诊断

顺序固定为：设计与代码复审 → seal → fetch → preflight → pre-result lock → main analysis → independent replay → exact qualification → fixed diagnostics。

qualification 持久化并绑定 result/replay 之前，不得输出阈值日期、交易日期、单笔收益或供应商差异。门后只允许一次性输出：

- base/stress 的冻结交易与 pending 列表；
- 信号日 `CapMVRVCur/NUPL` 与执行 fixing；
- Coin Metrics 原始阈值信号日与论文已公布中央规则日期的机械差异；延迟执行日另列，不与论文信号日混为一谈；
- 四个日历分段的固定指标明细。

诊断不能改变结论。

## 禁止救援与结论边界

禁止改阈值、等号、滞后、成本、起止日、日历分段、供应商、现金收益、强制平仓、窗口、门槛或引入宏观/趋势/波动/渐进仓位过滤。数据/身份不闭合为 `CANNOT_DETERMINE`；任一经济门失败为 `DOES_NOT_SUPPORT`。

通过只支持：current-vintage 合成滞后历史压力复现值得另行申请 paper/Demo 前瞻发布时点与真实成交验证。它不证明历史信号当时可得、因果或未来稳定，不授权 Demo、真实账户、资本或订单。
