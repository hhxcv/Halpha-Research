# BTC 递归网络活动缺口候选筛选

状态：`NO_GO_SOURCE_UNAVAILABLE_BEFORE_CHECKPOINT`

候选问题原拟检验：月末可得的 BTC 市值相对 30 日去重活跃地址所隐含网络活动水平的递归缺口，能否在价格状态、地址增长和递归价格—时间残差之外，增量预测未来 365 日收益。

独立方法审查只允许使用 Coin Metrics `AdrAct30dCnt`，明确禁止把每日 `AdrActCnt` 的 30 日均值作为备用口径，也禁止固定 Metcalfe 二次方、Wheatley 的 1.69、LOESS、目测支撑线或全样本回填。

2026-07-23 的 Community catalog 元数据请求没有返回 BTC `AdrAct30dCnt`，同时正常返回 `CapMrktCurUSD` 与 `PriceUSD`。按事前来源门，该候选在 checkpoint 之前停止；未请求指标值、未构造因子、未回测。

产品影响：`NONE`。

