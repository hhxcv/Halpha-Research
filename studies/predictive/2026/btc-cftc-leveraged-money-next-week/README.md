# BTC CFTC leveraged-money next-week predictability

本目录研究一个单一、可证伪的预测问题：CFTC CME 标准 Bitcoin 期货中，
`leveraged money` 的周度净持仓占总持仓变化，在数据真正公开后，是否仍能预测
接下来 7 天的 BTCUSDT 永续合约收益。

这不是策略回测。只有预测门禁依次通过 development、evaluation、confirmation，
才允许另开一个 `STRATEGY_CANDIDATE`，冻结保证金、资金费、交易成本、换仓和账户
净值口径。任何一个阶段失败都停止该方向，不允许在看到结果后改用持仓水平、
空头变化、其他交易者分类、阈值或持有期救援。

## 固定信号

对 CFTC 合约代码 `133741`（CME 标准 5 BTC Bitcoin futures）定义：

```text
NP_t = (Lev_Money_Long_t - Lev_Money_Short_t) / Open_Interest_t
signal_t = sign(NP_t - NP_(t-1))
```

- `signal=+1` 表示 leveraged money 相对前一期变得更偏多（也可能只是减少净空）；
- `signal=-1` 表示相对前一期变得更偏空；
- 变化恰好为零时记为 `NO_SIGNAL`，不计入预测得分；
- 不使用 micro Bitcoin、CBOE、spread 仓位或其他交易者分类。

## 可用时间与结果

年包/API 中的 `report_date` 只是持仓基准日，不是公开日。本研究为每一期打开官方
历史周报 HTML，直接解析该页当期的 OI、leveraged long/short 和
`Updated Month DD, YYYY`，并要求 Socrata API 当前值与页面值逐项一致。信号可用
时间取当前页和前一期页较晚者：正常且及时的周五页采用官方常规 15:30
America/New_York；已知积压、非周五或报告后超过 4 天的更新只按日期可证，保守到
该美东日完整结束后。执行价是严格晚于可用时刻的首个 Binance UTC 日线开盘。

若多份积压报告在同一执行日可得，只保留报告日期最新的一份；不得把后来补发的值
回填到持仓基准日。页面不存在、`Updated` 无法解析或必要数值缺失时，不猜测发布日期。

结果固定为执行开盘到 7 个自然日后同一 UTC 开盘的简单收益。控制变量只有执行时点
之前 7 天 BTC 收益。比较基线为上一周动量方向和始终做多；所有比较均使用相同观察。

## 阶段

- development：`2019-10-01 <= action < 2021-08-01`，与论文历史重叠，仅用于复现和冻结判断；
- evaluation：`2021-08-01 <= action < 2024-01-11`，论文样本结束后的 ETF 前时期；
- confirmation：`2024-01-11 <= action < 2026-07-01`，美国现货 ETF 后结构变化时期。

只有 `action + 7d <= phase_end` 的观察可得分。各阶段按顺序解封；已知项目此前看过
广泛 BTC 历史，因此这里的“封存”是程序性防止本研究调参，不声称心理上完全未见。

## 运行顺序

从当前仓库根目录运行；使用 Research 仓库环境：

```powershell
$py = '.\.venv\Scripts\python.exe'
$study = 'studies/predictive/2026/btc-cftc-leveraged-money-next-week/study.py'
& $py $study checkpoint
& $py $study fetch --phase development
& $py $study preflight --phase development
& $py $study lock --phase development
& $py $study analyze --phase development --output development.json
& $py $study analyze --phase development --output development_replay.json
& $py $study qualify --phase development
```

仅当前一阶段 gate 为 `PASS` 时，才可对下一阶段重复 `fetch -> preflight -> lock ->
analyze -> replay -> qualify`。原始数据放在 Git 外缓存，清单、锁、结果和门禁留在本目录。
Binance USD-M 日归档从 2020 年开始；开发期 2019-09-17 至 2019-12-31 的相同
BTCUSDT USD-M 日线使用官方 `fapi/v1/klines` 有界请求，并单独绑定请求 URL 与响应
SHA-256。

## 结论边界

- Socrata API 是当前版本快照，不是 point-in-time vintage；计分值来自已哈希的当期
  周报页，并要求与 API 一致。页面若后来整体修订，其 `Updated` 日期会使信号相应
  推迟；无法证明原始 vintage 的情形仍降低证据等级。
- CME 标准合约是论文中 CME/CBOE 合并序列向 Binance 永续结果的机制迁移，不是逐数值复刻。
- 预测方向收益不是账户净值；没有经过下一阶段成本与资本账本前，不得称为可交易 Alpha。
- `product_effects = NONE`：本研究不创建计划、不进入 Demo、不触碰真实账户或资金。
