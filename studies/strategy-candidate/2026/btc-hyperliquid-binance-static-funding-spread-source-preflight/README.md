# BTC Hyperliquid–Binance 静态 funding 差：来源与执行预检

状态：`NO_GO_CURRENT_VALUE_AND_EXECUTION_CONTRACT_BEFORE_CHECKPOINT`

研究类型：`STRATEGY_SOURCE_AND_EXECUTION_PREFLIGHT`

## 结论先行

Tony Lau（2026）的冻结复现包提供了一个值得区分于单场所 carry 的描述性事实：在其
2023-05-12 至 2026-06-17 的样本中，Hyperliquid BTC 永续资金费平均高于 Binance
BTCUSDT 永续资金费。这个事实只支持继续审查一个机制，不支持作者所称的可交易净收益、
Sharpe、回撤、清算安全或资本收益。

本预检在建立 Halpha 数据 checkpoint 前停止，理由有两层：

1. 作者的“真实”账本没有使用两腿同步的实际 mark/oracle、同币数量 P&L、逐次资金费金额、
   账户保证金或真实成交成本，因此 `7.13% NET APR`、`Sharpe 8.87` 和 `maxDD -1.89%`
   不是可执行策略证据。
2. 即使暂时接受作者有利的归一化收益，BTC 每腿 1x、两边各实存一份名义资本时，全样本资本
   收益约 `3.565%/年`，低于包内同期 3 个月美国国库券均值 `4.71%/年`。2026 年截至
   6 月 17 日，即便每腿 2x 或 3x，作者口径年化资本收益也只有约 `2.18%` 或 `3.27%`，
   低于同期约 `3.70%` 的短债收益；这些数字尚未扣真实费用、流动性和场所风险。

因此当前既没有足够价值支持独立重建，也不能用更高杠杆、动态阈值、venue 择优或多资产池
挽救结论。本目录不下载 Halpha 行情、不创建 checkpoint、不运行本地策略回测，也不进入
Demo、产品运行时、真实账户、资金或订单操作。

## 唯一冻结问题

仅考虑 BTC，预先固定 Binance 为对手场所：

- 在 Hyperliquid 做空 BTC 永续；
- 在 Binance USD-M 做多 BTCUSDT 永续；
- 两腿固定相同 BTC 数量，全期不因价格变化重置数量；
- 两腿均使用 isolated 语义；
- 初始资本按两个场所实际存入的全部 collateral、预置缓冲和费用准备金合计；
- 1x 每腿是主价值口径，2x 只允许作为风险敏感性；
- 不在 Binance、Bybit 或其他场所之间择优，不使用其他币补样本。

本预检只问：

> 外部一手材料和官方来源是否已经足以冻结一个端到端可审计、在保守资本口径下相对现金有
> 正增量价值的独立重建问题？

答案为否。机制方向可解释，但价值门和执行合同都没有闭合。

## 机制边界

本问题与以下已有研究不同：

- 单场所正 funding carry：通常买现货、卖同场所永续，收益来源是单场所 funding；
- 负 funding 现货替代：卖出现货、买同场所永续，依赖 funding 方向翻负；
- 季度 basis carry：依赖有到期日的交割合约及 basis 收敛。

这里的收益来源是同一 BTC 在两个永续场所之间的资金费差：

```text
short Hyperliquid BTC perp
+ long Binance BTCUSDT perp
```

它没有现货腿、没有季度到期，并且在两个 funding 同为正时也可能存在，所以执行机制具有
独立性。但它仍与 Hyperliquid 单场所 carry 共用“HL 多头需求使 funding 较高”的上游经济
来源；独立执行机制不能被写成已经验证的独立 Alpha。

## 外部复现包身份

冻结审查对象是 Zenodo record `20938723`：

| 项目 | 身份 |
|---|---|
| DOI | `10.5281/zenodo.20938723` |
| 发布时间 | 2026-06-26 |
| 文件 | `projectresearch_replication_v1.0.zip` |
| 字节数 | `7,972,454` |
| Zenodo MD5 | `349a2ffd5922859338a3ba59fbcb40df` |
| 本次下载 MD5 | 与 Zenodo 一致 |
| 本次下载 SHA-256 | `3f1a7d0b693a2bae2179e4facfa39a3b09890eee52fe04e833dff6c7f1c8d46b` |

包可离线重放作者的数值输出。本次实际使用 Halpha 锁定 Python 环境重跑
`analysis/realistic_cross_venue.py`，输出与冻结文件一致。

这不等于论文—代码—原始数据版本闭环：

- Zenodo metadata 没有 version、Git commit 或逐原始响应哈希；
- 包内 README 声称 commit 记录于 deposit metadata，但实际 metadata 和包内都没有 40 位 commit；
- 包内链接的 GitHub 仓库在本次访问时返回 404；
- SSRN 11 页稿在 2026-07-17 发布，晚于 Zenodo 包，稿件没有绑定 ZIP 哈希；
- 文件只保存加工后的 CSV，缺少每次 API 请求、抓取时间、原始响应和修订记录。

