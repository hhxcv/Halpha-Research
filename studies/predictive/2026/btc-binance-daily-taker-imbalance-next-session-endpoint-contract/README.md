# BTCUSDT 日频主动订单流与下一会话收益：端点数据合同

本目录重新提出一个尚未读取过结果的预测问题：Binance Spot `BTCUSDT` 当日主动买卖额
对数比，在控制同日收益和成交额变化后，能否稳定改善下一 UTC 会话收益预测。

它不是对父研究经济结果的重跑。父研究
`btc-binance-daily-taker-imbalance-next-session-return` 在任何特征、目标、系数或收益被
计算前，因“所有小时必须连续且逐日完全对账”的来源合同停止。那个合同对本题实际使用的
两条目标价格端点要求过宽。本题保留相同特征、目标、模型、阶段和结果门，只把来源合同
缩到实际消费者：

- 日频特征仍只来自 checksum 绑定的官方 `1d` bar；
- 目标只读取下一日 `01:00 UTC` 小时 bar 的 open 和 `23:00 UTC` 小时 bar 的 close；
- 非目标小时缺口不插值、不补齐，也不再被当成目标身份失败；官方归档中的非整点小时
  行只记录并排除出精确端点查找；
- 任一目标端点缺失时整行不计分；全期及每个至少 30 行的日历年端点覆盖率必须
  `>=99%`，否则在结果前停止；
- 通过覆盖门后，阶段与 pooled 评分日期必须精确等于冻结日历减去 preflight 已记录的
  缺失端点日期；覆盖失败也写入只含时间戳/计数和身份绑定的结构化停止证据；
- 阶段最后一个目标必须存在，保证物理截止没有悄悄前移。

来源重试已经知道父数据存在 28 个小时序列间隔异常，但不知道其中哪些落在目标端点，
也没有查看任何订单流值、目标收益或模型结果。99% 是事前的数据可用性门，不是按收益
选择的缺失处理。

## 固定问题与顺序

特征与目标：

```text
r_d       = log(close_d / close_(d-1))
dlogQV_d  = log(quote_volume_d / quote_volume_(d-1))
OF_d      = log(taker_buy_quote_volume_d)
            - log(quote_volume_d - taker_buy_quote_volume_d)
decision  = d+1 00:05 UTC
entry     = d+1 01:00 UTC 小时 bar open
exit      = d+1 23:00 UTC 小时 bar close
target_d  = log(exit / entry)
available = d+2 00:00 UTC
```

每月首个评分日只用已成熟目标做 expanding refit。`BASE=[r_d,dlogQV_d]`，
`ADD=[r_d,dlogQV_d,OF_d]`；主模型为成熟 `statsmodels` OLS/MSE，稳健模型为
LAD/MAE。development 只发现一次 OLS/LAD 共识方向，后两段必须复制：

1. `2020-01-01..2021-12-31` development；
2. `2022-01-01..2023-12-31` evaluation；
3. `2024-01-01..2026-06-30` confirmation。

任一阶段的方向、增量损失、拟合覆盖或重放门失败即停止；不得改符号、滞后、目标、
模型、阈值、年份或缺失门救援。三阶段及固定 block bootstrap、逐年删除全部通过，也
只形成一个预测候选；必须另立含成交、成本和 B&H 绝对比较的策略题，才可能申请
Demo/paper 前向验证。

## 数据与实现复用

研究只允许在 seal 时复用父题已验证但未计算结果的外部 phase-1（截至 2021-12）ZIP
与 CHECKSUM 缓存；未知文件或更晚月份会使 seal 失败。每次 fetch 仍重新取得官方
`.CHECKSUM` 并逐文件绑定。后续阶段只有前一阶段 gate 为 `PASS` 才下载。实现通过薄适配
复用父题已封存的下载、解析、月度拟合、损失和重放代码，只替换端点数据合同；checkpoint
同时绑定薄适配和父实现 SHA-256。没有新增三方依赖或测试文件。

## 边界

小时 open/close 只是可复现的价格代理，不证明该价可成交；本题不计手续费、价差、滑点、
延迟或容量。广泛 BTC 历史已被项目其他研究接触，阶段隔离只防止本问题内结果驱动修改，
不声称心理上 untouched。研究不创建计划，不进入 Demo，不触碰产品运行时、真实账户、
资金或订单。
