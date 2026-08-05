# 预注册

## 身份与结论强度

- `research_type`: `STRATEGY_CANDIDATE`
- `mechanism_family_id`: `BTC_PRICE_TREND_LONG_CASH_2026`
- `candidate_id`: `FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V2`
- `source_attempt_version`: `2`
- `trial_count`: `1`
- `historical_blindness`: `NO`；BTC 广泛历史和同族结果已经暴露。
- `exact_candidate_outcome_at_freeze`: `NOT_COMPUTED`
- `product_effects`: `NONE`

问题：唯一 Faber 10M 规则在固定 Binance Spot BTCUSDT 历史、下一月 `00:01Z` 执行和
15/30bp 单边成本下，是否同时通过绝对 B&H、MDD、context 稳定性与最低行动样本门？

## 冻结信号与行动

1. 只用完整 UTC 自然月。月 `m` 的 `C_m` 是该月最后一个完整 `1d` bar 的 close。
2. `SMA10_m = (C_m + C_m-1 + ... + C_m-9) / 10`。
3. `C_m > SMA10_m` 时下一月目标为 `1`；否则为 `0`。等号严格归现金。
4. 需要 10 个连续、完整、有效月；不足时保持现金。
5. 月 `m` 完全闭合后，目标只在下一自然月首日 `00:01:00Z` 改变，执行代理为该官方
   spot `1m` bar 的 open。`00:00`、月末同 close、邻近分钟和日线 open 均禁用。
6. 目标 `1` 是全部成本后财富持有未杠杆 BTC spot；目标 `0` 是 USDT，名义收益 0。
7. 无借币、杠杆、做空、funding、staking、Simple Earn 或税务模型。
8. 目标不变不交易。`0->1` 时 `BTC_qty = pre_trade_wealth * (1-c) / execution_price`；
   `1->0` 时 `cash = BTC_qty * execution_price * (1-c)`。
9. 每个 period 终点先按同一 `00:01` open 盯市；若仍持 BTC，再支付一次单边成本并
   强制清算至 USDT。终点不执行刚闭合月的新信号。

成本固定：

| 情景 | 单边成本 |
|---|---:|
| base | `0.0015` |
| stress | `0.0030` |

base/stress 的信号、目标和行动时间必须完全一致；成本不得反馈到信号。

## 固定期间与重置

| 期间 | start | end |
|---|---|---|
| full | `2018-07-01T00:01:00Z` | `2026-07-01T00:01:00Z` |
| context_1 | `2018-07-01T00:01:00Z` | `2021-07-01T00:01:00Z` |
| context_2 | `2021-07-01T00:01:00Z` | `2024-07-01T00:01:00Z` |
| context_3 | `2024-07-01T00:01:00Z` | `2026-07-01T00:01:00Z` |

每个期间独立以 `1 USDT`、目标 0 开始，但 start 当月行动使用 start 前一日已经完整闭合
的 10 月信号。期间为半开 `[start,end)`：full 在每个中间月初继续调仓；context 在 end
强制清算，下一 context 在同一时刻重新从 1 USDT 计算并应用当时已闭合信号。

首个 full/context_1 信号使用 `2017-09..2018-06` 十个完整月。full 最后一次常规月度
行动在 `2026-06-01T00:01Z`，使用 `2026-05` 信号；`2026-07-01T00:01Z` 只强制清算，
不执行 `2026-06` 新信号。

## benchmark

每个 period 和每个成本情景单独重置：

1. 初始财富 1 USDT；
2. start 的同一 `00:01` open 买入 BTC，支付相同单边成本；
3. 中间不交易；
4. end 的同一 `00:01` open 卖回 USDT，支付相同单边成本。

这是 1x 未杠杆 BTC buy-and-hold。不得换成 0.5x、连续多头不清算、波动率目标、另一起点
或无成本基准。

## 权益路径与 MDD

每个 strategy/benchmark 路径按以下顺序构造：

1. 初始 `1`；
2. 每个 `00:01` 的行动前盯市财富；
3. 若发生交易，加入扣除单边成本后的财富；
4. 每个自然月首日严格按时间先后切分：
   - 若 `00:01` 前持 BTC，先加入 row 0 (`00:00:00–00:00:59`) 的 minute-0 low 权益；
   - 再加入 `00:01` 行动前 mark，发生交易时再加入成本后 mark；
   - 若行动后持 BTC，加入 rows 1..1439 (`00:01–23:59`) low 的最小值权益，再加入
     该日 close；行动后现金则加入不变现金；
5. 非月首日持 BTC 时依次加入完整 `daily_low` 与 `daily_close`，现金则不变；
6. 终点若执行前持 BTC，先加入终点日 minute-0 low，再加入 `00:01` mark 和强平成本后
   财富；现金只加入 `00:01` mark。

B&H 在 period start 的 `00:01` 才买入，因此 start 日只纳入 post-action low；中间日期
没有月度动作，继续使用完整 daily low；period end 因此前持 BTC，先纳入 minute-0 low，
再在 `00:01` 卖出。该 MDD 是固定 minute-split-first-day 与 daily-low/daily-close 代理，
不是真实 tick 最大回撤。

