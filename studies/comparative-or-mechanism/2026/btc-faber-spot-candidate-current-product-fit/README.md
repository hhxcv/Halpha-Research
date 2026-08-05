# BTC Faber 现货候选与审计时产品契约适配

问题：已经得到 `SUPPORTS_WITHIN_SCOPE` 的
`FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V2`，能否在不改变工具、信号、
持有状态、成本和退出规则的前提下，由当前 Halpha 直接执行计划忠实表达？

结论：`DOES_NOT_SUPPORT`。

这不是对父候选经济结论的反驳。父候选只支持“Binance Spot BTCUSDT、1x
未杠杆、月频 long/cash、目标不变时继续持有”的暴露历史结论；当前产品固定为
Binance USDⓈ-M `BTCUSDT-PERP` 的一次性入场—退出周期，并要求至少一种自动
止盈、收益锁定或最长 30 天的时间退出。把现货换成永续、把跨月持有改成有界
自动退出，都会改变研究中被冻结的候选。

因此，本审计不创建 Demo 计划，也不把父候选计入当前 Halpha 产品可交易候选。
当前可采取的动作只有二选一：

1. 由产品所有者另行决定是否扩展为“现货、持久月度目标仓位”产品范围，之后重新
   验证实际费用、执行、状态恢复和 UI；
2. 保持当前一次性永续范围，等待一个在该工具、持有周期、费用和退出语义下独立
   通过资格门的候选。

父研究截至其冻结边界的最后一个已执行目标是现金；它有意不执行
`2026-07-01T00:01Z` 的新信号，因此本审计不推断 2026-07 或当前时刻应当持有
BTC 还是现金。

运行：

```powershell
.venv/Scripts/python.exe studies/comparative-or-mechanism/2026/btc-faber-spot-candidate-current-product-fit/audit.py audit
```

命令只核对本仓已保存的父研究工件，并按 2026-07-31 已冻结的产品契约重放适配判断；它不读取或依赖当前 Halpha 仓库、产品数据库、账户、凭据或运行配置，也不调用任何交易所变更接口。因此结果只说明审计时的产品契约，不声称代表当前产品状态。