所以本预检只能审计 Zenodo v1 的作者实现，不能证明它是 SSRN 稿的唯一生成版本。

## 作者 BTC 结果应如何读取

### 描述性 funding 差

作者在 BTC 上报告：

| 对照 | funding spread APR | HL 较高占比 | HAC t |
|---|---:|---:|---:|
| HL − Binance | 7.15% | 约 80% 的日 | 8.2 |
| HL − Bybit | 6.75% | 未单独报告在主表 | 约 8 |

这说明样本中资金费率差的均值不是很小的随机波动。它没有自动成为收益，因为真实 funding
payment 还取决于每个结算时点的头寸数量与该场所规定的 oracle/mark/notional。

### 被误写为交易结果的数值

作者 `realistic_cross_venue.py` 对 BTC 报告：

| 指标 | 作者输出 |
|---|---:|
| funding spread APR | 7.15% |
| “NET APR” | 7.13% |
| “NET Sharpe” | 8.87 |
| “NET maxDD” | -1.89% |

这里的 `NET` 只等于日 funding rate 差加上两个不同定义的 premium 比率日差，没有把手续费
写入主表。ETH 与 BTC 的数组又被 `concatenate` 后当作一个更长的时间序列计算资本与费用，
不是同时持有的等权组合。

作者另称 2023、2024、2025、2026 的 spread 为 5.8%、14.7%、4.6%、2.0%。这些是四资产
等权 HL–Binance funding-rate 差，不是 BTC 单资产；不能用来宣传 BTC 策略的逐年收益。

## “真实账本”为何不成立

### 1. premium 比率不是两腿价格 P&L

Binance 版本计算：

```text
basis = daily_mean(HL funding premium)
      - daily_mean(Binance premium-index kline close)
basis_pnl = -diff(basis)
net = daily funding-rate spread + basis_pnl
```

HL premium 是 funding 公式中的 impact-price/oracle 比率；Binance premium-index kline 也不是
策略的实际成交或持仓 mark。两者的 oracle、采样方法和交易时间不同。静态等 BTC 数量的真实
价格 P&L 应使用两腿同步价格：

```text
price_pnl_t =
    q × [(P_binance,t - P_binance,t-1)
       - (P_hl,t      - P_hl,t-1)]
```

资金费也必须逐事件按各场所的实际公式记账。Hyperliquid 官方公式是：

```text
funding_payment =
    position_size × oracle_price × funding_rate
```

作者使用归一化的 constant notional rate，等价于忽略价格变化，或隐含免费持续调整数量。
固定同币数量和固定名义数量不能同时成立。

### 2. 清算测试每天免费重置

作者用 Binance spot 的 `daily high / daily open - 1 > 1 / leverage` 判断 HL short 是否清算。
它没有：

- 检查 Binance long 在累计下跌路径上的清算；
- 使用两个场所各自的 mark、维护保证金档位和账户权益；
- 累积跨日价格趋势、资金费和手续费；
- 处理 ADL、部分清算、账户模式或 collateral 差异；
- 计入补保证金所需预置资本或跨场所调拨。

每天重新从 open 判断，相当于每天免费重置保证金。连续多日累计上涨或下跌可以触发真实清算，
即使任何单日都没有越过 `1/L`。

### 3. 资本分母遗漏必要缓冲

作者固定：

```text
capital = 2 × notional / leg_leverage
```

没有包括：

- 两边的维护保证金与操作缓冲；
- Hyperliquid USDC collateral 与 Binance USDT collateral 的转换和脱锚差异；
- 未实现亏损时无法跨场所净额抵消的预置资金；
- 手续费、滑点、部分成交和资金划转准备；
- 提现、桥、API、场所或稳定币不可用的机会成本。

跨场所 P&L 经济上对冲，不代表保证金可以跨场所实时净额。

### 4. 费用没有进入 headline

主表的 `NET` 不扣手续费。费用只在后面的静态/每周翻转敏感性表中另减一个固定 bp 假设。
该假设没有账户费率、maker/taker、订单规模和滑点来源；静态费用又因 ETH 与 BTC 首尾拼接而
低估年化频率。当前 Hyperliquid 基础 perp taker 费本身为 4.5bp；精确 Binance 用户费率还依赖
账户层级。四次 taker（两腿开、两腿平）、资金转换和再抵押均应由真实成交与账户记录确认。

### 5. “walk-forward”与多重检验不对应主张

跨场所脚本把已经选定的收益序列切成五段，并统计正 Sharpe 段数；没有训练、滚动锁定和真正
未见期。包内 `program.md` 针对 ETH 单场所 carry，且明确写“champion is selected on the
holdout score”；它不是跨场所问题的事前注册。

