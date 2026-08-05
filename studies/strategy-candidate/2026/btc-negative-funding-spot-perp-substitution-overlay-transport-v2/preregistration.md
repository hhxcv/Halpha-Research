# 预注册

## 身份

- `research_type`: `STRATEGY_CANDIDATE`
- `mechanism_family_id`: `BTC_NEGATIVE_FUNDING_SUBSTITUTION_CARRY_2026`
- `candidate_id`: `BTC_NEGATIVE_FUNDING_SPOT_PERP_SUBSTITUTION_TRANSPORT_V2_2026`
- `parent_candidate_id`: `BTC_NEGATIVE_FUNDING_SPOT_PERP_SUBSTITUTION_2026`
- `baseline_commit`: `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `historical_blindness`: `NO_BROAD_INPUT_HISTORY_PREVIOUSLY_EXPOSED`
- `exact_overlay_outcome_at_freeze`: `NOT_COMPUTED`
- `product_effects`: `NONE`

## 传输实现修订边界

父版本已封印，但在任何市场 outcome 产生或读取之前，其官方来源拉取因
`http.client.RemoteDisconnected` 未进入原有有界重试而失败，并以 `INSUFFICIENT_EVIDENCE`
停止。本 `TRANSPORT_V2` 只允许：

1. 对 `RemoteDisconnected`、`IncompleteRead` 与连接重置保留最多五次有界下载尝试；
2. 每次 official GET 前固定节流 `0.5s`；
3. 使用新的 Git 外 data root、全新的原子临时目录，全量重新取得 264 ZIP 和 264 CHECKSUM，
   不复用父版本或失败尝试残片。

checksum、ZIP、CSV schema、对象绑定、时间与覆盖错误不得作为传输异常吞掉。除上述传输修订和
候选身份外，期间、264 ZIP + 264 CHECKSUM、来源路径、状态机、账本、成本、充分性条件和 10 个
经济门逐字语义不变；当前禁止 seal、fetch、preflight、analyze、replay、qualify 或任何 outcome
访问。

## 冻结状态机

- 初始 `SPOT`；
- 每个完整或重置区间起点的正负计数为零，区间前 funding 不进入状态；
- `SPOT -> PERP`：连续第二个 `rate < 0` 结算后，下一个 exact UTC hour；
- `PERP -> SPOT`：连续第二个 `rate >= 0` 结算后，下一个 exact UTC hour；
- 仅消费 `period_start < calc_time < period_end` 的 funding；结算时刻 `T` 形成的触发只排定
  `T+1h`；
- 每小时先按 mark open 盯市，再按动作前状态结算 funding/更新计数，然后执行旧 pending；
- 旧 pending 不得被同小时 funding 取消或改期；同小时旧状态形成的新触发在旧 pending 执行后
  丢弃；只有没有旧 pending 时才可新排动作，且任一时刻最多一个 pending；
- 动作完成后清空进入/退出符号计数；
- base 与 stress 的动作时间完全相同；
- terminal 不允许新建 PERP；terminal pending exit 与强制回归合并为一次退出，pending 晚于
  terminal 则忽略，terminal 若仍为 PERP 只强制执行一次 `PERP -> SPOT`；
- 禁止阈值、幅度排序、价格/basis/波动过滤或持有上限。

## 冻结来源与时间

- full：`2021-01-01T01:00:00Z..2026-06-30T17:00:00Z`；
- development context：`2021-01-01T01:00Z..2024-01-01T01:00Z`；
- evaluation context：`2024-01-01T01:00Z..2026-01-01T01:00Z`；
- recent context：`2026-01-01T01:00Z..2026-06-30T17:00Z`；
- Spot、USD-M contract、mark-price、funding 官方归档与 checksum；
- 精确对象路径、CSV schema、毫秒/微秒时间戳、唯一 key、对象绑定及 funding variable-interval
  连续性按 `sources.md` 冻结；
- 只使用 `2021-01..2026-06` 的四类 264 个 monthly ZIP 及 264 个 checksum；terminal
  Spot/contract/mark key 和最后一个 `16:00Z` funding event 必须绑定 `2026-06` monthly；
- 各分段状态、资本和计数独立重置。

## 冻结执行

- base 每条订单 `0.0016`；
- stress 每条订单 `0.0026`；
- 每个 full/context 和场景的策略与 B&H 初始 Spot 买入根都为
  `q0=1/(S_start*(1+c))`，初始成本后权益为 `q0*S_start=1/(1+c)`；
- 进入含 Spot sell 与 perp buy；退出含 perp sell 与 Spot buy；
- PERP target mark leverage 精确为 `1.0`；
- 进入时 `C0=q_spot*S*(1-c)`，
  `E=C0-c*q*F+q*(M-F)=q*M`，唯一正根 `q=C0/(F*(1+c))`；
- PERP 钱包 `W=C0-c*q*F_entry`，mark 权益
  `E_mark=W+q*(M_current-F_entry)`；funding 只更新 `W`；
- funding `=-q*mark_open*rate`；
- 退出时 `C1=E_mark+q*(F_exit-M_exit)-c*q*F_exit`，
  `q_spot_new=C1/(S_exit*(1+c))`；
- 所有数值必须有限；`S/F/M/mark_low`、数量、名义、钱包、权益和动作后现金/余额严格为正，
  cost 非负；rate、funding cashflow、basis/PnL 允许有符号并按冻结公式验证；动作必须可行；
- cash yield `0`，无返佣、借贷或额外杠杆；
- terminal PERP 强制转换的两条腿成本进入经济终值；
- 小时权益路径含 `1`、初始成本后权益、每个 exact-hour 事件/动作后权益和 terminal 转换后权益；
  进入小时含 mark-low 检查，退出小时不含，funding 在风险检查前进入钱包；
- 最大回撤为
  `min_t(equity_t/running_max_t(equity)-1) <= 0`，使用上述完整小时权益路径；
- episode 从进入前 Spot 数量开始，到正常或 terminal 强制买回 Spot 后结束；净增量为
  `(ending_spot_quantity*exit_spot_open)/(entry_pre_action_spot_quantity*exit_spot_open)-1`，
  不向未切换反事实收取额外交易成本；terminal 只关闭一次；
- episode 中位数为标准排序中位数（偶数取中间两值算术平均）；正比例分母为全部闭合 episode。

## 先决风险门

- actual consumed key 唯一、精确、完整、合法；
- actual consumed key 唯一绑定冻结对象，source mismatch 或 funding 覆盖/interval 失败即停止；
- source identity 为排序后的 ZIP/CHECKSUM `path,url,size,current-byte SHA-256` 规范列表摘要，并
  绑定当前 semantic digest；preflight/analyze/replay/qualify 每次从当前字节复核，terminal
  monthly 对象必须提供实际消费 key；
- semantic seal、确定性 replay 和从原始对象独立重算的终值、episode、funding、basis、成本一致；
- equity 严格为正；
- PERP 每小时 mark low 下
  `equity_at_low/(q*mark_low) >= 0.75`；
- 任一失败为 `INSUFFICIENT_EVIDENCE`。

## 样本充分性先决条件

1. `recent_context.closed_episodes >= 1`
2. `full.closed_episodes >= 10`
3. `evaluation_context.closed_episodes >= 2`

任一失败为 `INSUFFICIENT_EVIDENCE`，不进入经济门结论。

## 经济门

1. `full.base.strategy_terminal > full.base.bh_terminal`
2. `full.stress.strategy_terminal > full.stress.bh_terminal`
3. `full.stress.relative_to_bh >= 0.05`
4. `full.base.strategy_mdd >= full.base.bh_mdd`
5. `full.stress.strategy_mdd >= full.stress.bh_mdd`
6. `development_context.stress.relative_to_bh > 0`
7. `evaluation_context.stress.relative_to_bh > 0`
8. `recent_context.base.relative_to_bh >= 0`
9. `full.stress_episode_increment_median > 0`
10. `full.stress_positive_episode_fraction >= 0.50`

其中 MDD 为非正数，故第 4、5 门的 `>=` 表示策略回撤不更差。

全部通过才为
`SUPPORTS_WITHIN_EXPOSED_HISTORY_FOR_SEPARATELY_AUTHORIZED_DEMO_OR_PAPER_FORWARD_VALIDATION_ONLY`；
任一经济门失败为 `DOES_NOT_SUPPORT`。

## 禁止救援

封印后不得改变符号定义、连续次数、延迟、状态顺序、1x、成本、funding、终点转换、区间、风险门、
经济门或来源；不得加入价格、趋势、宏观、估值、链上、OI、清算、波动或主观过滤；不得把既有
carry 的有利阈值迁入本题；不得运行 Demo、产品、账户、资金或订单。