`MDD = min_t(E_t / max(E_0,...,E_t) - 1) <= 0`。所有报告和门值用
`0.000000000000000001`、`ROUND_HALF_EVEN` 规范化；`strategy_mdd >= bh_mdd` 表示不更差。

## 来源与结果前顺序

唯一来源对象、checksum、schema、ms/µs、完整性和外置规则见 [sources.md](sources.md)。

1. 独立审查者先以消息完成 draft 静态审查；root 的 `seal` 随后只冻结本目录五个语义
   文件与对象合同，在 study 内生成但不纳入语义 digest 的 `seal.json`。
2. 同一审查者验证当前 seal 后写入 study 内 `pre_result_review.json`；它绑定 seal
   SHA/digest 但不纳入语义 digest。没有该凭证不得 fetch。
3. `fetch` 只在显式 Git 外 data root 形成校验过的官方 raw 快照。
4. `preflight` 只在 study 内 `evidence/` 保存来源 identity、对象/行数、时间单位计数和 consumed-key binding
   digest；不得保存价格、信号、方向、切换数或收益。
5. `lock` 在任何信号/结果前绑定 seal、review、当前 source bytes、preflight 和配置。
6. `analyze` 先从价格生成行动账本和切换数；这一步开始即标记 outcome 已暴露。

任何 schema、checksum、时间、唯一 key、来源 identity 或 lock 不一致都停止，不能换源、
补值或继续解释。

## 行动样本充分性先决条件

目标切换定义：period 重置后的当前目标从 0/1 变为另一值；start 的 `0->1` 计一次，
目标不变不计，强制 terminal liquidation 不计。

经济指标只在以下四项全部成立后计算：

1. `full.target_switch_count >= 4`
2. `context_1.target_switch_count >= 1`
3. `context_2.target_switch_count >= 1`
4. `context_3.target_switch_count >= 1`

任一失败，`analyze` 只保存行动账本、计数和 `INSUFFICIENT_EVIDENCE`，不得计算终值、相对
收益、MDD 或经济门。

## 固定经济门

样本充分时才计算，全部必须通过：

1. `full.base.strategy_terminal > full.base.bh_terminal`
2. `full.stress.strategy_terminal > full.stress.bh_terminal`
3. `full.stress.strategy_terminal / full.stress.bh_terminal - 1 >= 0.10`
4. `full.base.strategy_mdd >= full.base.bh_mdd`
5. `full.stress.strategy_mdd >= full.stress.bh_mdd`
6. 三个 context 的 `stress.relative_to_bh > 0` 至少 2 个
7. 三个 context 的最差 `stress.relative_to_bh >= -0.10`
8. full 与全部 context 中 base/stress 的实际收费行动时间列表完全一致

相等不满足第 1、2、6 门；恰好 `+10%`、`-10%` 和 MDD 相等可满足相应 inclusive 门。
Sharpe、Sortino、回撤改善幅度、胜率或现金占比不得救援终值门。

## 双路径重放与结论映射

主计算按 BTC quantity/cash 账本逐行动记账。replay 从当前 raw ZIP bytes 开始，使用不
调用 primary ZIP/CSV/epoch/Decimal/schema/grid/source-scan 的独立 parser 构建
`MarketData`，再使用不调用 primary monthly-close/SMA/action-ledger 的独立信号路径，
最后用独立期间/行动映射、执行价/首日风险访问、财富比率/mark-price、MDD、权益路径
digest、scenario 汇总、经济门和完整 core 结论路径。replay 不得调用 primary 的 parser、
source scan、signal ledger、风险/路径计算、scenario、gate 或 core；两路只共享 canonical
JSON/Decimal 格式、冻结常量与 dataclass，以及 seal/manifest 身份验证。内嵌 synthetic
自检必须用 `co_names` 与 AST 审计上述关键 replay 函数，并精确比较 source binding、
规范化 signal ledger、行动时间、切换数、权益路径 digest、终值、相对 B&H、MDD、
gate inputs、gate outputs 和 final core canonical digest。

- 来源或 replay 不一致：`CANNOT_DETERMINE`。
- 样本不足：`INSUFFICIENT_EVIDENCE`。
- 样本足够但任一经济门失败：`DOES_NOT_SUPPORT`。
- 全部门通过：`SUPPORTS_WITHIN_SCOPE`。

`SUPPORTS_WITHIN_SCOPE` 只表示该单一规则在已暴露历史上满足了预定门，可供项目所有者
另行决定是否授权 Demo 或 paper forward validation。它不是独立确认、未来 alpha 证明、
产品事实或任何真实交易授权。

## 禁止救援

seal 后不得更改信号、等号、warmup、执行分钟、成本、现金、期间、重置、终点、MDD、
样本门、经济门或来源；不得运行 200d、MOP 12M、3–12M、缓冲、阈值、cash yield、maker、
BNB、VIP、其他 venue 或邻近分钟版本；不得把正结果提升为新机制或 Demo 授权。
