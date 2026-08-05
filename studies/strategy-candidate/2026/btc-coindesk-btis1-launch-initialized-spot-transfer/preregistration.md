# 预注册

## 身份、血缘与主张

- `research_type`: `STRATEGY_CANDIDATE`
- `candidate_family_id`: `BTC_COINDESK_BTIS1_BINANCE_SPOT_TRANSFER_2026`
- `candidate_id`: `BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_BINANCE_SPOT_TRANSFER_2026`
- `lineage_parent`:
  `research/studies/strategy-candidate/2026/btc-coindesk-btis1-spot-allocation-transfer`
- `lineage_parent_semantic_digest`:
  `184f9278f1cd0cafe72f0216f99dacb0252cb4f38c6b7c0ff67090dd04a13bad`
- `lineage_parent_conclusion`: `INSUFFICIENT_EVIDENCE_STOP`
- `lineage_parent_economic_outcomes`: `NOT_COMPUTED`
- `baseline_commit`: `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `product_effects`: `NONE`

最强主张：按发布后初始化的 BTIS1 外部五档趋势配置迁移到 Binance Spot 后，在固定现实延迟与
双层换手成本下，以至少 10% 的 stress 终值优势超过同起点 1x BTC B&H、保持绝对盈利、
把最大回撤降低至少 10 个百分点，并在两个连续子区间都跑赢 B&H。

本题只因父项在结果前发生来源结构失败，且独立预结果审查接受发布后初始化为可证伪的新迁移规则
而重开。不得把父项失败删除、改写为经济失败或把本题伪装成另一策略家族。

## 冻结时间与来源

- `bti_launch`: `2023-04-13`
- `btis1_launch`: `2023-10-13`
- `source_boundary`: `2023-04-20..2026-06-30`
- `warmup_reference_dates`: `2023-04-20..2023-10-16`，恰好 180 个连续日历日
- `evaluation_first_action`: `2023-10-16`
- `split_date`: `2025-02-21`
- `terminal_mark`: `2026-06-30`
- `terminal_action`: `NONE`
- `monthly_archives`: `2023-04..2026-06`
- `required_terminal_daily_archive`: `BTCUSDT-1h-2026-07-01.zip`
- 每个 archive 必须同时取得并核验官方 `.CHECKSUM`。

源对象完整身份由排序后的 path、URL、size 与当前字节 SHA-256 计算；fetch manifest 必须绑定当前
语义封印。任何对象缺失、checksum 不符、manifest 与当前字节不同均在内容解析前停止。

## raw BTI

1. 对纽约日期 `D`，参考价为 `D 15:00 ET` 开始 1h bar 的 close，显式 `round(value, 2)`。
2. 每个 raw BTI 使用 `D` 至 `D-179` 的 180 个连续日历日参考价。
3. 半衰期 `h in [1,2.5,5,10,20,40]`：
   - `lambda_h = 0.5 ** (1/h)`
   - `NF_h = 1 / (1 - lambda_h ** 180)`
   - `MA_h,t = sum(i=0..179,(1-lambda_h)*lambda_h**i*NF_h*P_(t-i))`
4. 组件比较为 `1>=5`、`2.5>=10`、`5>=20`、`10>=40`；等号为 +1，否则 -1。
5. 四个组件算术平均，只可为 `-1,-0.5,0,0.5,1`。

## 发布后 applied 初始化

- 只在 `2023-10-16` 至 `2026-06-29` 的合格日计算动作所需 raw BTI；
- `2023-10-16 applied_index = 当天 raw_index`；
- 此后
  `applied_index = min(max(raw_index, previous_applied_index-2), previous_applied_index+2)`；
- 目标权重为 `(applied_indicator+1)/2`；
- applied 不变时不交易；
- 不用 2023-10-16 之前的 raw 值恢复 applied 状态；
- 2026-06-30 不计算动作 raw、不应用新目标、不清仓。

本初始化不能解释为 BTIS1 在 2023-10-16 的真实档位；它是 Binance venue/rule transfer 的
显式规则。

## Federal Reserve 标准闭行日

除下列机械规则外不添加临时或地方闭行：

- New Year 1/1、Independence 7/4、Veterans 11/11、Christmas 12/25，以及自 2021 起的
  Juneteenth 6/19：落周日则次周一闭行；落周六不把周五列为 Reserve Bank 闭行；
- MLK：1 月第三个周一；
- Washington’s Birthday：2 月第三个周一；
- Memorial：5 月最后一个周一；
- Labor：9 月第一个周一；
- Columbus：10 月第二个周一；
- Thanksgiving：11 月第四个周四。

## 消费 key 契约

所有 key 均先转换成 exact UTC open timestamp：

1. `REFERENCE`：动作判定日所需 180 日窗口的并集；固定为
   `2023-04-20..2026-06-29` 每日 `15:00 ET` 小时 open；
2. `BASE_MARK`：`2023-10-16..2026-06-30` 每日 `21:00 ET` 小时 open；
3. `STRESS_MARK`：同区间每日 `22:00 ET` 小时 open；
4. `BASE_ACTION` / `STRESS_ACTION`：对应 mark 中合格再平衡日且 `<2026-06-30` 的子集。

同一时间可同时具有 mark 与 action 角色，但只允许一条源行。对每个消费 key：

- 必须恰好出现一次；
- open timestamp 必须精确到整点；
- close timestamp 必须与同一毫秒/微秒单位下的一小时 bar 末端一致；
- open/high/low/close 必须有限、严格为正，且 high/low 顺序合法；
- 失败即 `INSUFFICIENT_EVIDENCE`，不得填充、重采样、换源或借用未来数据。

未消费行的异常只计入诊断；若一条非整点行落入某个消费小时，则视为消费 key 非精确并停止，
即使同一小时另有精确行也不能忽略。

## 执行与成本

- base：`D 21:00 ET` 1h open，成本 `c=0.002`；
- stress：`D 22:00 ET` 1h open，成本 `c=0.005`；
- 资本 1，持有 BTC 数量和零收益 USDT 现金，无杠杆、做空、借贷、收益或返佣；
- 设交易前权益 `E`、当前 BTC 名义 `x`、目标权重 `w`。目标 BTC 名义 `y` 满足
  `y=w*(E-c*abs(y-x))`：
  - 若 `w*E >= x`，`y=w*(E+c*x)/(1+w*c)`；
  - 否则 `y=w*(E-c*x)/(1-w*c)`。
- 成本为 `c*abs(y-x)`，现金为 `E-y-cost`；非有限、负现金超出 `1e-10` 或权重误差超过
  `1e-12` 停止。
- 每个日历日在对应场景固定时点成本后盯市；2026-06-30 仅盯市。

## B&H、区间与指标

- B&H 在各区间起点的同场景首次执行价买入：
  `btc=1/(price*(1+cost))`；现金为零，终点不卖出；
- 完整：`2023-10-16` 应用首个目标，至 `2026-06-30` 盯市；
- `EARLY`：`2023-10-16` 应用目标，`2025-02-21` 只盯市、不应用边界目标；
- `LATE`：资本重置为 1，在 `2025-02-21` 应用当天目标，至 `2026-06-30` 盯市；
- `relative_to_bh = strategy_terminal/bh_terminal-1`；
- `maximum_drawdown` 包含初始 1 与固定日频成本后权益；
- `mdd_improvement = strategy_mdd-bh_mdd`；
- turnover、平均权重、交易次数只作诊断，不是选择指标。

## 先决条件与八项经济门

先决条件：

- 当前来源对象身份与官方 checksum 全部闭合；
- 所有消费 key 唯一、精确、完整、有效；
- semantic seal、source identity 与两次确定性重算完全相同。

八项经济门原样继承父项：

1. `base.strategy_terminal > base.bh_terminal`
2. `stress.strategy_terminal > stress.bh_terminal`
3. `stress.strategy_terminal > 1`
4. `stress.relative_to_bh >= 0.10`
5. `base.mdd_improvement >= 0.10`
6. `stress.mdd_improvement >= 0.10`
7. `EARLY.stress.relative_to_bh > 0`
8. `LATE.stress.relative_to_bh > 0`

先决条件失败为 `INSUFFICIENT_EVIDENCE`；任一经济门失败为 `DOES_NOT_SUPPORT`；八项全部通过才
`SUPPORTS_WITHIN_SCOPE_FOR_SEPARATELY_AUTHORIZED_DEMO_OR_PAPER_FORWARD_VALIDATION_ONLY`。

## 顺序、封印与允许修复

1. 完成外部来源、父项血缘、语义、代码和合成自检；
2. 封印 `README.md`、`sources.md`、`preregistration.md`、`checkpoint.json`、`study.py`；
3. 完成独立预结果审查；
4. 才允许 fetch 与真实来源 preflight；
5. preflight 通过后才允许一次 analysis，并从当前原始对象独立重算 replay；
6. digest 和 core 全等后才评价八项经济门。

封印后只允许不改变研究语义的技术修复；任何改变消费 key、初始化、公式、时间、成本、区间、
门或来源的修复都必须作废旧 seal、明确记录并重新独立预结果审查。结果后不得救援。

## 已知暴露与当前禁止

项目知道 BTC 的广泛历史，CoinDesk 也公开过历史回填与指数材料；本区间不是盲测。父项只暴露了
来源异常，没有暴露本家族经济结果。跨研究方向的总体选择偏差仍未统计消除。

当前轮次绝对不运行 fetch、真实 preflight、analysis、replay 或 qualify；只允许语法、静态检查、
seal 和不含市场数据的合成自检。不进入 Demo，不访问产品数据库、凭据、账户、资本或订单。
