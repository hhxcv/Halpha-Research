# 来源与适用边界

访问日期：2026-07-28。

## Alternative.me 官方来源

- 指数、组成项与方法说明：
  <https://alternative.me/crypto/fear-and-greed-index/>
- API 规则、参数、字段与示例：
  <https://alternative.me/crypto/fear-and-greed-index/#api>
- 本问题只请求最新值：
  <https://api.alternative.me/fng/?limit=1&format=json>

官方页面说明：

- 当前指数针对 Bitcoin；
- 每日更新；
- 公开组成包括 volatility 25%、market momentum/volume 25%、
  social media 15%、surveys 15%（暂停）、dominance 10% 和 trends 10%；
- API 的 `limit=1` 返回最新值和 `time_until_update`，但没有逐日
  `first_public_time`、revision id、历史方法版本或组成项原始值；
- 展示或使用数据需要在相邻位置注明 Alternative.me 来源。

因此本问题只能从实际响应完成时刻开始建立可用性，不把供应方时间戳等同为
Halpha 已经获得数据的时间，也不使用当前服务器返回的历史视图冒充逐日 PIT 数据。

## 父预检与外部研究动机

父问题：
`research/studies/predictive/2026/btc-alternative-fear-greed-next-week-source-preflight/`

父预检记录了 He、Shen、Zhang 与 Zhang（2023），
“Predicting cryptocurrency returns for real-world investments: A daily updated
and accessible predictor”，*Finance Research Letters* 58, 104406，
<https://doi.org/10.1016/j.frl.2023.104406>。

该论文提供继续检验 1 日至 1 周预测的外部动机，但未提供可审计代码、原始逐日
输入快照或供应方修订身份，不能替代本问题的前向数据。

## 最强替代解释

供应方公开说明中至少 50% 名义权重直接使用 BTC 波动、回撤、动量和成交量，
dominance 也含 BTC 市值。因此指数的任何相关性可能只是已知价格状态的再包装。
本问题的核心门是相对同一时点价格/量基线的**增量**预测，而不是 FG 单变量相关。

