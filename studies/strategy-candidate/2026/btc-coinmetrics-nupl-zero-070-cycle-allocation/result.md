# BTC Coin Metrics NUPL 0 / 0.70 周期仓位复现

- 结论：`DOES_NOT_SUPPORT`
- 决策阶段：`QUALIFICATION`
- 来源与结构身份：`PASS`
- 独立重放：`EXACT_MATCH`

## 冻结门

- `earliest_all_stress_completed_trades_positive`：`PASS`
- `earliest_base_relative`：`FAIL`
- `earliest_stress_completed_trade_entry_eras`：`PASS`
- `earliest_stress_completed_trades`：`PASS`
- `earliest_stress_exposure_max`：`PASS`
- `earliest_stress_exposure_min`：`PASS`
- `earliest_stress_mdd_improvement`：`PASS`
- `earliest_stress_positive_completed_trades`：`PASS`
- `earliest_stress_positive_episode_concentration`：`PASS`
- `earliest_stress_positive_eras`：`FAIL`
- `earliest_stress_relative`：`FAIL`
- `paper_start_extended_all_stress_completed_trades_positive`：`PASS`
- `paper_start_extended_base_relative`：`PASS`
- `paper_start_extended_stress_completed_trades`：`PASS`
- `paper_start_extended_stress_mdd_improvement`：`PASS`
- `paper_start_extended_stress_relative`：`PASS`
- `source_and_replay_identity`：`PASS`

## 证据边界

仅为 current-vintage 历史压力复现；两个起点窗口高度重叠，四个日历分段与经济门是在广泛历史暴露后固定的判断性检查。D+1/D+2 只是合成价格滞后，不能证明历史信号当时已发布或可交易。结论不授权 Demo、真实账户、资本或订单。

本文不包含门前隐藏的阈值日期、交易日期、单笔收益或信号数值；固定诊断仅在 qualification 后由 `diagnostics` 命令生成。
