# Sources

访问截止：2026-07-24。这里只记录本次来源预检实际使用的论文、官方方法/接口文档和仓库内说明层文件。没有把搜索摘要、二手媒体或本地市场结果当作关键规则来源。

## BIS 原始来源与版本身份

| 来源 | 已确认事实 | 适用边界 |
|---|---|---|
| [BIS Working Paper No. 1087 页面](https://www.bis.org/publ/work1087.htm) | 标题为 *Crypto carry*，作者为 Maik Schmeling、Andreas Schrimpf、Karamfil Todorov；初次公开日期为 2023-04-04；当前标注 “April 2023, revised October 2025”。网页摘要仍声称高 carry 可预测之后的价格崩跌。 | 动态落地页证明出版身份和当前修订状态；摘要不能替代当前 PDF 的方法结构。页面未提供可复算数据、代码或交易规则附件。 |
| [2023-04-05 保存的 BIS 官方原版 PDF](https://web.archive.org/web/20230405133435id_/https://www.bis.org/publ/work1087.pdf) | Internet Archive 保存的是原官方 URL `https://www.bis.org/publ/work1087.pdf` 的初版字节。54 页，文件大小 574,892 bytes，SHA-256 `CD7D395E06A2EDC3AC1DA196F15603A44ED487ED8723B16E2CF1094FADD20639`。封面为 April 2023；正文包含独立的 “Crypto carry and crash risk” 小节、对应回归式和 crash 表。 | 保存服务只用于找回已被当前 PDF 覆盖的官方原版；方法解释以 PDF 本身为准。未下载或读取任何论文数据附件，因为页面没有提供。 |
| [当前 BIS 官方 PDF：2025-10 修订版](https://www.bis.org/publ/work1087.pdf) | 51 页，文件大小 643,650 bytes，SHA-256 `232962B7A2452E4C80CE3337DEF74FBD3AE7BB12C5605B9A8E64E84A2EA6F162`。封面标注 April 2023, revised October 2025；内页标注 “This version: October 1, 2025”。独立 crash-risk 小节、原 crash 回归式和原表已删除。 | 当前版本仍讨论 carry 的资产定价/市场机制，但没有把原 crash 规格保留为冻结后的扩样本复核，也没有 long/cash 交易规则。 |

两份 PDF 仅临时保存于仓库外的系统临时目录用于页码、版本、文本和视觉核验；没有写入研究目录。BIS PDF 的版权声明允许在注明来源时作简短摘录，但不是数据或代码的开放许可。本文档只保留必要公式和方法性转述。

## 2023 原版的方法合同

以下均来自 2023 原版正文或表注，未使用回归系数、显著性统计、历史 basis 水平、价格路径或收益数值：

1. **样本与数据源**：日频 BTC/ETH 样本自 2019-03 至 2022-01；CME 覆盖从 2020-08 开始。数据提供方为 Skew。
2. **变量与单位**：论文使用已经年化的 basis 数据，并形成 1 个月与 3 个月恒定期限期货价格/basis。覆盖 venue 包括 Binance、OKEx、FTX、Huobi、BitMEX、Deribit 与 CME。
3. **期货定价关系**：正文以 `F_t = S_t exp[(r_t + u_t - y_t)(T-t)]` 组织 risk-free rate、holding/storage cost 与 convenience yield。
4. **carry 分解**：原版把 `F_{t,T}-S_t` 分解为到期前期货价格变化与现货价格变化；相应方程是解释/预测回归，不是交易指令。
5. **crash 规格**：原版独立小节用一月期 BTC basis 预测之后的收益或偏度类指标。解释变量被标准化，结果窗口包括之后一个月与三个月；代表性 venue 为 OKEx 和 CME，而不是 Binance。
6. **未披露项**：Skew 字段 ID、供应商快照、合约 symbol、COIN-M/USD-M 口径、日内取价时间、日界线、年化日计数、滚动/插值/外推、缺失处理和 point-in-time 发布时间均未给出。
7. **模型边界**：没有二元 crash 定义、固定阈值、冻结系数文件、实时标准化窗口、估计/重估协议、信号到仓位映射或 next-bar 执行规则。
8. **成本边界**：论文讨论 cash-and-carry 的摩擦，但那是现货多头/期货空头的两腿策略；没有 Binance 现货 long/cash 切换的手续费、价差、滑点、现金收益和终值验收合同。

原表的日频观测对应跨月预测窗口，窗口重叠与回归标准误处理不能自动产生样本外交易证据。即便原版的连续关系在样本内成立，也仍缺少从回归到可执行规则的唯一翻译。

## 2025 修订版的方法变化

| 核验项 | 当前修订版事实 | 对本题的影响 |
|---|---|---|
| 样本截止 | 日频样本扩展至 2024-07 | 新增时期存在，但没有以冻结的 2023 crash 规格单独报告 |
| 数据提供方 | Skew 与 CoinMetrics | 数据合同相对原版变化，不能视为原输入无缝延长 |
| carry 期限 | 仍以 1m/3m constant-maturity、annualized basis 为核心对象 | 供应商滚动/插值算法仍未披露 |
| crash 小节 | 原版独立小节删除 | 当前版本没有可直接实现的 crash 模型 |
| 原 crash 式与表 | 删除 | 无法把扩展期称为原规格的真正 OOS |
| 新的预测内容 | 正文 p24 / Table 7 以一月预测窗口考察累计买/卖清算量及隐含/实现波动；清算量按 OI 缩放，解释变量标准化 | 仍是预测回归，不是 BTC spot-return 的 long/cash 规则；标准化也不是交易阈值 |
| 网页摘要 | 仍保留旧 crash 概括 | 页面与 PDF 的粒度不同；摘要不能恢复被删方法 |

版本比较说明的是**方法合同不稳定**，不是对修订版未报告结果作反向推断。本文档没有把“删除”解释为原经验关系已被推翻，只将其视为不能据此冻结交易规则的证据。

## Binance 官方映射来源

| 来源 | 已确认事实 | 不能提供的部分 |
|---|---|---|
| [COIN-M Futures — Basis](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-coin-m-futures/api/rest-api/market-data#basis) | `GET /futures/data/basis` 接受 `pair`、`contractType`、`period`；`contractType` 枚举为 `PERPETUAL`、`CURRENT_QUARTER`、`NEXT_QUARTER`；响应字段包括 index price、futures price、basis、basis rate、annualized basis rate 与时间戳。官方明确只提供最近 30 天。 | 不提供论文样本期的完整 basis 历史，不提供精确一月/三月恒定期限合约，不披露 Skew 的合约拼接、插值、年化和快照算法。 |
| [COIN-M Futures — Exchange Information](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-coin-m-futures/api/rest-api/market-data#exchange-information) | `exchangeInfo` 给出实际 symbol、pair、contract type、delivery timestamp、onboard timestamp、状态、合约大小和资产口径。 | 当前元数据不能自动重建历史每日可用的合约集合、当时规则版本或恒定期限序列。 |
| [Binance Spot — Kline/Candlestick data](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/rest-api/market#klinecandlestick-data) | Spot kline 由 open time 唯一标识，提供 open/close time 和 OHLC；默认时区为 UTC，时区参数可改变区间解释。 | 论文没有指定应与哪一 Binance spot bar、哪个可见时点或哪一执行价格对齐；kline 也不是可执行 bid/ask。 |
| [Binance Public Data repository](https://github.com/binance/binance-public-data) | Binance 发布 spot、USD-M 与 COIN-M 的日/月原始档案和校验文件；kline 对应官方市场接口。仓库说明归档文件可能因发现问题而更新，代码仓库为 MIT 许可。 | 原始 kline 不含 Skew 恒定期限 basis；归档也不保存供应商 point-in-time 快照、全部历史规则版本、交易成本或真实订单可执行价格。 |

本轮只读了上述文档，没有调用 basis、kline、trade、depth、premium、funding 或账户端点，也没有下载 Binance 数据档案。

## Binance proxy 对构造的改变

| 可能 proxy | 与论文对象的差异 | 结论 |
|---|---|---|
| `CURRENT_QUARTER` basis | 剩余期限随日历缩短，并非恒定一月或三月 | 非等价 |
| `NEXT_QUARTER` basis | 期限通常更长且同样随日历变化 | 非等价 |
| 在两季合约间自行插值 | 权重、边界、缺失和 roll 均需研究者新增 | 新模型，不是复现 |
| Continuous Contract Kline | 连续价格序列不等于供应商恒定期限 basis | 非等价 |
| Perpetual premium/funding | 没有固定到期日，现金流时钟与交割合约不同 | 非等价 |
| Binance `annualizedBasisRate` | 字段名相近，但合同类型、历史覆盖与供应商算法不同 | 不能证明等价 |

## 仓库内去重来源

本轮只读取以下研究的 `README.md`、`sources.md` 或 `result.md` 说明层；没有读取其代码、checkpoint、manifest、缓存、行情或数值结果：

| 现有研究 | 已使用的边界信息 | 与本题的关系 |
|---|---|---|
| [`btcusdt-quarterly-basis-cash-carry`](../btcusdt-quarterly-basis-cash-carry/README.md) | 季度正基差、现货多头/交割合约空头的 fully-funded carry；现有结论为证据不足。 | 同属交割合约 basis，但经济动作不是 long/cash crash filter。 |
| [`btc-quarterly-backwardation-spot-futures-substitution-source-preflight`](../btc-quarterly-backwardation-spot-futures-substitution-source-preflight/README.md) | 季度负基差下的 spot-to-delivery substitution；来源预检为 NO_GO。 | 共享 fixed-maturity/venue/到期映射问题，但方向、现金流和终点不同。 |
| [`btc-negative-funding-spot-perp-substitution-overlay`](../btc-negative-funding-spot-perp-substitution-overlay/README.md) | perpetual funding 驱动的现货—永续替代；现有结论未支持可移植结果。 | 与固定到期 carry 的时钟不同，但属于相近衍生品—现货信号家族。 |
| [`btcusdt-next-funding-carry`](../../../legacy/2026/btcusdt-next-funding-carry/README.md) | 下一 funding 单腿研究；现有结论不支持候选。 | 不是一月/三月恒定期限 basis，不能作独立复现。 |
| [`binance-positive-funding-cash-carry`](../../../legacy/2026/binance-positive-funding-cash-carry/README.md) | 现货/永续市场中性 carry；现有结论为证据不足。 | 动作和输入均不同；不能用于挑选本题 long/cash 门槛。 |
| [`multi-asset-funding-sign-hysteresis-carry`](../../../legacy/2026/multi-asset-funding-sign-hysteresis-carry/README.md) | 多资产 funding-sign/hysteresis carry；现有结论为证据不足。 | 不提供 BIS fixed-maturity crash 规则的独立确认。 |

去重结论：仓库内没有同名同规格的 “BIS fixed-maturity carry → Binance BTC spot long/cash” 研究，但多个研究共享 basis/funding、资本分割和衍生品替代机制。因此本题不是已有研究的重复运行，也不能把这些相近失败当作独立样本或通过调参来“救回”。

## 来源可达性与复现缺口

| 必需对象 | 可达性 | 当前状态 |
|---|---:|---|
| 2023 官方原版 PDF | 可达 | 通过保存的官方原始 URL 字节与哈希锁定 |
| 2025 当前修订版 PDF | 可达 | 官方 URL 与哈希锁定 |
| 两版样本范围、venue、期限和回归目标 | 可达 | 可作方法审计 |
| 原 crash 回归的唯一交易门槛 | 不存在 | 不是“未找到”，而是来源未定义 |
| frozen coefficient / scaler / re-estimation manifest | 不存在 | 无实时模型合同 |
| Skew 原始字段、快照与 constant-maturity 算法 | 不可达 | 无法等价复算 |
| 论文样本期完整 Binance basis API 历史 | 不可达 | 官方端点仅最近 30 天 |
| Binance 原始 spot/futures kline 档案 | 原则可达 | 本轮未下载；即使下载也不能单独恢复 Skew 构造 |
| next-executable signal timestamp | 不存在 | 日频观测不等于可交易发布时间 |
| long/cash 成本与状态机 | 不存在 | 需要另行设计，超出“原规则翻译” |
| frozen-rule true OOS | 不存在 | 2025 扩样本同时改版并删除原规格 |

## 本轮明确未读取或未运行

- 未调用或下载任何 BTC spot、futures、basis、funding、premium、trade、depth、order book、delivery 或 account 数据。
- 未读取仓库内已有研究的行情、回测表、checkpoint、缓存、manifest、代码或证据目录。
- 未计算历史信号、触发率、收益、回撤、显著性或成本后表现。
- 未搜索、扫描或拟合任何阈值；未把论文回归系数转换为仓位。
- 未创建代码、数据、checkpoint、图表或回测产物。
- 未接触 Demo/live、账户、资金、订单或交易所状态。
