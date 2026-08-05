# 预注册草案：BTCUSDT 主动订单流与下一会话收益

> 状态：`DRAFT / NOT SEALED / NO OUTCOME OPENED`。本文件和代码须完成审查后才能执行 `seal-checkpoint`；seal 前不得运行 fetch、prepare 或 outcome 命令。

## 1. 主张、否证与搜索边界

- 主研究类型：`PREDICTIVE`。
- 固定问题：Binance Spot `BTCUSDT` 当日场所内主动买卖额对数比，是否在控制同日收益和成交额变化后，对下一 UTC 会话收益提供跨阶段可复现的增量预测信息？
- 先验方向：不固定。Makarov & Schoar（2020）的多交易所 BTC signed-volume 公共因子首滞后为负；Anastasopoulos et al.（2026）的正交 world order flow 为正。两者对象都不等于 Binance 单场所 quote-flow，故 development 只允许发现一次方向，evaluation/confirmation 必须复制该 sign。
- 直接否证：
  - development 中 OLS/LAD 的 `OF` 月度系数中位数与末月系数不能形成四者同号、非零的唯一 sign；
  - evaluation 或 confirmation 的任一 OLS/LAD 系数方向统计不匹配 development locked sign；
  - 任一阶段的 OLS/MSE 或 LAD/MAE 增量 skill 门失败；
  - 任一阶段的拟合覆盖门失败不属于直接经济否证，而是证据无效，结论为 `CANNOT_DETERMINE` 并停止；
  - 三阶段通过后，任一固定 bootstrap 或逐年删除门失败。
- 搜索计数：本问题内只测试 1 个场所、1 个交易对、1 个特征定义、1 个滞后/目标、1 组控制、2 个冻结线性损失函数、3 个预定阶段；没有参数搜索。整个 BTC 研究活动存在多次历史候选与可选停止，最终报告必须披露该家族背景，不能把本问题视为孤立的首次假设。
- 禁止救援：development gate 写出 sign 后不得根据 evaluation/confirmation 改 sign；失败后不得转为 ML、非线性、改变滞后、改目标时段、换交易场所、剔除年份、缩短样本或放宽 gate。任何这些方向若未来仍有独立价值，必须成为新的、已披露本结果的新问题。

## 2. 既有证据与适用差异

Makarov & Schoar（2020）用 14 个明确不含 Binance 的交易所，将 BTC signed volume 分解为公共与场所特异部分；公共因子日频首滞后为负且显著。Anastasopoulos et al.（2026）以 84 种币、11 种法币和跨场所 world order flow 研究横截面预测，在控制 lagged return 后的方向为正。后者还显示，原始订单流在未控制同日收益时可能无显著预测力，控制收益或正交化很重要；线性 OOS 模型常为负，最佳非线性 ML 的 `R²_oos` 约 `0.39%`。

本问题不是上述任一论文的复制：这里只有 Binance 单场所聚合 taker quote 方向，缺少 Kaiko 多场所 signed volume，也缺少全球法币、跨币种和跨场所信息。正负直接证据只支持“方向先验混合”，因此固定 development-to-evaluation sign-lock；同时固定控制同日收益与成交额变化，并把线性无预测力设为可信反证。

## 3. 数据身份与完整性

- 唯一市场源：Binance 官方公开数据站点 `data.binance.vision`。
- 对象：Spot `BTCUSDT`，月度 klines，interval=`1d` 与 `1h`。
- 月份：从 `2017-08` 到当前允许阶段的末月；全问题上限 `2026-06`。
- 每个 ZIP 必须取得并解析相邻官方 `.CHECKSUM`，本地 SHA-256 必须相等；manifest 绑定 URL、checksum 响应 hash、ZIP hash、字节数和缓存路径。官方档案可被日后修订，因此一次阶段 manifest 是该阶段唯一输入身份。
- 只接受官方 12 列 kline schema；检查唯一 ZIP 成员、无路径穿越、字段数、数值有限、OHLC 正且有序、成交额/主动买入额非负、交易数非负。价格与数量使用 `Decimal` 解析，不先转浮点。
- 时间单位按归档月份固定：
  - `<=2024-12`：open/close time 必须是毫秒量级；
  - `>=2025-01`：必须是微秒量级，并整除/下取整规范到毫秒；open time 的微秒余数必须为 0，close time 余数必须为 999。
