# 观测到的网页接口契约

观测日期：2026-07-26（Asia/Shanghai）

以下接口均由 Binance 官方网页实际调用。用无登录 Cookie、无 API Key 的普通 HTTP GET 再次请求时返回 HTTP 200 和 `code = "000000"`。这证明当前可读，不证明它们是受支持的正式开发者 API。

## 接口

| 用途 | 路径与主要参数 | 关键字段 | 当前鉴权 |
|---|---|---|---|
| 全市场聪明钱列表 | `/bapi/futures/v1/public/future/smart-money/signal/list?timeRange=30m` | `symbol`, `side`, `netNotional`, `longNotional`, `shortNotional`, `longTraders`, `longWhales`, `shortTraders`, `shortWhales`, `longQty`, `shortQty`, `longAvgEntryPrice`, `shortAvgEntryPrice` | 未登录可读 |
| 当前合约总览 | `/bapi/futures/v1/public/future/smart-money/signal/overview?symbol=BTCUSDT` | 全部交易员与巨鲸的多空人数、数量、平均入场价、盈利人数、`updateTime` | 未登录可读 |
| 窗口交易量分项 | `/bapi/futures/v1/public/future/smart-money/signal/details/stats?symbol=BTCUSDT&timeRange=30m` | 多空交易员人数、交易量、巨鲸人数和巨鲸交易量 | 未登录可读 |
| 窗口明细 | `/bapi/futures/v1/public/future/smart-money/signal/details/list?symbol=BTCUSDT&page=1&rows=10&timeRange=30m&sortingField=TIME&sortingOrder=DESC` | 公开交易员或匿名聚合组的方向、净量和最后交易时间 | 未登录可读 |
| Top Traders 排行 | `/bapi/futures/v1/friendly/future/smart-money/top-trader/list`，带 `timeRange=30D`, `rankingType=PNL`, `order=DESC`, `page`, `rows` 等参数 | 30 日 PnL/ROI、资产、订阅数、仓位公开状态、榜单更新时间 | 未登录可读 |

`timeRange` 已观测支持 `30m`、`1h`、`24h`、`7D`、`ALL`，大小写敏感。2026-07-26 的一次直接请求中，30 分钟列表返回约 650 个合约记录。

## 字段语义陷阱

1. `netNotional` 在列表响应中等于 `longNotional + shortNotional`，不是多减空。需要自己计算带符号差额。
2. 卡片的 “Dominant Flow” 显示优势方向及该方向的名义量，不是 `longNotional - shortNotional`。
3. `30m/1h/24h/7D` 是窗口资金流；`ALL` 是当前持仓。两者虽使用相似字段名，经济含义不同。
4. 交易员包含巨鲸。独立比较必须先从交易员总量中减去巨鲸量。
5. 明细只显示公开分享仓位的交易员和匿名聚合，不能据此重建每个聪明钱账户。
6. 页面“未实现盈亏”可由当前价格、聚合数量和平均入场价机械计算：

```text
long_upnl  ~= (current_price - long_avg_entry) * long_qty
short_upnl ~= (short_avg_entry - current_price) * short_qty
```

因此它很大程度上描述已经发生的价格变化，不能未经前向检验就当作未来方向变量。

## 新鲜度与运维

- 网页列表显示约 30 秒刷新倒计时。
- 一次 BTCUSDT 观测中：
  - `overview.updateTime` 为 `2026-07-25 14:30:20 +08:00`；
  - 30 分钟明细的最新交易时间为 `2026-07-26 13:27:53 +08:00`；
  - 两者相差约 22.96 小时。
- 该单点不能证明总览固定每日更新，但足以证明“页面每 30 秒刷新”不代表所有仓位字段都每 30 秒刷新。使用总览前必须检查 `updateTime`。
- 响应未观察到标准 `X-MBX-USED-WEIGHT-1M` 头，也没有公开的端点级权重说明。

采集器至少应持久化：

```text
request_started_at
response_completed_at
http_status
business_code
schema_hash
response_sha256
record_count
overview.updateTime
max(details.lastTradeTime)
```

并采用：

- 60 秒以上轮询、随机抖动；
- 429/418 指数退避；
- schema hash 变化立即熔断；
- 陈旧时间戳、空响应或业务码异常时 fail closed；
- 原始响应不可变保存，派生特征另表生成；
- 不向该网页接口发送 Halpha 或用户的任何 API Key。
