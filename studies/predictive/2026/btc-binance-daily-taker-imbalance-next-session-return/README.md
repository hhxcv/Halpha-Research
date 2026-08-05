# BTCUSDT 日频主动订单流与下一会话收益

## 当前状态

- 研究类型：`PREDICTIVE`
- 状态：预结果骨架；`checkpoint.json` 尚未 seal。
- 尚未下载、打开或统计任何本问题的真实市场时序；没有结果、结论或策略候选。
- 产品影响：无。即使三个阶段和最终稳健性门全部通过，也只形成一个待进一步研究的预测候选，不授权 Demo、实盘、资金或订单操作。

## 问题与价值

固定问题是：在 Binance Spot `BTCUSDT` 内，当日主动买卖额对数比，是否在控制当日收益和成交额变化后，对下一 UTC 会话收益提供跨阶段可复现的增量预测信息？

该问题来自订单流研究中的明确方向张力：Makarov & Schoar（2020）的 14 个交易所 BTC signed-volume 公共因子日频首滞后为负且显著，符合短期价格压力或反转；Anastasopoulos et al.（2026）在控制 lagged return 后，广泛跨币种、跨法币的“世界订单流”与未来币种收益为正，符合信息永久进入价格。前者明确不含 Binance，后者也不是单一 Binance 现货场所；两者都不能替本问题先验指定方向。

最强允许主张仅是固定数据、时序、线性 OLS/LAD 与顺序阶段下的增量预测证据。不能据此推出因果、成本后盈利、可执行策略、牛熊转折或估值区间。

## 冻结设计摘要

- 来源：Binance 官方 `data.binance.vision` Spot `BTCUSDT` 月度 `1d` 与 `1h` kline ZIP 和相邻 `.CHECKSUM`。
- 范围：`2017-08` 至 `2026-06`；2025 年前只接受毫秒时间戳，2025 年起只接受微秒时间戳，再规范到毫秒。
- 当日特征：
  - `r_d = log(close_d / close_{d-1})`
  - `dlogQV_d = log(quote_volume_d / quote_volume_{d-1})`
  - `OF_d = log(taker_buy_quote_volume_d) - log(quote_volume_d - taker_buy_quote_volume_d)`
- 决策：日线 `d` 在 `d+1 00:00 UTC` 完结后，于 `d+1 00:05 UTC` 决策。
- 目标：`d+1 01:00` 小时线开盘入点到 `d+1 23:00` 小时线收盘（`d+2 00:00` 前最后一毫秒）的对数收益。
- `BASE=[r_d,dlogQV_d]`；`ADD=[r_d,dlogQV_d,OF_d]`。
- 每月首个评分日重新用当时已成熟目标做 expanding refit；月内不更新。
- OLS/MSE 为主；LAD/MAE 为强制稳健性；同时比较 `ZERO`、expanding `HIST_MEAN`、expanding `HIST_MEDIAN`。
- 顺序阶段：
  1. development：`2020-01-01`–`2021-12-31`，只允许一次性发现方向；
  2. evaluation：`2022-01-01`–`2023-12-31`，复现锁定方向；
  3. confirmation：`2024-01-01`–`2026-06-30`，再次复现锁定方向。
- 每个阶段都必须同时满足：
  - development 的 OLS/LAD `OF` 月度系数中位数及末月系数必须四者同号且非零；该唯一符号写入 gate，成为后续固定 sign；
  - evaluation 与 confirmation 的同四项系数方向都必须匹配 development sign；
  - OLS `ADD` 相对 `BASE`、`ZERO`、`HIST_MEAN` 的 MSE skill 均 `> 0`；
  - LAD `ADD` 相对 `BASE`、`ZERO`、`HIST_MEDIAN` 的 MAE skill 均 `> 0`；
  - OLS/LAD ADD 成功覆盖只按唯一月度 refit 计数：各自阶段成功率 `>=90%`；每个日历年成功月数至少为 `ceil(0.83×该年实际 refit 月数)`（完整年即至少 10/12，2026H1 即至少 5/6）；最长连续失败 refit 月 `<=1`。
