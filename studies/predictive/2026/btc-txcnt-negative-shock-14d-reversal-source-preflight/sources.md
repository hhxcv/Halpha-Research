# 来源与适用边界

访问日期为 2026-07-23。关键判断只使用期刊论文、作者/机构工作论文、Coin Metrics
官方文档和 Bitcoin Optech 技术说明。

## 直接交易活动—收益证据

### Koutmos（2018）

- *Bitcoin returns and transaction activity*，Economics Letters 167, 81–85，DOI
  `10.1016/j.econlet.2018.03.021`：  
  <https://www.sciencedirect.com/science/article/pii/S0165176518301125>

样本为 2013-01-02 至 2017-09-20 的 1,231 个日观察。双变量 VAR 分别使用 daily
transactions 和 unique addresses。正向一标准差活跃度创新后，第 3 日 BTC 累计响应约
`+0.30%`，第 6 日已回吐；return shocks 对 activity 的贡献更大。论文没有负事件阈值、
14 日目标、交易状态机、成本或独立样本外。

### Hu、Oxley、Lang（2019）

- *Can Economic Policy Uncertainty, Volume, Transaction Activity and Twitter Predict
  Bitcoin?*，University of Waikato Working Paper in Economics 12/19：  
  <https://repec.its.waikato.ac.nz/wai/econwp/1912.pdf>

样本为 2013-12-27 至 2019-02-11 的 1,873 日；交易数和地址数取对数变化，使用滚动与
recursive-evolving 时变 Granger、BIC 最大滞后 12、499 次 bootstrap，并检查同方差和
异方差。所有规格均未发现 transaction count 到 BTC return 的预测关系。这是本题最强
exact-variable 反证；最大滞后 12 不能转译为持有 12 或 14 日。

### Hau、Zhu、Shahbaz、Sun（2021）

- *Does transaction activity predict Bitcoin returns? Evidence from
  quantile-on-quantile analysis*，North American Journal of Economics and Finance 55,
  101297，DOI `10.1016/j.najef.2020.101297`：  
  <https://www.sciencedirect.com/science/article/pii/S106294082030187X>

样本为 2013-01 至 2018-12。交易活动含交易量、unique transactions 和 unique
addresses。关系随收益状态和交易活动分位变化：高活跃在牛市与熊市对应不同方向。它是
样本内非线性关联，不支持无条件负冲击反转。

### 多变量机器学习补充证据

- Filippou、Rapach、Thimsen，一手会议稿：  
  <https://portal.northernfinanceassociation.org/viewp.php?n=2240122640>

Coin Metrics 日数据、41 币种、54 个特征，`NumTrx` 使用相对 7/28 日均线的 log
deviation，目标为下一日回报，前向 OOS 至 2021-12-31。XGBoost 中 NumTrx 有有限特征
重要度，但没有隔离 BTC 方向、负冲击阈值或 14 日期限，只能支持“多变量辅助特征”。

## 理论与指标组成边界

- Cong、Li、Wang，*Tokenomics: Dynamic Adoption and Valuation*：  
  <https://www.nber.org/system/files/working_papers/w27222/w27222.pdf>

网络外部性和交易需求可影响长期采用与估值，但不推出短期负冲击均值反转。

- Bitcoin Optech，payment batching：  
  <https://bitcoinops.org/en/topics/payment-batching/>

多笔支付可以合并为一条链上交易，所以 `TxCnt` 不是跨时期稳定的一对一用户活动计数；
铭文、BRC-20 与 Runes 也会改变交易构成。

## Coin Metrics 官方来源

- `TxCnt` 定义：  
  <https://docs.coinmetrics.io/asset-metrics/transactions/txcnt>
- API 规则与限流：  
  <https://docs.coinmetrics.io/api>
- `AssetEODCompletionTime`：  
  <https://gitbook-docs.coinmetrics.io/network-data/network-data-overview/availability/asseteodcompletiontime>
- 历史重算与状态说明：  
  <https://gitbook-docs.coinmetrics.io/access-our-data/status-page>

`TxCnt` 是当日链上交易总数；对 BTC 不含 coinbase。日频 D 行覆盖
`D 00:00:00` 至 `23:59:59.999 UTC`，必须在日结束且 completion 完成后使用。

本次只读预检固定 cutoff 2026-07-22 的结构快照，仅用于来源身份审计，没有落盘：

| 对象 | 行数 / 字节 | SHA-256 |
|---|---:|---|
| raw JSON response | 6,410 / 706317 bytes | `5d3eb6d280065ad824fd63b0916e192e929639af9101afd0b87595a1fbcdbd3b` |
| canonical UTF-8 LF CSV | 6,410 / 334567 bytes | `aa604fa28552fc510f744858d70995b54c1cf124bc814a534baf6f1eaeebbaea` |

canonical 列固定为
`asset,time,TxCnt,AssetEODCompletionTime`。若未来做 append-only paper 采集，必须保存
原始响应字节、完整 URL、UTC 获取时间、HTTP `Date` 和限流头、SHA-256，再生成上述
固定列 canonical 文件及哈希；未知或 completion 未完成时不行动。

官方文档的保守限额为每 IP 每 6 秒 10 次。一次响应头出现更高 download plan 配额，不
构成稳定契约，采集器必须按较低官方限额节流。

## PIT 与许可边界

Community API 不提供历史 first-release vintage，`TxCnt` 也没有可查询的 revision
时间。2021-02-26 以前大量 `AssetEODCompletionTime` 是集中回填，不能代表原始发布
时点。短期 GitHub archive 不足以重建全历史。

因此：

- current-vintage 历史关联：`GO`；
- 历史 operational/PIT 回测：`NO_GO`；
- 未来 completion 后 append-only paper 采集：`CONDITIONAL_GO`；
- 真实资金或商业使用：`LICENSE_BLOCKED`。

Coin Metrics Community 数据的明确免费边界是非商业用途，官方归档采用 CC BY-NC 4.0。
个人真实资金是否构成商业使用不能由 Halpha 自行推定；进入任何真实资金用途前必须取得
商业许可/书面确认，或另立从 Bitcoin 节点自行计算的来源合同。
