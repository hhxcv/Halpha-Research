# Sources and prior evidence

访问日期：2026-07-23。

## 原始信号与数据

- Chicago Fed, [What Can Revisions to the NFCI Tell Us About Stock Market Volatility?](https://www.chicagofed.org/publications/blogs/chicago-fed-insights/2020/nfci-revisions)
- Chicago Fed, [NFCI FAQ](https://www.chicagofed.org/-/media/publications/nfci/nfci-faqs-pdf.pdf)
- Chicago Fed, [Changes to the NFCI and ANFCI](https://www.chicagofed.org/-/media/publications/nfci/nfci-technical-report-pdf.pdf)
- Chicago Fed, [NFCI release calendar](https://www.chicagofed.org/research/data/data-release-calendar)
- ALFRED, [NFCI vintages](https://alfred.stlouisfed.org/series?seid=NFCI)
- FRED, [VIXCLS](https://fred.stlouisfed.org/series/VIXCLS)
- Coinbase Exchange, [Get product candles](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles)

Chicago Fed 报告：实时 `T-1` 修订均值约 `0.001`、标准差约 `0.026`；正修订表示金融条件比此前
估计更紧。其 ROC 使用连续修订，对高 VIX 的分类领先最多约三周，AUC 约 70%-80%。图中的
`|revision| > 0.05` 是异常值高亮，不是最优阈值。本题据此只迁移 `T-1`、连续方向、`0.05`
解释尺度和 21 日 horizon；它们未在 BTC 上得到外部确认。

FAQ 与发布日历固定周三 08:30 ET、前一周周五观测以及节假日周四规则。技术报告说明变量加入、
替换、删除和变换会改写 NFCI 历史；对应 release 必须排除，但仍要应用到后续 vintage 状态。

ALFRED 用来重建每次发布当时可见的 NFCI，而不是读取今天的完整修订序列。FRED VIXCLS 只作为
发布日前公开市场状态控制。Coinbase 日线开盘是预测标签锚点，不等于已建模的真实成交或 PnL。

## 支持机制与强反证

- Karau, [Monetary Policy and Bitcoin](https://doi.org/10.1016/j.jimonfin.2023.102880)
- IMF, [The Crypto Cycle and US Monetary Policy](https://www.imf.org/en/publications/wp/issues/2023/08/04/the-crypto-cycle-and-us-monetary-policy-534834)
- New York Fed, [The Bitcoin-Macro Disconnect](https://www.newyorkfed.org/research/staff_reports/sr1052.html)
- Liu and Tsyvinski, [Risks and Returns of Cryptocurrency](https://www.nber.org/papers/w24877)
- Ma et al., [Monetary policy shocks and Bitcoin prices](https://www.sciencedirect.com/science/article/pii/S027553192200099X)

Karau 发现 BTC 对美国货币政策的反应具有制度变化：late-2020 后紧缩压低 BTC，早期样本却可能
方向相反。IMF 报告机构参与增强后 crypto 与风险承担渠道联系上升，响应尺度约数周。这两项只支持
把 2021+ 定义为有边界的当前制度假设，不能证明永久规律。

NY Fed 在 2017-2022 日内事件中发现 BTC 对多数宏观和货币政策意外近乎正交；Liu-Tsyvinski
发现较早样本里 BTC 自身动量与注意力比传统宏观因子稳定；Ma 等虽发现 FOMC 紧缩后的下跌漂移，
其事件、频率与 NFCI 修订不同。它们要求本题必须控制 BTC 动量、最新 NFCI 水平和 VIX，并把
“发布后剩余预测关联”与因果紧缩冲击严格区分。

## 已知限制

1. NFCI 含 VIX 和大量市场变量；修订可能只是已公开压力的滞后汇总。最新 `NFCI_r(T)`、发布日前
   VIX 水平及五观察变化是固定的强替代解释控制。
2. ALFRED 保存 release vintage，但底层 105 个输入的逐项发布时间与供应商版本未单独重建。
3. ALFRED `All Observations` (`file_type=2`) 为每个请求 vintage 返回当时完整可见列，避免自研
   type-3 稀疏 delta 状态机；ZIP 容器仍可在相同内容下改变，身份必须绑定规范化 POST 参数、每个
   解压成员和合并完整表的 SHA-256，而不是只绑定 ZIP SHA。
4. Coinbase public candles 是当前查询响应，没有交易所历史签名；请求、响应和哈希必须固定，并检查
   UTC 连续性、重复和缺口。
5. 21 日来自 VIX 研究的跨市场迁移，且外部作者已查看多个 lead/lag；本题只运行一次，不扫描邻近
   horizon。
6. 本题至少处于当前工作树多个 BTC 候选筛选之后，存在跨题 optional stopping。历史通过不能当作
   独立确认，更不能直接产生交易动作。

固定 Git 外缓存为
`${HALPHA_RESEARCH_DATA_ROOT}/btc-nfci-revision-riskoff-next-21d/2026-07-23-v1`；
同目录下既有 schema probe 不作为正式证据输入。