- `1h` 必须从实际首行起连续到阶段末 `23:00`；`1d` 除唯一上市首日短 bar 外必须按 UTC 午夜连续。所有 bar 必须满足 close-time 语义。
- 每条日线必须与其覆盖的小时线对账：open/high/low/close、trade count、bar 边界精确相等；base volume、quote volume、taker-buy base/quote volume 用 `Decimal` 求和，允许的严格绝对差不超过 `0.0000002`，仅吸收最多 24 个各保留 8 位字段的逐小时舍入累积。唯一上市首日允许日线 bucket 标为 `00:00`、而首个实际小时约在其后：只要求 `daily_first.open_time <= hourly_first.open_time <= daily_first.close_time`，把上市前空白小时明确排除，并从首个实际小时连续聚合至 `23:00`；从次日起每天必须恰有 24 个连续小时。任一不一致均停止，不填充、不插值。
- 日特征要求 `quote_volume>0`、`taker_buy_quote_volume>0` 且卖方额 `quote_volume-taker_buy_quote_volume>0`；不裁剪 0，不加 epsilon。

## 4. 可用时点、特征和目标

以日线 open date 为 `d`：

```text
r_d       = log(close_d / close_{d-1})
dlogQV_d  = log(quote_volume_d / quote_volume_{d-1})
OF_d      = log(taker_buy_quote_volume_d)
            - log(quote_volume_d - taker_buy_quote_volume_d)
decision  = d+1 00:05 UTC
entry     = d+1 01:00 UTC 小时 bar 的 open
exit      = d+1 23:00 UTC 小时 bar 的 close
target_d  = log(exit / entry)
available = d+2 00:00 UTC
```

日线完成边界是 `d+1 00:00 UTC`；5 分钟缓冲后决策。目标退出 bar 在 `d+2 00:00 UTC` 前最后一毫秒完成，因此该标签只在 `d+2 00:00 UTC` 后成熟。训练集只允许 `target_available <= 当月 refit decision` 的行。

本研究预测的是固定会话收益，不执行订单；entry/exit 只是信息时序清楚的目标端点，不代表可按该价格成交，也不支持成本后收益结论。

## 5. 模型、拟合和失败语义

- 每个阶段按评分日自然顺序运行。
- 每个 UTC 月的首个评分 origin：
  - 取所有当时已成熟的历史行；
  - 要求至少 365 行；
  - 使用 intercept；
  - `OLS_BASE=[r,dlogQV]`，`OLS_ADD=[r,dlogQV,OF]`；
  - `LAD_BASE=[r,dlogQV]`，`LAD_ADD=[r,dlogQV,OF]`；
  - `HIST_MEAN` 与 `HIST_MEDIAN` 也在同一 refit 时点冻结；
  - 月内所有 origin 复用该次 fit，不日更。
- OLS 使用 statsmodels OLS；LAD 使用 statsmodels QuantReg `q=0.5`，固定 `max_iter=10000`、`p_tol=1e-8`。设计矩阵秩不足、非有限系数、迭代上限或收敛循环/非唯一解警告算月度 fit 失败；非有限预测只按对应 origin fallback 并记录，不改变月度 fit coverage。
- ADD 失败：该方法 ADD 预测等于该方法 BASE，`add_fit_success=false`；该月 origin 全部保留，但 coverage 只把该唯一月度 refit 计一次失败。
- BASE 失败：OLS BASE/ADD 都回退同月 `HIST_MEAN`，LAD BASE/ADD 都回退同月 `HIST_MEDIAN`；该月 origin 全部保留，BASE 和 ADD 成功标志均为 false，coverage 仍只按该月一次失败计。
- 月度 fit success 只反映月初成熟训练数据的拟合，不得预读月内后日特征。每个 origin 到达时单独预测：ADD 非有限只在该 origin 回退对应 BASE；BASE 非有限只在该 origin 回退同月 `HIST_MEAN`/`HIST_MEDIAN`。逐 origin 保存 `prediction_fallback/reason`，保留全部 origin，并让回退通过损失自然受罚；它不改变月度 fit coverage，也不新增日级 gate。
- 不存在 solver、winsorize、standardize、ridge、epsilon、数据删除或替代拟合救援。

## 6. 阶段和物理隔离

| phase | decision date |
|---|---|
| `phase_1_2020_2021` | development / 唯一 sign discovery | 2020-01-01 至 2021-12-31 |
| `phase_2_2022_2023` | evaluation / fixed-sign replication | 2022-01-01 至 2023-12-31 |
| `phase_3_2024_2026h1` | confirmation / fixed-sign replication | 2024-01-01 至 2026-06-30 |

