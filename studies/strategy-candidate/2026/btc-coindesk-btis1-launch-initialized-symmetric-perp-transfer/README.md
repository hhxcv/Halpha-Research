# CoinDesk BTIS1 发布后初始化信号的 0.5–1.5x BTC 永续迁移

- 研究类型：`STRATEGY_CANDIDATE`
- 开题日期：`2026-07-24`
- 产品基准：`60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `mechanism_family_id`：`BTC_COINDESK_BTIS1_TREND_2026`
- `candidate_family_id`：`BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_TRANSFER_2026`
- `candidate_id`：`BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_SYMMETRIC_PERP_2026`
- 状态：`SEALED_BEFORE_SOURCE_PREFLIGHT_OR_OUTCOME`
- 产品、Demo、账户、资金与订单影响：`NONE`

## 为什么必须现在冻结

本题与
[`btc-coindesk-btis1-launch-initialized-spot-transfer`](../btc-coindesk-btis1-launch-initialized-spot-transfer/)
共用同一个 CoinDesk BTIS1 趋势信号，不能算作独立机制。它是本家族在读取任一版本 BTI 路径、
仓位、交易或经济结果前预先声明的第二个、也是最后一个配置变体：

1. `spot 0–1x`：正式 BTIS1 风险配置语义的 Binance Spot 迁移；
2. `perp 0.5–1.5x`：以 1x 为中性、在强弱趋势两侧对称增减 0.5x 的受限杠杆迁移。

两个变体必须各自通过自己的冻结门，不能看完结果后选择胜者、修改映射或继续增加第三个变体。
冻结本题不是对 spot 结果的救援；截至开题时，spot 新题尚未抓取来源或计算任一经济结果。

## 冻结问题

从 `2023-10-16` 起，使用发布后初始化的 CoinDesk BTIS1 五档趋势信号，把 Binance USD-M
BTCUSDT 永续合约的目标多头敞口映射为 `0.5/0.75/1/1.25/1.5x`。在真实资金费、合约与标记价
差异、固定执行延迟、保守换手成本和小时级偿付能力约束后，它能否：

1. base 与 stress 都跑赢同起点的 1x Binance Spot BTC B&H；
2. stress 相对 B&H 至少多 10%，且绝对终值高于初始资本；
3. base 与 stress 的小时级最大回撤均不差于 B&H；
4. 两个连续、预先固定的子区间在 stress 下都跑赢重置 B&H；
5. 全程不触发冻结的 50% 权益/多头名义价值偿付缓冲门。

全部通过也只表示值得另行授权 Demo/paper 前向验证，不授权真实账户、资金或订单动作。

## 信号与目标敞口

raw BTI、发布后初始化、合格再平衡日和最多移动两档完全继承 sibling spot 新题：

- 每天纽约 15:00–16:00 的 Binance Spot BTCUSDT `1h` close，四舍五入到两位小数；
- 最近 180 个连续日历日，半衰期交叉 `1/5`、`2.5/10`、`5/20`、`10/40`；
- 短 EWMA 大于等于长 EWMA 为 `+1`，否则 `-1`，四项均值为
  `-1/-0.5/0/0.5/1`；
- `2023-10-16` 首次 `applied=当天 raw`，以后每个合格日最多移动两档；
- 周一至周五且排除冻结的 Federal Reserve 标准闭行日；
- `2026-06-30` 仅期末盯市，不计算或应用新目标。

本题唯一新增的配置语义是：

`target_leverage = 1 + 0.5 * applied_indicator`

即五档严格映射为 `0.5/0.75/1/1.25/1.5x`，只允许多头，不做空。1x 是 neutral；
任何结果后不得改成非对称映射、波动目标、止损、现金滤波或更高杠杆。

## 执行、资金费与账本

- base：合格日 `21:00 ET` 的 USD-M BTCUSDT 合约 `1h` open，单边名义换手成本 `20 bp`；
- stress：合格日 `22:00 ET` 的同合约 `1h` open，单边名义换手成本 `50 bp`；
- 策略以 1 单位 USDT 权益和零仓位开始；USDT 现金收益为零；
- 合约盈亏按 Binance USD-M 线性多头数量与官方 mark-price 变化逐小时结算；
- 每个官方 funding event 在其 `calc_time`、用该小时 mark-price open 代理结算标记价：
  `funding_cashflow = -quantity * mark_price * effective_rate`；
- base 的 `effective_rate=archived_rate`；
- stress 的 `effective_rate=rate + 0.25*abs(rate)`，即正资金费放大 25%，负资金费收益削减 25%；
- 资金费先于同一时间戳的动作；冻结时段内预计不会重合，但实现仍必须确定性处理；
- 换仓数量必须解出“成本及成交价/标记价差后，标记名义价值等于目标杠杆乘以成本后权益”的精确根，
  不得用忽略成本或 basis 的近似；
- 期末只按标记价盯市，不平仓，不收取虚构终止卖出成本；
- 连续数量用于规模无关研究；交易所步长、最低名义、账户档位和真实保证金设置必须留到另行授权
  Demo 按实际资本检查，当前结果不得声称可直接下单。

## 小时级风险门

从首次建仓到各场景终点，每个实际消费的 mark-price `1h` bar 都必须检查：

- 小时 open、high、low、close 有限、为正且 OHLC 顺序合法；
- 逐小时权益与数量有限，权益严格为正；
- 对多头用该小时 mark low 计算保守小时内权益：
  `equity_at_low = equity_at_open_after_events + quantity*(mark_low-mark_open)`；
- 若持仓名义价值大于零，则
  `equity_at_low / (quantity*mark_low) >= 0.50`，否则研究前置风险门失败；
- 不把该门描述为 Binance 历史 liquidation-price 精确复制。它只是固定的、与账户档位无关的
  研究缓冲；Demo 仍须按当时账户与交易所规则复核，不能从该门推断真实账户必然不会被清算。

任何小时缺失、重复、非整点、无效、来自错误冻结对象或缓冲失败，都不能用插值、重采样、替代对象、
替代场所或临时减仓修复。每个 Spot、contract、mark 与实际 funding key 必须由其 UTC 时间唯一映射到
冻结的规范 `source_object`；`2026-07-01` 的终点 Spot、mark 和可能实际消费的 funding 只允许来自各自
daily 对象。终点没有 contract 动作，因此不虚构 contract 消费 key，但 daily contract 对象仍保留在闭合清单中。

## 基准、区间与经济门

- B&H：在各场景首次执行时点用 Binance Spot BTCUSDT open 一次性买入 1x BTC，支付同场景
  初始成本，之后逐小时按 Spot open 盯市，期末不卖；
- 完整：`2023-10-16` 首次动作至 `2026-06-30` 各场景固定当地时点；
- `EARLY`：`2023-10-16` 首次动作至 `2025-02-21` 边界盯市，边界不应用新目标；
- `LATE`：资本重置为 1，在 `2025-02-21` 应用当天目标，至 `2026-06-30`；
- 最大回撤包含初始权益 1、首次建仓成本、资金费和全部逐小时权益。

来源身份、消费 key、确定性重算和偿付缓冲是先决条件。以下八项必须全部为真：

1. `base.strategy_terminal > base.bh_terminal`
2. `stress.strategy_terminal > stress.bh_terminal`
3. `stress.strategy_terminal > 1`
4. `stress.relative_to_bh >= 0.10`
5. `base.strategy_mdd >= base.bh_mdd`
6. `stress.strategy_mdd >= stress.bh_mdd`
7. `EARLY.stress.relative_to_bh > 0`
8. `LATE.stress.relative_to_bh > 0`

其中最大回撤为负数，故第 5、6 项表示策略回撤不更差。先决条件失败为
`INSUFFICIENT_EVIDENCE`，任一经济门失败为 `DOES_NOT_SUPPORT`，全部通过才可
`SUPPORTS_WITHIN_SCOPE_FOR_SEPARATELY_AUTHORIZED_DEMO_OR_PAPER_FORWARD_VALIDATION_ONLY`。

## 当前禁止

当前已完成 outcome-free 代码、纯合成自检与语义封印，尚未完成独立预结果审查。不得抓取本题市场对象、运行真实来源前置检查、
计算 BTI 路径、仓位、资金费、收益、回撤或相对 B&H。不得进入 Demo、产品、账户、资金或订单。
