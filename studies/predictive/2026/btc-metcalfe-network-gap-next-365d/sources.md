# 来源与筛选依据

访问日期：2026-07-23。

1. Coin Metrics Community catalog 元数据请求：

   ```text
   https://community-api.coinmetrics.io/v4/catalog-v2/asset-metrics
     ?assets=btc
     &metrics=AdrAct30dCnt,CapMrktCurUSD,PriceUSD
   ```

   返回的 BTC `metrics` 只含：

   - `CapMrktCurUSD`，1d，2010-07-18 至 2026-07-22，`community=true`；
   - `PriceUSD`，1d，2010-07-18 至 2026-07-22，`community=true`。

   `AdrAct30dCnt` 被省略。Coin Metrics API 契约说明：多个 metric 同时请求时，JSON 中缺失 metric 名意味着该资产/频率不支持该 metric；因此不能把它当作当前 Community 可达来源。

2. [Coin Metrics：Active Addresses](https://docs.coinmetrics.io/network-data/network-data-overview/addresses/active-addresses)
   - `AdrAct30dCnt` 是截至该日向后 30 日参与 ledger change 的去重地址数，比每日地址数的算术均值更贴近冻结问题的“月内网络参与存量”。
   - 官方同时警告 active address 只是用户代理，受链结构、廉价造址、自转账和其他活动口径影响。
3. [Wheatley 等（2019）](https://doi.org/10.1098/rsos.180538)
   - 提供 generalized Metcalfe 假设，也明确披露活跃地址不等于用户、非平稳伪回归、价格反向驱动活动和长期制度漂移。
4. [Cong、Li 与 Wang（2021）](https://doi.org/10.1093/rfs/hhaa089)
   - 网络外部性为机制先验，但采用与价格是内生共同决定，不支持把地址缺口直接称为因果价值。
5. [Koutmos（2018）](https://doi.org/10.1016/j.econlet.2018.03.021)
   - 收益冲击对交易活动的作用更强，活动冲击后的收益很快反转，构成强反方证据。

