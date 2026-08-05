# BTC 季度贴水交割前退出的现货替代：来源门审查

## 结论

`INSUFFICIENT_EVIDENCE`

这是一个 `STRATEGY_CANDIDATE` 研究问题的失败来源门记录，不是候选策略、套利结论或产品交接物。开发期价格结果、收益、回撤和交易信号均未计算；评价期与确认期也未打开。

## 固定问题与边界

原问题检验：当 Binance USD-M 当季 BTCUSDT 交割合约相对现货出现足够贴水时，以固定 `beta=1` 的合约多头暂时代替现货，并在交割前 24 小时退出，是否能在四次换腿成本后增加 BTC 数量。

- 开题年份：2026
- 主要类型：`STRATEGY_CANDIDATE`
- 基准：持续持有 1 BTC 现货
- 原开发期：2021-03 至 2023-12 的 12 个当季合约
- 原评价期：2024-03 至 2025-12；未打开
- 原确认期：2026-03、2026-06；未打开
- 研究用途：只决定是否值得继续研究；不授权 Demo、真实账户、资金、订单或产品实现

## 实际失败

2026-07-24 的开发期来源预检在官方月度归档
`BTCUSDT-8h-2021-04.zip` 第 73 行停止：

```text
open_time_ms     = 1619308800000
expected_close   = 1619337599999
recorded_close   = 1619323258146
next_open_time   = 1619337600000
```

该记录不是完整 8 小时 bar，而原问题预先要求所有行动窗口采用完整、连续的已关闭 8 小时网格。继续计算必须新增“丢弃、拼接或替换异常 bar”的规则；来源异常已经暴露后再选择规则会改变数据和行动语义，因此本次审查没有修补数据或继续读取收益。

原始 ZIP：

- 来源：Binance Public Data 月度现货 K 线归档
- 字节数：6,136
- SHA-256：`7ce713b6f11fc1fc17888871be3936f36c2632ff0f19aa469e08093e399871e3`
- 复用状态：该字节身份已由仓库内其他历史研究引用，不新增 Git 内或 Git 外副本

精确失败回执保存在
[`evidence/development/preflight.json`](evidence/development/preflight.json)。

## 工作树代码审查

未提交工作树曾包含一份 147,065 字节、4,132 行的专用 `study.py`，同时自建下载、归档校验、双路解析、账本、重放、封存和阶段门。它在来源门前没有产生任何市场结果，也重复了当前共享数据身份和成熟研究工具已经承担的能力。

- 原脚本 SHA-256：`b5eb71953b195393448a8b39997bcce678a92c66cdf432b75533c41862ab1b71`
- 原语义封存文件 SHA-256：`8096f8d0233b007c605fd5b29b2c0cab138544f3d577e53f15b0017c21bc47a5`
- 原预注册文件 SHA-256：`3b6fb8c9cf5badf3834d5d570e2ed51082e2956aa930de867c4f5c1f0e9b1557`

本次只保留改变结论的来源失败，不把无当前消费者的通用研究框架并入仓库。该记录不能重演收益，因为从未形成可审查收益；未来若出现明确决策价值，应新建问题，先固定异常 bar 处理规则，并使用当前 `research/halpha_research_data.py` 与适合的成熟组件。已查看的来源异常和本次搜索历史仍须披露，不能恢复为“从未接触”的证据。

## 最强支持与反证

- 最强支持：固定到期合约可能存在随期限缩短而变化的基差，问题具有可检验机制。
- 最强反证：开发数据在第一个完整性门就不满足预注册网格；没有任何成本后结果可供判断。
- 能改变结论的新证据：事前固定且不依赖结果的异常 bar 处理方法、重新封存的开发问题，以及通过来源门后得到的完整尝试分布。

## 资料

- [Binance Public Data](https://github.com/binance/binance-public-data)，月度 Spot 与 USD-M 归档约定，访问于 2026-07-25。
- Schmeling、Schrimpf、Todorov，[Crypto carry](https://www.bis.org/publ/work1087.htm)，用于机制与受限套利边界。
- Matsui、Al-Ali、Knottenbelt，[On the Dynamics of Solid, Liquid and Digital Gold Futures](https://arxiv.org/abs/2202.09845)，用于期限与基差关系的背景，不证明本规则盈利。
