# BTC PU 比率扩张分位策略来源预检

## 冻结前问题

Liu 与 Zhang 公布的 Price-to-Utility（PU）比率及其扩张历史
`10%/90%` 分位买卖规则，能否用公开、身份可固定、定义不漂移并可延展到论文
样本后的数据精确重演，从而允许另行冻结一次因果执行与绝对 BTC
buy-and-hold 对照研究？

## 路由与边界

- 路由：`STRATEGY_CANDIDATE` 的来源预检。
- 本目录没有 checkpoint、行情快照、论文样本后 PU 数值、收益、交易或回测。
- 论文和作者数据截至 2020-12-31 的内容已经公开，因而只能用于规则、公式和来源
  审计，不能作为独立验证。
- 来源不闭合时停止；不得把 Coin Metrics、CoinMarketCap、其他交易所或自行计算的
  近似字段静默替换成论文输入。

## 预检结论

`CANNOT_DETERMINE`

规则源码和论文训练数据可以固定，但目前无法从免费公开来源精确延展三项关键输入：

1. 论文将 Coin Metrics 调整后链上转账额与 CoinMarketCap 场外/交易所
   `volume_24h` 相加。作者明确说明 CMC 历史量是手工复制；当前免费 CMC 计划不含
   历史数据，作者也没有保存原始请求、取得时点或版本身份。
2. 一年以上 UTXO 占比的固定快照只到 2021-02-10。SciEcon 提供了 BigQuery
   生成 notebook，但没有持续更新的结果快照；重算需要新的查询执行与数据版本，
   不是作者序列的自然追加。
3. Coin Metrics 当前 Community catalog 对所需原始字段只返回 `SplyCur`；
   当前公开 `btc.csv` 也不再含作者使用的 `TxTfrValAdjNtv`、`IssContNtv`
   和 UTXO 年龄字段。

因此不能在 checkpoint 前证明论文 PU 指标在样本后仍具有同一数据生成过程。
使用现有替代字段可以形成新的“PU-like”指标，但它不能继承论文报告的收益，也应作为
另一个独立问题重新做理论、来源和试验次数审查。