- ADD 拟合失败时不删除评分日，而在该月所有评分日回退为对应方法的 BASE 预测；该唯一月度 refit 计一次失败。BASE 失败时以对应历史均值/中位数作为 BASE 和 ADD 的相同回退，也不删除评分日。逐日损失继续覆盖整月，但 coverage 不按日重复计数。
- 月度 fit 只使用月初当时成熟的训练数据；每个 origin 到达时才用该日特征预测，不预读月内后日特征。单个 origin 的 ADD 预测非有限只在该 origin 回退 BASE，BASE 非有限只在该 origin 回退当月 `HIST_MEAN`/`HIST_MEDIAN`，并记录 fallback/reason；它通过逐日损失自然受罚，不改变月度 fit coverage，也不另加日级门。
- 日/小时对账允许唯一上市首日存在日线 `00:00` bucket 与首个实际小时之间的空白；首日从实际首小时连续聚合到 `23:00`，次日起严格每日日历 24 小时，不要求两种 interval 的首个 open time 相等。
- 只有三个阶段逐一通过后，才允许合并已生成的逐日预测，执行固定 20 日 paired moving-block bootstrap（5000 次，要求 OLS/LAD 相对 BASE 的 skill `q05>0`）和逐年删除检查（两类 ADD-vs-BASE skill 均 `>0`）。

直接论文同时提示简单线性订单流模型的样本外表现经常不佳，而非线性 ML 的最好 `R²_oos` 也只有约 `0.39%`。因此 development 只能发现一次 sign；有效证据下 OLS/LAD 的 sign 或 skill 失败即 `DOES_NOT_SUPPORT` 并停止，禁止根据 evaluation 改 sign，也禁止改成 ML、改滞后、改场所或修改阶段来救援。

结论分类区分经济否证与证据失效：身份/digest 不一致、月度 fit coverage 不足或任一方法阶段末月 ADD fit 技术失败为 `CANNOT_DETERMINE`；只有阶段末 fit 成功但系数为零/方向不符，以及其他有效证据下的 sign、point skill、bootstrap 或 delete-year skill 失败才为 `DOES_NOT_SUPPORT`。

## 预期运行入口（当前禁止执行真实数据路径）

在 checkpoint 经独立审查并明确 seal 后，未来的固定顺序为：

```powershell
research/.venv/Scripts/python.exe research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-session-return/study.py seal-checkpoint
research/.venv/Scripts/python.exe research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-session-return/study.py fetch --phase phase_1_2020_2021
research/.venv/Scripts/python.exe research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-session-return/study.py prepare-phase --phase phase_1_2020_2021
research/.venv/Scripts/python.exe research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-session-return/study.py run-phase --phase phase_1_2020_2021 --output phase_1_2020_2021.json
research/.venv/Scripts/python.exe research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-session-return/study.py run-phase --phase phase_1_2020_2021 --output phase_1_2020_2021_replay.json
research/.venv/Scripts/python.exe research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-session-return/study.py qualify-phase --phase phase_1_2020_2021
```

后续阶段使用相同三条命令；代码只有在前一阶段 gate 为 `PASS` 时才允许触达下一阶段月份。三个阶段通过后才允许 `run-final` 两次和 `qualify-final`。当前只允许：

```powershell
research/.venv/Scripts/python.exe research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-session-return/study.py self-check
```

外部大文件未来预期位于 `${HALPHA_RESEARCH_DATA_ROOT}/btc-binance-daily-taker-imbalance-next-session-return/2026-07-23-v1/`，不进入 Git；manifest 将记录每个官方 URL、官方 checksum、实际 SHA-256、字节数和本地相对位置。

seal 还要求该专用外部 `DATA_ROOT` 不存在或为空，并且研究目录与该根都没有 `.partial`，从而阻止 seal 前下载后再被当作 verified reuse。`README.md`、`preregistration.md`、`sources.md`、`study.py` 与 checkpoint digest 锁定研究语义；`attempts.md` 在 seal 时记录封存前字节长度与前缀 SHA-256，之后只允许尾部追加审计日志，不能修改/截断封存前记录，也不能成为修改主张或 gate 的入口。
