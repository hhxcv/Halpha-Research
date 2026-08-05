# BTC 负资金费现货—永续替代增益层

- 研究类型：`STRATEGY_CANDIDATE`
- 开题日期：`2026-07-24`
- 产品基准：`60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `mechanism_family_id`：`BTC_NEGATIVE_FUNDING_SUBSTITUTION_CARRY_2026`
- `candidate_id`：`BTC_NEGATIVE_FUNDING_SPOT_PERP_SUBSTITUTION_TRANSPORT_V2_2026`
- 状态：`DESIGN_DRAFT_BEFORE_CODE_SEAL_SOURCE_PREFLIGHT_OR_OUTCOME`
- 产品、Demo、账户、资金与订单影响：`NONE`

## 仅传输修订血缘

父版本 `BTC_NEGATIVE_FUNDING_SPOT_PERP_SUBSTITUTION_2026` 已在无任何市场 outcome 的情况下封印；
其官方来源拉取因未被原下载器归类为可重试异常的 `http.client.RemoteDisconnected` 中止，并以
`INSUFFICIENT_EVIDENCE` 停止。父目录及其封印、审查和失败记录原样保留。

本 `TRANSPORT_V2` 只修订来源传输：对实际出现的 `RemoteDisconnected` 以及同类的
`IncompleteRead`、连接重置保留最多五次有界下载尝试；每次 official GET 前固定节流 `0.5s`；使用全新的
Git 外 data root 和原子临时目录，全量重新获取 264 ZIP 与 264 CHECKSUM，不读取或复用父版本及失败尝试
残片。校验和、ZIP、CSV schema、对象绑定和覆盖错误仍立即按原契约停止，不作为传输异常吞掉。

期间、来源路径、状态机、账本、成本、样本充分性条件和 10 个经济门与父版本逐字语义一致；本修订禁止
借传输修复改变任何经济语义，也尚未 seal、fetch、preflight 或计算 outcome。

## 与既有失败的区别

本题不是新的方向预测，也不重复：

- `btcusdt-next-funding-carry`：按 funding 符号裸做多/做空一个周期，方向价格风险和成本导致
  `DOES_NOT_SUPPORT`；
- `binance-positive-funding-cash-carry`：long spot / short perp 的两单位资本正 funding 套保，
  后期与跨标的证据集中，结论 `INSUFFICIENT_EVIDENCE`；
- `multi-asset-funding-sign-hysteresis-carry`：多币择一的正 funding 两腿 carry，典型 episode
  和回撤门失败。

本题始终保留约 1x BTC 多头价格敞口：通常持有 Spot；只有负 funding 连续出现时，才把全部现货
临时替换为等权益的 USD-M BTCUSDT 多头永续，领取负 funding 并暴露于可观测 basis；符号恢复后
换回 Spot。要检验的是“资金费与 basis 收益能否覆盖四条腿成本”，而不是猜 BTC 涨跌。

## 冻结问题

以无阈值的“两次确认进入、两次确认退出”规则，在完整切换成本、真实 funding、合约/标记价差、
小时级风险和期末强制回到 Spot 后，这个 1x 暴露替代层能否稳定增加 Binance Spot BTC B&H
终值，而不恶化最大回撤？

通过也只表示值得另行授权 Demo/paper 前向验证。本轮不进入 Demo，不访问账户、资金或订单。

## 冻结规则

- 状态初始为 `SPOT`；
- 只使用已经结算并可观察的 `last_funding_rate`；
- 仅消费 `period_start < calc_time < period_end` 的 funding 事件；在 `calc_time=T` 看到第二个
  确认信号时，只能排定 `T+1h` 的动作；
- `SPOT` 状态下，连续第二个严格负 rate 结算后，在下一个 exact UTC hour 同时卖出全部 Spot、
  建立 1x 权益的 BTCUSDT 多头永续；
- `PERP` 状态下，连续第二个非负 rate（`>=0`）结算后，在下一个 exact UTC hour 同时平掉全部
  永续、用全部成本后权益买回 Spot；
- 切换后重新开始相应符号计数；不因中间 rate 幅度、价格、basis、波动或收益改变规则；
- 持有 PERP 时，第二个非负 rate 已在退出动作前结算，因此必须计入现金流；
- 终点若仍为 PERP，按终点两腿执行价强制平永续并买回 Spot，经济门使用这一强制回归后的终值。

每个 exact UTC hour `T` 的顺序固定为：

1. 先用 `mark_open(T)` 计算动作前 PERP 权益；
2. 若 `T` 有 funding，先按动作前状态结算现金流并更新动作前状态的连续计数；
3. 再无条件执行此前已经排定在 `T` 的动作；该旧 pending 不得被同小时 funding 取消或改期，
   同小时在旧状态下新形成的触发在动作后丢弃；
4. 只有不存在旧 pending 时，第二个确认信号才排定 `T+1h`；任一时刻最多一个 pending；
5. 动作后重置计数，再检查当小时风险并记录权益。

base 与 stress 的动作时刻必须完全相同。`period_end` 不允许新建 PERP；若退出恰好排定在终点，
它与 terminal 强制回归合并为一次平永续和一次买 Spot，只关闭一次 episode、只收一次退出两腿
成本。排定在终点之后的动作忽略，随后只执行一次 terminal 强制回归；不得在终点先进入再退出或
重复退出。

不搜索 rate 阈值、连续次数、延迟、退出、持有上限、价格过滤器或成本。

每个 episode 从进入切换前的 Spot 持仓开始，到正常或 terminal 强制买回 Spot 后结束。其增量为：

`episode_increment = (ending_spot_quantity * exit_spot_open) / (entry_pre_action_spot_quantity * exit_spot_open) - 1`

因此四条腿成本、funding 和 entry/exit basis 都进入 episode，不能用单独的 funding 收入代替净增量。
分母不向反事实额外收取交易成本。terminal episode 只计一次；中位数采用排序后奇数取中间值、
偶数取中间两值算术平均，正 episode 比例的分母为全部闭合 episode（含 terminal 强制闭合）。

## 账本与成本

- 起点：`2021-01-01T01:00:00Z`，策略与 B&H 都以 1 单位 USDT 在 Spot open 买入并支付相同
  初始单腿成本；对每个 full/context 和场景，`q0=1/(S_start*(1+c))`，初始成本后权益
  `q0*S_start=1/(1+c)`；
- 终点：`2026-06-30T17:00:00Z`，即 June monthly funding 最后一个 `16:00Z`
  结算后一小时；所有状态盯市，PERP 状态再强制回到 Spot；
- 每个完整或重置区间起点的状态为 `SPOT`、正负计数为零；只统计起点之后结算的 funding，
  不从区间前历史恢复一个有利状态；
- base：每一条 Spot 或 perp 订单成本 `16 bp` 名义价值，完整进出四条腿约 `64 bp`；
- stress：每条订单 `26 bp`，完整进出约 `104 bp`；
- Spot 状态用全部成本后权益买入 BTC，数量固定到下一次切换；
- 对每个场景成本率 `c`，进入动作小时的 Spot open、perp contract open、mark open 分别记为
  `S`、`F`、`M`，进入前现货数量为 `q_spot`。现货卖出后现金
  `C0=q_spot*S*(1-c)`；永续数量和动作后 mark 权益必须同时满足
  `E=C0-c*q*F+q*(M-F)` 与 `q*M=E`，唯一正根为 `q=C0/(F*(1+c))`；
- PERP 钱包锚定为 `W=C0-c*q*F_entry`，合约入场锚为 `F_entry`。此后 mark 权益始终为
  `E_mark=W+q*(M_current-F_entry)`；funding 现金流
  `-q*mark_open*archived_rate` 只更新 `W`，不得再重复累计 mark/basis PnL；
- 退出小时在 funding 之后，以 `E_mark=W+q*(M_exit-F_entry)` 为动作前权益，平仓后现金严格为
  `C1=E_mark+q*(F_exit-M_exit)-c*q*F_exit`，再以
  `q_spot_new=C1/(S_exit*(1+c))` 买回 Spot；
- 所有数值必须有限；`S/F/M/mark_low`、数量、名义、钱包、权益与动作后现金/余额必须严格为正，
  cost 必须非负；rate、funding cashflow、basis 与 PnL 允许为负、零或正，但必须逐项满足冻结
  公式。动作还必须可行；否则为 `INSUFFICIENT_EVIDENCE`，不得截断、近似修补或换一种根；
- 不计现金收益、返佣或借贷，不按 funding 间隔重平衡，不把连续数量描述为真实下单精度。

小时权益序列必须包含：起始资本 `1`、初始 Spot 买入成本后的权益、每个 exact hour 在上述
funding/动作顺序完成后的权益、terminal 转回 Spot 后权益。PERP 的 mark-open 变动进入该序列。
进入 PERP 的动作小时要检查 mark low；退出动作小时因开盘即退出，不再检查该小时 mark low。
funding 在当小时 open 先进入钱包，再计算仍处于 PERP 时的 mark-low 权益。
最大回撤固定为负收益约定：
`MDD=min_t(equity_t/running_max_t(equity)-1) <= 0`；因此
`strategy_mdd >= bh_mdd` 才表示策略回撤不更差。

## 风险与可执行前置门

- Spot、futures contract、mark-price、funding 的实际消费 key 必须唯一、精确、完整；
- 每个消费 key 必须绑定到冻结路径中的唯一官方对象；来源错配、重复、缺失或非 exact hour 均停止；
- fetch manifest 必须保存排序后的 `path,url,size,current-byte SHA-256`（ZIP 与 CHECKSUM 都含），
  由该列表生成 source identity 并绑定当前 semantic digest；preflight、analyze、replay、qualify
  每次都从当前字节重算并要求完全一致；terminal Spot/contract/mark key 与最后一个 terminal
  前 funding event 都必须实际来自冻结的 `2026-06` monthly 对象；
- 每小时权益严格为正；
- PERP 状态下，用该小时 mark low 计算
  `equity_at_low/(quantity*mark_low) >= 0.75`；
- 该 75% 门只是固定研究缓冲，不复制 Binance 历史账户档位或 liquidation price；
- PERP target 为 1x，任何实现不得通过放大杠杆补收益；
- 任一来源、账本、确定性重算或缓冲失败为 `INSUFFICIENT_EVIDENCE`，不得临时减仓、插值、
  换源或缩短区间。

## 冻结分段与门

完整区间和三个重置区间：

- `DEVELOPMENT_CONTEXT`：`2021-01-01T01:00Z..2024-01-01T01:00Z`
- `EVALUATION_CONTEXT`：`2024-01-01T01:00Z..2026-01-01T01:00Z`
- `RECENT_CONTEXT`：`2026-01-01T01:00Z..2026-06-30T17:00Z`

各区间都从 1 单位、`SPOT` 状态重新开始，期末强制回到 Spot。它们用于稳定性反证，不声称是
真正未暴露 holdout：仓库已查看过相同大类价格与 funding 历史，但未运行本精确替代账本。

来源、账本、确定性重算和风险先决条件之外，以下样本充分性条件也必须先通过；任一失败均为
`INSUFFICIENT_EVIDENCE`，不得继续解释经济门：

1. `RECENT_CONTEXT` 至少 1 个闭合 episode；
2. 完整区间至少 10 个闭合 episode；
3. `EVALUATION_CONTEXT` 至少 2 个闭合 episode。

样本充分后，以下 10 个原子经济门全部通过才支持：

1. 完整 base 终值严格高于同起点 Spot B&H；
2. 完整 stress 终值严格高于同起点 Spot B&H；
3. 完整 stress 相对 B&H 至少 `+5%`；
4. 完整 base 小时最大回撤不差于 B&H；
5. 完整 stress 小时最大回撤不差于 B&H；
6. `DEVELOPMENT_CONTEXT` 的 stress 相对 B&H 严格为正；
7. `EVALUATION_CONTEXT` 的 stress 相对 B&H 严格为正；
8. `RECENT_CONTEXT` 的 base 相对 B&H 非负；
9. 完整区间 stress episode 净增量中位数严格为正；
10. 完整区间 stress 正净增量 episode 比例至少 50%。

经济门失败为 `DOES_NOT_SUPPORT`；全部通过才为
`SUPPORTS_WITHIN_EXPOSED_HISTORY_FOR_SEPARATELY_AUTHORIZED_DEMO_OR_PAPER_FORWARD_VALIDATION_ONLY`。

## 当前禁止

当前在统一设计语义；有一份未运行、未封印的 outcome-free 代码初稿，但尚无 seal、独立预结果
审查、真实 source preflight 或本题经济结果。不得先运行收益再修改规则，也不得把这条增益层计作
现有 carry 候选的独立成功。
