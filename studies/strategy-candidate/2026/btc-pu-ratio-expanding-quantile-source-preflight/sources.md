# 来源与可重演性审计

访问日期：2026-07-23。

## 论文、规则与作者代码

- Yulin Liu 与 Luyao Zhang，*Cryptocurrency Valuation: An Explainable AI
  Approach*：[arXiv 2201.12893](https://arxiv.org/abs/2201.12893)。
- 本次只读保存的 arXiv v1 源码归档 SHA-256：
  `0856FEDAECCB9F78110CCFD4DF0B6C7C501EC413639C70D2FB18C3B85D296F51`。
- 作者仓库
  [sunshineluyao/CVML2021](https://github.com/sunshineluyao/CVML2021)，审计提交
  `47bae59deb2b70553daffedfc445e7fe819ca974`。主要固定文件：
  - `BTC_2020_12_31.csv`：SHA-256
    `C4EE5E95EF0EE39B617A1687056256133F5C83B5D0C1C4413E113E567C0F9DFB`；
  - `CMC.csv`：SHA-256
    `95A43F47F8D3E9B83470158A527816AE5D69E436396130D37512EB04BB7293B5`；
  - `UTXO_Age.csv`：SHA-256
    `438CD5CF35FFC65CA4D57A0AA04F84999E7CBEC8A2E7F9AB4F8FF9EB36B12040`；
  - `pur_Test.ipynb`：SHA-256
    `65609C6F83AA90D33ED9EDC5EE43ACF066A31B40C1AB97FDC559E2D54E31FE28`。
- `AlgorithmicTradingCV` 0.0.5 的 TestPyPI sdist：
  [固定下载地址](https://test-files.pythonhosted.org/packages/00/f1/5cca14f7f3f51c4a55c47b989b5b91c6884c6063f113b6ccaa58f2a2dedf/AlgorithmicTradingCV-0.0.5.tar.gz)，
  SHA-256
  `e26fa456372c8d6c3e4615a351ae24dbae9e42af0c4af51965fe4af7593d7625`。

作者代码的主规则是：逐日只用此前已有行计算扩张 `0.10/0.90` 分位，低于下分位
买入、高于上分位卖出。分位本身没有全样本前视，但代码用同一行 PU 和同一行
`PriceUSD` 成交；可交易迁移必须改为下一可执行报价，因此不能直接复用论文绩效。
作者账本还包含每次最多 100 BTC、至少买 1 BTC、样本末强制卖出等特殊语义。

## 指标定义

论文定义：

- `PU = PriceUSD / Token Utility`；
- `Token Utility = velocity × staking ratio / dilution rate`（主展示版本不含价格波动）；
- velocity 由每日总交易量相对供应量构造；作者数据中的每日总交易量等于
  Coin Metrics `TxTfrValAdjUSD` 加 CoinMarketCap `Volume`；
- staking ratio 是年龄超过一年的 UTXO 占供应量比例；
- dilution rate 是过去 90 日新发行量均值乘 365 后除以当前供应量。

论文正文把 velocity 描述为“过去 24 小时”，但作者提交的数据列不能仅靠正文和仓库
中的代码唯一重建；仓库没有提交该派生过程。这个文档—数据生成缺口本身也是精确
重演风险。

## UTXO 年龄

- [SciEcon/UTXO](https://github.com/SciEcon/UTXO)，审计 HEAD
  `6e43bec84ba82d3bdbfc629f6e18723545660d08`。
- 固定 BTC 文件名为 `BitcoinResultUTXO2021-02-10.csv`，Git blob
  `e3b487cf02ba4502b0a3f8713560677205db82a8`；主分支没有更晚 BTC 文件。
- 相关论文与代码说明见
  [Scientific Data](https://www.nature.com/articles/s41597-022-01254-0)；
  归档数据为 Harvard Dataverse DOI
  [`10.7910/DVN/XSZQWP`](https://doi.org/10.7910/DVN/XSZQWP)，V3。
- notebook 通过
  `bigquery-public-data.crypto_bitcoin.outputs/inputs` 重建 UTXO cohort。Google
  [BigQuery 公共数据说明](https://docs.cloud.google.com/bigquery/public-data)
  明确用户承担查询费用（每月免费额度除外），也没有为查询结果提供作者序列的持续
  版本身份。notebook 的年度 UTXO 循环还把 `STXOresult` 写入 UTXO 输出路径，
  需要人工判断/修正，不能被视为未经解释即可重放的生产流水线。

## Coin Metrics

- 论文作者说明原始 CM 数据来自
  [coinmetrics/data](https://github.com/coinmetrics/data) 的 `csv/btc.csv`。
- 当前仓库提交 `f1a36afb962731c387bb03982758ab0103063da5`（2026-05-24），
  `btc.csv` blob `5e50f336d268e1f3a38e9885b5aaef36de529700`。只读 HTTP range
  头部显示当前字段不含作者所需的 `TxTfrValAdjNtv`、`IssContNtv` 或
  UTXO 年龄序列。
- 2026-07-23 对 Community
  `catalog-v2/asset-metrics?assets=btc&metrics=...` 的元数据请求，在
  `TxTfrValNtv,TxTfrValAdjNtv,SplyCur,IssContNtv,SplyAct1yr` 及 velocity
  候选中只返回 `SplyCur`。该检查没有请求 time-series 值。
- 官方参考定义仍能说明
  [`TxTfrValAdjNtv`](https://docs.coinmetrics.io/asset-metrics/transactions/txtfrvaladjntv)
  是去除噪声和若干伪影后的链上转账额；“存在指标定义”不等于 Community
  用户具有当前和历史序列访问权。

## CoinMarketCap

- 作者仓库 README 明确表示，由于 API 历史订阅成本，研究者把网站历史数据手工
  复制到 Excel，再提交 `CMC.csv`；没有可验证的请求或点时版本。
- 当前 [CMC API 定价](https://pro.coinmarketcap.com/api/pricing) 显示免费计划没有
  历史数据，完整历史需要 Professional/Enterprise 等付费层。
- [CMC 历史数据指南](https://coinmarketcap.com/api/documentation/guides/get-historical-price-data)
  要求 API key，并通过 `quotes/historical` 或 `ohlcv/historical` 返回当前服务
  定义下的历史 `volume_24h`。即使购买，也仍需先证明它与作者 2021 年手工快照的
  口径及历史修订一致。
