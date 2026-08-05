# 来源与适用性

访问日期：2026-07-23。

## 一手研究

1. Bhambhwani、Delikouras、Korniotis，
   [Do Fundamentals Drive Cryptocurrency Prices?](https://cepr.org/publications/dp13724-6)
   及其[作者研讨稿](https://wpcarey.asu.edu/sites/default/files/2021-11/george_korniotis_seminar_paper_november_8_2019.pdf)。
   论文以周频多币横截面构造 computing-power 和 network 因子。作者稿附录明确：
   `NET` 是一周内每日 log 活跃地址的平均；`ANET` 先将每种币的网络增长投影到其他币
   收益形成 factor-mimicking portfolio，再进行多币排名加权。论文的样本外含义是对
   其他币横截面的解释力，不是单 BTC 下一周收益预测。

2. Cong、Karolyi、Tang、Zhao，
   [Accounting for Cryptocurrency Value](https://economics.yale.edu/sites/default/files/2022-10/onchain_v18.pdf)。
   Table 9 直接报告新地址增长对未来一、二、三期收益的 Fama–MacBeth 系数不显著；
   作者把这解释为公开、连续的信息被及时吸收。其正向价值结果是多币
   `price-to-new-address` 横截面排序后的多空收益，不能转成单 BTC 时序规则。

## 指标与数据身份

3. Coin Metrics，
   [Active Addresses 定义](https://gitbook-docs.coinmetrics.io/network-data/network-data-overview/addresses/active-addresses)。
   `AdrActCnt` 是区间内作为 ledger change 发起者或接收者的唯一地址数；地址不等同于
   用户，交易所归集、地址复用和 UTXO 结构都会影响解释。

4. Coin Metrics，
   [官方免费数据归档](https://github.com/coinmetrics/data)。
   仓库由 Community API 生成并每日更新，但明确不保证字段集合永久稳定。它适合绑定
   current-vintage 原始身份；不能恢复每个历史决策日当时的供应商修订状态。

## 采用判断

- 数据源：`AVAILABLE_CURRENT_VINTAGE`。
- 单 BTC 精确预测公式：`NOT_ESTABLISHED`。
- 外部样本外方向证据：`CONTRADICTED_FOR_ADDRESS_INNOVATION`。
- 可直接迁移的成本后策略：`ABSENT`。
- 预审决策：`NO_GO_BEFORE_CHECKPOINT`。

