# BTC Alternative.me 恐惧贪婪指数下一日收益前向研究

状态：`FORWARD_COLLECTION_STARTED`

本问题只检验一项预测主张：

> 在 Halpha 实际取得数据之后，Alternative.me 当日 Bitcoin Fear & Greed
> 指数是否能在 BTC 自身 30/90 日价格、波动、回撤与成交量状态之外，增量预测
> Binance USDⓈ-M `BTCUSDT` 下一 24 小时收益？

它源于父预检
`btc-alternative-fear-greed-next-week-source-preflight`。父预检已经否定用当前
`limit=0` 历史下载进行严格 point-in-time 回测，因为供应方没有逐日首次发布时间、
修订记录和方法版本。本问题不修补历史，只从 checkpoint 之后保存 Halpha 当时真正
看到的响应。

## 当前允许做什么

- 每次运行 `capture` 时保存 API 原始响应、HTTP 获取时刻和选定响应头、SHA-256，
  并保存同一供应方的固定日期 PNG；
- 同一 `provider_date` 的第一次成功捕获才可成为未来预测输入；
- 后续重复捕获只检查响应是否延迟、重编码或修订，不能覆盖第一次观察；
- 原始字节保存在共享 Git 外研究数据根，当前捕获清单保存在 Git 外 `latest/`；
  达到阶段边界时才把固定清单摘要保存为 Git 内证据。

当前禁止：

- 下载 `limit=0` 历史值；
- 获取、计算或查看本问题的未来 BTC 目标收益；
- 拟合模型、选择方向、调整 horizon、阈值或特征；
- 创建策略候选、Halpha 计划、Demo 交易或任何账户动作。

## 冻结预测合同

- 主输入：
  `contrarian_fg = (50 - first_observed_value_for_provider_date) / 50`；
- 可行动时间：API 响应完成后严格更晚的第一根 Binance `BTCUSDT` 1 分钟开盘；
- 结果：该开盘至恰好 1,440 分钟后开盘的简单收益；
- 基线：只使用决策时已经完整结束的 UTC 日线，构造 30/90 日动量、30 日波动、
  90 日最大回撤和前一完整日相对 30 日中位数的 quote volume；
- 模型：固定 `Ridge(alpha=1)`，比较价格/量基线与仅多一个 FG 输入的模型；
- 阶段：90 日 development、90 日 evaluation、90 日 confirmation；
- 只有 evaluation 与 confirmation 都满足 checkpoint 中预先固定的损失改善、
  系数方向和 HAC 不确定性门，才允许另开包含成本与执行约束的
  `STRATEGY_CANDIDATE`。

即使预测门通过，本问题也不证明费用后盈利，不授权产品或交易。

## 命令

```powershell
research\.venv\Scripts\python.exe research\studies\predictive\2026\btc-alternative-fear-greed-next-day-forward-pit\study.py checkpoint
research\.venv\Scripts\python.exe research\studies\predictive\2026\btc-alternative-fear-greed-next-day-forward-pit\study.py capture
research\.venv\Scripts\python.exe research\studies\predictive\2026\btc-alternative-fear-greed-next-day-forward-pit\study.py validate
```

`capture` 是一次性只读获取，不是常驻服务或交易任务；缺少某日即记为缺样，不回填。

当前有界结论：`INSUFFICIENT_EVIDENCE`。

首次合格捕获完成于 `2026-07-27T20:56:15Z`，对应供应方日期
`2026-07-27`；它只是一条尚未配对目标收益的前向输入，不能形成方向判断。
