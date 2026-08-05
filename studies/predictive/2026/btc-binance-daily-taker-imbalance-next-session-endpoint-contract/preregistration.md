# 预注册：BTCUSDT 主动订单流端点合同

状态：`DRAFT / NOT SEALED / NO OUTCOME OPENED`。

## 唯一主张

Binance Spot `BTCUSDT` 日频 taker-buy/sell quote-volume 对数比，是否在控制同日收益
和 quote-volume 变化后，对下一 UTC 会话收益提供跨阶段可复现的增量预测信息？

本题继承父研究已经冻结但从未运行到结果的特征、目标、OLS/LAD、月度 expanding refit、
sign lock、三阶段、损失门、block bootstrap 和逐年删除门。唯一变化是小时数据完整性
合同。父研究的结构停止永久保留，本题不得覆盖或改写它。

## 端点数据合同

- 官方来源仅限 Binance Spot `BTCUSDT` 月度 `1d`、`1h` kline ZIP 和相邻
  `.CHECKSUM`。
- `1d` 必须从上市后连续到阶段末，且 schema、时间单位、OHLC、成交额、taker 字段和
  close-time 全部有效。
- `1h` 行必须严格递增、唯一。位于 UTC 整点的行必须满足 close-time 等于 open-time
  加一小时减一毫秒；官方归档中的非整点行只记录并从精确端点查找中排除，不解释为
  `01:00` 或 `23:00` 端点。允许行与行之间存在官方归档缺口。
- 每个日特征只消费两个小时端点：下一日 `01:00` open 与 `23:00` close。两者任一
  缺失，该 origin 作为 `SOURCE_ENDPOINT_MISSING` 不进入模型；不插值、不 REST
  修补、不换场所。
- 截至冻结阶段末的全部可构造 origin 及每个至少 30 个 origin 的 UTC 日历年，完整双端点覆盖率均须
  `>=0.99`。低于门槛时在 model input、pre-result lock 和任何指标前停止。
- 通过覆盖门后，每阶段实际评分日期必须严格等于该阶段完整日历日期减去 preflight
  完整记录的端点缺失日期；训练、阶段评分和最终 pooled 检查使用同一集合，不得由后续
  分析重新要求 100% 或额外删日。
- 阶段最后一个冻结 decision 必须存在；否则不能用较早日期替代物理截止。
- 缺失只按时间戳判定并完整记录，不读取缺失目标的替代价格。覆盖门失败时也必须先写入
  checkpoint、manifest、代码和父实现 hash 绑定的 source-preflight-failure 证据，再
  永久停止该阶段。该政策不能在结果后修改。

已知暴露：父研究已枚举 2017-08 至 2021-12 的 28 个小时序列间隔异常，但没有计算
这些文件的特征、目标、系数、损失或收益。当前重试因此是 source-informed、outcome-blind，
不是全新未见数据。

## 特征、目标和可得时点

```text
r_d       = log(close_d / close_(d-1))
dlogQV_d  = log(quote_volume_d / quote_volume_(d-1))
OF_d      = log(taker_buy_quote_volume_d)
            - log(quote_volume_d - taker_buy_quote_volume_d)
decision  = d+1 00:05 UTC
entry     = d+1 01:00 UTC 1h open
exit      = d+1 23:00 UTC 1h close
target_d  = log(exit / entry)
available = d+2 00:00 UTC
```

日频 quote volume、taker buy quote volume 和推导的 taker sell quote volume 均须
严格为正；禁止 epsilon、截尾或删除极值。月度 refit 只读
`target_available <= refit decision` 的训练行。

## 模型与阶段

- `OLS_BASE=[r_d,dlogQV_d]`；`OLS_ADD=[r_d,dlogQV_d,OF_d]`；
- `LAD_BASE`/`LAD_ADD` 使用相同列，QuantReg `q=0.5`；
- 每月首个评分 origin expanding refit，至少 365 个成熟训练行；月内固定；
- BASE/ADD 的拟合与非有限预测 fallback、MSE/MAE、coverage 语义全部继承父实现；
- development：2020–2021，唯一 sign discovery；
- evaluation：2022–2023，locked sign；
- confirmation：2024–2026H1，locked sign；
- phase 2/3 只有前一 gate `PASS` 才能 fetch。
- checkpoint seal 只允许复用父题已披露的 phase-1（截至 2021-12）ZIP/CHECKSUM；
  共享目录出现后续月份、未知文件、符号链接或 partial 时拒绝 seal。
- prepare 捕获到的写入失败会清理本次 final/partial；进程中断遗留的任一 partial
  会阻止自动重试，必须先审计其暴露边界。

每阶段必须同时满足：OLS/LAD 系数中位数和末月系数形成/复制同一非零 sign；ADD 相对
BASE、零预测和历史均值/中位数的全部固定 point skill 严格为正；OLS/LAD 月度成功率
各至少 90%，逐年成功月数至少 `ceil(0.83×可用月数)`，最长连续失败月不超过 1；
main/replay 完全一致。

三阶段全过后，20 日 paired non-circular moving-block bootstrap（5000 次，
seed 20260723）的 OLS ADD-vs-BASE MSE skill 与 LAD ADD-vs-BASE MAE skill 的
5% 分位数均须大于零；每次删除一个评分年且不 refit 后，两类 skill 仍须大于零。

身份或端点覆盖失败为 `CANNOT_DETERMINE`；有效证据下方向或预测门失败为
`DOES_NOT_SUPPORT`。全部通过最多为 `SUPPORTS_WITHIN_SCOPE` 的预测候选。

## 禁止事项

不得因端点缺失改到 00:00/02:00、使用日线 open/close、REST/其他场所补洞；不得在
结果后改 sign、特征、控制、lag、目标、阶段、模型、损失、阈值或 gate；不得把预测
结果直接称为成本后 Alpha、B&H 超额、牛熊转折或可交易策略。
