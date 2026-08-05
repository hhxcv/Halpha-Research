# Binance USDⓈ-M 聪明钱信号前向价值预检

本目录研究一个单一、可证伪的问题：

> 在信号真实可得之后，Binance USDⓈ-M `BTCUSDT` 聪明钱 30 分钟资金流失衡，是否能在已有价格动量、主动买卖量、持仓量变化和资金费率之外，增量预测下一小时收益？

当前只完成来源与研究可行性预检，没有查看该问题的任何未来收益结果，也没有启动产品集成或交易。

## 当前结论

`INSUFFICIENT_EVIDENCE`

- **可监控性成立**：2026-07-26 未登录、无 API Key 的普通 HTTP 请求可以读取聪明钱列表、合约总览、交易员/巨鲸分项和明细 JSON。
- **正式 API 身份不成立**：这些接口位于 Binance 网站使用的 `/bapi/.../smart-money/...` 路径，未在 Binance Developer Documentation 中找到对应的正式接口说明、版本承诺、速率限制或变更记录。
- **预测价值未成立**：当前只有当期页面和接口结构，没有真实可得时间下冻结的历史信号序列；不得用当前胜者名单回填历史，也不得用当前未实现盈亏解释同一时点之前已经发生的价格变化。

## Binance 官方口径

根据 Binance 官方 FAQ：

- “聪明钱用户”来自 USDⓈ-M 合约用户：
  - `1,000 USD < 过去 30 日盈亏 <= 100,000 USD`、30 日收益率至少 50%，且总盈亏为正；或
  - 过去 30 日盈亏超过 100,000 USD，且总盈亏为正。
- “巨鲸用户”是聪明钱用户的子集：过去 30 日盈亏超过 100,000 USD，且总盈亏为正。
- “交易员”口径包含巨鲸，二者不是互斥分组。
- 30 分钟、1 小时、24 小时、7 天展示选定窗口内的净交易量方向；`ALL` 展示当前持仓方向，不能与流量窗口混为一列。

这意味着“巨鲸”更接近**近期绝对盈利很大的聪明钱子集**，不等同于按账户资产或当前仓位定义的传统大户。

## 固定主信号与结果

仅在前向采集开始后，对每个 UTC 整点使用该时点前最后一个成功完成的 30 分钟快照：

```text
flow_imbalance_t =
  (longNotional_t - shortNotional_t)
  / (longNotional_t + shortNotional_t)

flow_oi_t =
  (longNotional_t - shortNotional_t)
  / open_interest_notional_t
```

主结果为下一可执行 Binance 1 分钟开盘价到 60 分钟后开盘价的简单收益。主检验为：

```text
next_1h_return ~
  const
  + lag_30m_return
  + taker_buy_sell_imbalance
  + open_interest_change
  + funding_rate
  + flow_oi
```

比较对象：

1. 只有价格动量；
2. 价格动量 + 主动买卖量 + OI 变化 + 资金费率；
3. 基线 2 + `flow_oi`。

只有模型 3 在后续未触碰阶段持续改善方向损失/平方损失、系数方向稳定，并在估计摩擦后仍具有经济量级，才允许另开 `STRATEGY_CANDIDATE`。否则停在研究层。

## 次级解释变量

以下变量只用于解释机制，不得在看过主结果后替换主信号：

```text
whale_imbalance =
  (longWhalePositions - shortWhalePositions)
  / (longWhalePositions + shortWhalePositions)

non_whale_long  = longPositions  - longWhalePositions
non_whale_short = shortPositions - shortWhalePositions

non_whale_imbalance =
  (non_whale_long - non_whale_short)
  / (non_whale_long + non_whale_short)

whale_divergence = whale_imbalance - non_whale_imbalance
```

不能直接比较“交易员失衡”和“巨鲸失衡”，因为前者包含后者。

## 建议采集阶段

- 4 周 development：只用于确认字段、延迟、缺失率、标准化和固定门槛；
- 4 周 evaluation：不得改信号方向、窗口和结果期限；
- 4 周 confirmation：再次封存；只有 evaluation 通过才打开。

采集间隔建议 60 秒并带随机抖动。网页倒计时显示约 30 秒刷新，但未文档化接口没有公开限流契约；出现 429/418、字段变化或陈旧数据时应退避并停止出信号。

## 产品边界

`product_effects = NONE`

本预检不修改 Halpha L0-L4 当前事实，不创建策略计划，不接入 Demo，不使用真实账户、API Key、资金或订单。