- checkpoint 在任何市场 fetch 前 seal。
- seal 必须确认专用外部 `DATA_ROOT` 不存在或为空，且研究目录与该根下都没有 `.partial`；这阻止 seal 前下载后以缓存复用绕过顺序。
- `README.md`、本文件、`sources.md`、`study.py` 和 checkpoint digest 锁定语义。`attempts.md` 在 seal 时记录 `pre_checkpoint_attempts_bytes` 与该前缀 SHA-256；seal 后只允许尾部追加审计日志，原前缀不可修改或截断，追加记录也不能改变冻结问题、方法或 gate。
- `fetch --phase` 只允许获取该阶段末月及之前的档案；phase 2/3 必须分别已有 phase 1/2 的合格 gate。
- `prepare-phase` 只物化截止该阶段的输入，并在同一命令中写 preflight 与 pre-result lock；不得把未来阶段目标放入当前 CSV。
- `run-phase` 的 phase、输入、输出文件名、checkpoint/manifest/preflight/lock hash 都必须匹配。
- 主运行后才能运行 replay；两者 canonical content digest 和 observation digest 必须相同。
- `qualify-phase` 生成 gate；失败即阻止下一阶段。

## 7. 固定指标与 gate

skill 定义为 `1 - loss_ADD/loss_benchmark`。分母非正或非有限直接失败。

所有预测、系数、loss、skill、bootstrap 分位数和 delete-year 值以未舍入的有限 `float` 持久化并判门；仅控制台或后续人读摘要可以显示舍入值，展示精度不得改变 `>0` 或 sign 结论。

每个阶段必须全部满足：

1. development 中 OLS/LAD 月度成功 ADD fits 的 `OF` 系数中位数与阶段最后一月系数四者均须非零且同号；由此得到唯一 `locked_sign`。
2. evaluation 与 confirmation 中，OLS/LAD 的系数中位数与阶段末月系数四者都必须匹配 `locked_sign`。
3. OLS/MSE skill 相对 `OLS_BASE`、`ZERO`、`HIST_MEAN` 均 `>0`。
4. LAD/MAE skill 相对 `LAD_BASE`、`ZERO`、`HIST_MEDIAN` 均 `>0`。
5. OLS 和 LAD 分别按唯一月度 refit 满足：阶段成功率 `>=0.90`；每个日历年的成功 refit 月数至少为 `ceil(0.83×该年实际 refit 月数)`（完整年 10/12，2026H1 5/6）；最长连续失败 refit 月 `<=1`。不按日复制成功标志来计算 coverage。
6. main/replay 身份和内容完全一致。

只有三个阶段全部 PASS 才做：

- 将三个阶段已经保存的日预测按日期合并；
- paired non-circular moving-block bootstrap，block=20 个相邻评分日，5000 次，seed=`20260723`；
- OLS ADD-vs-BASE MSE skill 与 LAD ADD-vs-BASE MAE skill 的 bootstrap `q05` 都必须 `>0`；
- 逐一删除每个评分日历年，不重新拟合；每次剩余池的 OLS/LAD ADD-vs-BASE skill 都必须 `>0`。方向只由三个预定阶段门检查，不在 delete-year 中重复加门。

证据身份（checkpoint/manifest/preflight/lock/main/replay 或 observation digest）不一致、月度 fit coverage 不足，或任一方法阶段末月 ADD fit 技术失败，都表示没有形成可判断的有效证据，结论为 `CANNOT_DETERMINE` 并停止。阶段末 fit 成功但系数为零/方向不符，以及其他有效证据下的 sign、point skill、bootstrap 或 delete-year skill 失败才是 `DOES_NOT_SUPPORT`。全部通过最多为 `SUPPORTS_WITHIN_SCOPE` 的预测候选；不形成策略候选。

## 8. 暴露、结论与未覆盖事项

- 在本问题之前，BTC 历史价格与多类候选研究已经广泛暴露；三个阶段只是冻结后的顺序复现，不应宣传为市场历史从未被任何人看过的 holdout。
- seal 只防止本问题内看结果后改协议，不能消除全项目多次研究和可选停止偏差。
- 未建模：真实 spread/slippage、手续费、订单簿、容量、延迟、跨场所订单流、稳定币结构变化、Binance 市场份额和监管制度变化。
- 最终只允许四种结论之一：`SUPPORTS_WITHIN_SCOPE`、`DOES_NOT_SUPPORT`、`INSUFFICIENT_EVIDENCE`、`CANNOT_DETERMINE`。