跨场所脚本没有计算 DSR。包内 DSR 和 factor alpha 属于其他单场所/多资产分析，不能移植到
BTC HL–Binance 策略。venue、资产、静态/动态、7 日符号、杠杆与多种输出都已在同一历史上
暴露。

## 资本与现金机会成本门

作者 BTC `7.13%` 是每一份腿名义的归一化收益。若每腿 1x 且两边各实存一份名义资本：

```text
author-implied capital return
= 7.13% / 2
= 3.565% per year
```

包内同期 3 个月美国国库券均值为 4.71%。所以即使完全接受作者最有利的收益，1x 主口径仍为：

```text
3.565% - 4.71% = -1.145% per year
```

真实费用、场所风险和稳定币风险只会使差值更差。

按作者同一错误账本拆分 BTC 年份，得到的只是上界诊断：

| 年份 | 每腿 2x 的作者口径资本收益 | 同期 3m T-bill | 毛超额 |
|---|---:|---:|---:|
| 2023 | 5.31% | 5.49% | -0.19% |
| 2024 | 12.13% | 5.18% | +6.95% |
| 2025 | 5.57% | 4.21% | +1.36% |
| 2026 至 06-17 | 2.18% | 3.70% | -1.52% |

每腿 3x 时，2026 同口径也只有约 3.27%，仍低于 3.70%。这说明价值高度集中在 2024，
不能把全样本平均或统计显著性解释为当前稳定超额。

为了只在高 spread 状态交易而新增滚动窗口、阈值或退出条件，会形成不同的预测/择时问题。
作者没有事前冻结这种规则，本预检也不在打开结果后扫描参数。

## 来源可触达率

| 必要证据 | 当前可触达 | 结论 |
|---|---:|---|
| Zenodo v1 ZIP 身份与离线输出 | 1/1 | 可复核作者实现 |
| BTC HL funding rate/premium 行 | 26,603/26,603 | 有加工 CSV，但无逐响应哈希 |
| 同一 HL CSV 中非空 `price` | 5,000/26,603，18.8% | 仅 2025-11-20 后；全样本实际 price/notional 不闭合 |
| BTC Binance funding 日 | 1,134 日 | 有加工 CSV；不是账户 payment |
| BTC Binance premium 日 | 约全样本 | 不是实际持仓 mark/fill |
| 两腿逐 funding-event 同步 mark/oracle | 0 个已证明完整序列 | 核心账本不可重放 |
| 两腿逐笔真实成交、费用和账户保证金 | 0 | 公共市场数据无法替代 |
| 真正发布后未见期 | 0 | 论文和代码均在 2026 样本结束后发布 |
| 1x 主资本口径超过现金 | 0/1 | 作者有利上界已经失败 |
| 2026 每腿 2x 或 3x 超过现金 | 0/2 | 作者有利上界仍失败 |

Hyperliquid 官方历史归档提供 requester-pays S3 入口，并提示月目录可能缺失。它可能帮助未来重建
asset context，但不会自动提供具体账户的成交、保证金、费用或场所失效结果。继续下载海量归档前，
价值门已经失败，因此当前不建立数据 checkpoint。

## 决策边界

本轮明确不做：

- 不复用或修改作者 `realistic_cross_venue.py` 作为 Halpha 回测；
- 不打开 Halpha 已有行情或账户数据；
- 不创建 source manifest、pre-result lock、checkpoint 或 `study.py`；
- 不扫描 venue、资产、杠杆、窗口、阈值或动态规则；
- 不因 2024 的高 spread 选择一段有利时期；
- 不创建 Demo 计划，不修改产品，不触碰真实账户、资金或订单。

产品影响：`NONE`。

## 重新开启的最低条件

未来只有同时满足以下条件，才值得另开一个新研究，不能在本目录原地改写结论：

1. 先验、唯一地冻结 BTC + Binance、固定同币数量、交易时点、isolated 账户和失败语义；
2. 官方历史能恢复两腿逐 funding-event 的 rate、时间、实际 mark/oracle/notional，并能点时对齐；
3. 以真实 maker/taker fill、滑点、USDC/USDT 转换、资金调拨、费用和全部预置缓冲建立双腿账本；
4. 1x 每腿的保守净资本收益下界高于当期现金基准并覆盖额外场所/冻结资本风险溢价；
5. 不依赖 2–3x 以上杠杆、动态参数搜索、多资产池或事后 venue 选择才能通过价值门；
6. 从规则冻结后的真正未见期开始保存证据，并把场所不可用、ADL、桥/提现与稳定币压力纳入失败门。

若未来只想研究“高 funding-spread 状态是否可预测”，那是新的预测问题，必须在未看新结果前冻结
唯一方向、窗口、阈值、基准与成本，不能由本包的 2024 高点反推。
