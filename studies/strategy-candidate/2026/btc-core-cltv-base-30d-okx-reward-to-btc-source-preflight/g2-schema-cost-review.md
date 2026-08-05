# G2：OKX 官方 schema 与成本来源审查

```yaml
reviewed_at: 2026-07-24
scope: OFFICIAL_DOCUMENTATION_ONLY
new_api_calls: 0
historical_outcomes_opened: false
decision: STOP_HISTORICAL_TRANSFER_PATH_NOT_REPLAYABLE
```

## 匿名价格数据可做什么

OKX 官方 Market Data 不要求认证。`GET /api/v5/market/history-candles`：

- 限频为每 IP 每 2 秒 20 次；
- `after` 返回早于指定 `ts` 的记录，`before` 返回更新记录；
- 支持 `1H`，行语义为
  `[ts,o,h,l,c,vol,volCcy,volCcyQuote,confirm]`；
- SPOT 的 `vol` 是 base 数量，`volCcyQuote` 是 quote 数量；
- 只能使用 `confirm=1`；无成交周期可能沿用上一周期 OHLC，必须同时检查 volume；
- 只承诺非 1 秒频率为“recent years”，没有给出精确最早时间；
- 全球官方页写单页最多 300，土耳其官方镜像写最多 100。若未来另有合格候选，
  下载器应事前固定 `limit=100`，再用不输出价格的 schema probe 验证分页、
  排序、重复和缓存一致性。

因此 OKX candles 可以作为场内策略的候选价格源，但当前文档本身不证明 2024 年
以来的完整覆盖。

## 交易费用

精确 `GET /api/v5/account/trade-fee` 属于需认证的 Trading Account API，费率由
账户等级、instrument fee group、司法实体和可能的激励计划共同决定。当前全球
公开框架中，BTC-USDT 属 Group 1、CORE-USDT 属 Group 2；普通用户两组 taker
均为 0.10%。这支持预注册的每腿 10 bp 当前基准，但不是历史账户费率证据。

本候选已经冻结“实际费率高于 10 bp 时取较高值”，但没有账户历史时，不能宣称
逐时点费用已经验证。即便把每腿成本提高，也仍不能补足链路可用性。

## 充提与链路

官方 `GET /api/v5/asset/currencies` 会返回：

- KYC entity 对应的支持链；
- `canDep`、`canWd` 和预计重开时间；
- 最低充提、到账/解锁确认数；
- 当前固定提现费。

但 Funding Account API 必须认证，返回值与当前账户的 KYC entity 相关。官方只
提供个人 withdrawal history，不提供整个场所的历史链状态或历史费用时间序列。
未找到可以匿名、按时间分页重演下列事实的一手来源：

- 某日 CORE 是否支持 Core 主网充值；
- 某笔 CORE 在冻结 168 小时窗口内何时到账；
- 某日 BTC-Bitcoin 是否可提现及适用固定费；
- 网络维护、区域限制和账户实体变化。

对纯场内持仓，这一缺口可以通过“资产始终留在 OKX”的策略定义规避；Core 原生
staking 不行，因为奖励起点必然在链上。因此本候选不具备可审计的历史执行路径。

## 判定

`STOP_HISTORICAL_TRANSFER_PATH_NOT_REPLAYABLE`

这是预注册 G2 的来源失败，不是收益计算。不得继续 G3、请求历史 candles/reward，
也不得把当前链状态、当前费用或理想到账时间回填历史。
