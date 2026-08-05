bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# Result — INSUFFICIENT_EVIDENCE

## 决策

**操作结论：`NO_GO_REGRESSION_ONLY_AND_BINANCE_PROXY_NOT_EQUIVALENT`。**

截至 2026-07-24，BIS Working Paper 1087 的 2023 原版和 2025 修订版不能唯一、事前地翻译成可复现的 Binance BTC 现货 long/cash 风险过滤器。

最强支持是：2023 原版确实提出并检验了“较高固定期限 crypto carry 与之后更差的 BTC 价格结果/更强下行不对称相关”的连续预测关系。

最强反证是：

1. 原版只有回归规格，没有二元 crash 事件、唯一 high-carry 门槛或 long/cash 状态机；
2. 原 crash 表的代表 venue 是 OKEx 与 CME，不是 Binance；
3. 输入为 Skew 生成的一月恒定期限 annualized basis，但滚动、插值、日界线和 point-in-time 可见性未披露；
4. Binance 当前/次季、连续合约或永续变量都不是该输入的等价副本；
5. 2025 修订版扩展样本并改变数据合同，却删除了原 crash 小节、回归式与表，而非冻结原模型后做独立 OOS；
6. 两版均没有 Binance 现货 long/cash 的信号—执行滞后、退出/重入、费用、点差、滑点和现金状态定义。

所以不存在可被“原样实现”的候选。任何门槛、百分位、标准化窗口、模型系数、合约映射或执行时点都必须由研究者新添；这将改变问题并引入拟合。

2025 修订版新报告的一月预测回归面向累计买/卖清算量与隐含/实现波动，并将解释变量标准化；它同样没有把回归值映射为 BTC 现货 long/cash。不能把这组替代对象当作被删除 crash 规格的 OOS 延长。

## 固定主张审计

待审计主张是：

> 在 Binance 可观测的高固定期限 BTC carry 出现后，于下一可执行时点从 BTC 现货切到现金，并在风险解除时返回 BTC，能够复现 BIS 论文的 crash evidence。

该主张不能由来源成立，原因不是历史结果不利，而是句中每一个操作性成分都缺少唯一来源所有者：

| 成分 | 原始来源状态 | 判定 |
|---|---|---|
| “Binance 可观测” | 原 crash 回归代表 venue 为 OKEx/CME；论文 universe 虽含 Binance，却未给 Binance crash 规格 | `FAIL` |
| “固定期限” | 论文为供应商一月/三月恒定期限；Binance 是实际当季/次季/永续合同 | `PARTIAL` |
| “高” | 没有绝对门槛、实时分位、冻结 z-score 或二元分类器 | `FAIL` |
| “出现后” | 没有供应商发布时间、时区、修订和 point-in-time 规则 | `FAIL` |
| “下一可执行时点” | 没有 next-bar、开盘/收盘、bid/ask 或延迟定义 | `FAIL` |
| “切到现金” | 论文没有 directional long/cash 仓位映射 | `FAIL` |
| “风险解除” | 没有重入条件、持有期、冷却或冲突处理 | `FAIL` |
| “复现” | Binance proxy 会改变输入；2025 版也未做冻结规格 OOS | `FAIL` |

## 公式与单位审计

论文的 carry 机制可以被清楚地写成期货—现货关系：

```text
F_t = S_t × exp[(r_t + u_t - y_t) × (T - t)]
```

原版还用如下恒等式组织价格实现部分：

```text
F_(t,T) - S_t = [F_(t,T) - F_(T,T)] + [S_T - S_t]
```

crash evidence 的核心则仍是：

```text
future_outcome_(t+h) = alpha + beta × standardized_one_month_basis_t + error_(t+h)
```

这些式子能定义经济关系，却不能定义交易动作。至少还有以下未决自由度：

- `F_(t,T)` 是哪个 Binance 合约或如何由两份合约构造；
- `S_t` 是供应商 spot、Binance index、BTCUSDT close 还是可执行 bid/ask；
- 年化使用何种日计数与到期剩余时间；
- 标准化使用全样本还是仅历史窗口，以及何时重估；
- `future_outcome` 取收益、实现偏度还是期权隐含偏度；
- 回归预测如何变成 long/cash，退出后又如何重入。

原论文并未选择这些自由度。不能用本地最方便的数据字段补齐后仍称为“BIS 规则”。

## 固定期限、roll、interpolation 与 venue

一月恒定期限不是一个始终存在的单一 Binance symbol。实际季度合约每天缩短剩余期限；要获得恒定期限，至少要：

1. 在每个信号日确定目标期限两侧的交割合约；
2. 指定价格类型、到期时刻与剩余期限单位；
3. 指定插值空间和权重；
4. 指定临近交割的 roll 日与边界；
5. 处理缺约、停牌、异常、venue 上线和历史合同变化；
6. 冻结年化、时区、日末和缺失规则。

2023 原版和 2025 修订版都没有披露这套供应商算法。Binance 官方 basis 接口的 `CURRENT_QUARTER`/`NEXT_QUARTER` 分类也不会自动完成上述步骤，而且只保留最近 30 天。公开 kline 档案可支持另建研究者自定义序列，却不能证明该序列等于论文输入。

venue 也不能无损替换。原版 crash 回归以 OKEx/CME 报告代表结果；Binance 只是更广数据 universe 的一部分。跨 venue 的抵押品、结算、参与者、价格指数和合约结构不同。将结论运输到 Binance BTCUSDT 现货需要独立验证，不能视为同一测量。

## horizon、threshold、model 与执行

- **horizon**：原版考察之后一个月和三个月的结果，但预测窗口不等于“持有现金一个月/三个月”。论文未规定仓位持续期。
- **threshold**：原始来源没有唯一的 high-carry 数值、分位或二元事件定义。本轮不发明阈值，也不扫描候选。
- **model coefficients**：论文表中的回归估计是经验描述，不是冻结的实时模型文件；没有 scaler、训练截止、重估频率和版本哈希。
- **signal time**：日频变量没有可见时间、时区、修订或延迟合同，无法保证同日 close 可用。
- **next execution**：没有下一开盘、下一 bar、固定延迟或可执行 bid/ask 规则。
- **exit/re-entry**：没有现金退出、重新做多、迟滞、冷却或冲突信号处理。

仅凭预测系数为负或论文用词 “high” 不能导出仓位切换。

## 成本与基准

论文的 cash-and-carry 摩擦讨论服务于两腿套利，不是 directional long/cash 风险过滤。后者至少需要冻结：

- BTC 现货卖出与回补的账户级 maker/taker fee；
- bid/ask、数量深度、滑点与部分成交；
- 现金持有收益及其可取得性；
- 信号频繁翻转的双边成本；
- 税务或转账成本若适用；
- 与始终持有同一 BTC 数量的终值比较。

来源没有这些合同。本轮也没有读取账户、费率、订单簿或历史成交。即使原回归关系统计上存在，也不能据此断言成本后 long/cash 具有正增量。

## true OOS 审计

| 检查 | 事实 | 判定 |
|---|---|---|
| 2023 预先冻结二元交易规则 | 不存在 | `FAIL` |
| 独立 holdout 或 walk-forward | 未报告 | `FAIL` |
| 实时 scaler/系数只用当时可见数据 | 未定义 | `FAIL` |
| 2025 使用未改动 2023 crash 规格评估新增时期 | 没有；原规格被删除 | `FAIL` |
| Binance venue 独立运输检验 | 没有 | `FAIL` |
| 成本后 long/cash OOS | 没有 | `FAIL` |

2025 修订样本截止更晚，但“后来发表”与“真正样本外”不是同义词。只有先冻结变量、算法、系数、阈值和交易动作，再把完全未用于选择的后期数据一次性打开，才构成本题所需的 OOS。当前来源不满足。

## 与本地 carry 失败的独立性

仓库内季度 basis、perpetual funding 和现货—衍生品替代研究报告过不同形式的证据不足或失败。它们与本题：

- **不是相同交易**：多数为市场中性 carry 或衍生品替代，本题是方向性现货 long/cash；
- **也不是机制独立**：都依赖衍生品相对现货的 premium/basis/funding、资本约束或参与者分割；
- **不能作本题样本**：本轮没有读取其市场序列或数值结果；
- **不能救援规则**：不得依据其失败去反向选门槛、期限、venue、合约或方向；
- **不能作独立确认**：未来即使结果方向一致，也必须先处理共享数据与机制依赖。

因此，本地既有失败不证明 BIS crash relation 无效；但也没有提供本题缺失的唯一规则、Binance 等价输入或 true OOS。

## 硬门槛汇总

| 硬门槛 | 状态 | 理由 |
|---|---|---|
| 官方出版物、版本和样本范围可锁定 | `PASS` | 两版 PDF、官方页面和哈希均已核验 |
| 公式、单位和固定期限输入唯一可复算 | `PARTIAL` | 年化与期限可知，供应商构造不可知 |
| venue 与 Binance 官方数据等价映射 | `FAIL` | 原规格非 Binance；官方 proxy 改变构造 |
| 唯一 threshold/model-to-position | `FAIL` | 只有连续回归，无二元规则 |
| signal-to-next-execution 无前视 | `FAIL` | 发布时间、日界线和执行滞后未定义 |
| long/cash 成本与终值基准 | `FAIL` | 论文未给该交易合同 |
| frozen-rule true OOS | `FAIL` | 修订版删除原规格，未冻结复核 |
| 与本地 carry 失败独立 | `FAIL` | 动作不同但机制/信号家族相关，且无独立样本 |

**最终门槛：1 项通过，1 项部分通过，6 项失败。结论固定为 NO_GO。**

## 结论可被什么新证据改变

只有出现以下来源级变化，才值得重新做来源预检：

1. 作者或数据提供方公开带版本的 1m/3m constant-maturity 构造、逐字段映射、roll/interpolation、日界线和 point-in-time 快照；
2. 作者公开预先冻结的 crash 定义、模型参数、实时标准化、阈值、long/cash 状态机和 next-execution 协议；
3. 在完全未用于建模的后期样本上，按未改动规格报告 Binance venue 或经证明等价的输入；
4. 同时提供 Binance spot long/cash 的可审计成本、现金状态和终值基准。

“找到一个看起来合理的门槛”“当前季度合约大致接近一个月”“自行插值后相关性类似”或“另一个 funding 研究也失败/成功”都不能改变本次结论；它们属于新的可证伪研究，必须另行预注册。

## 边界异常留痕

本轮发生两项工具层自动暴露，均已停止、排除且未用于结论：

1. 本地去重时，一个 `rg` 范围误包含 `*.json`；数字串 `1087` 命中无关的 semivol 历史结果文件，终端打印了若干无语义数值行。没有打开该结果文件，没有读取 carry、basis 或 BTC 价格序列，也没有引用任何数值。随后扫描被收紧为说明文档与文件名，并排除 results/checkpoint/evidence。
2. 打开 BIS 官方 PDF 时，网页工具自动返回了全文索引片段，其中夹带论文表格的历史统计数值。没有请求或下载市场序列，没有据此计算或判断；本文档没有保留或复述这些数值，只使用方法页、版本页和官方元数据。

因此“零市场历史读取”的理想边界受到上述两次被动终端/索引暴露影响，不能虚报为绝对零可见；但实际研究动作仍为零市场数据下载、零市场回测、零结果计算，且暴露内容全部被隔离在推理与产物之外。

## 本轮产物与运行记录

新增文件仅为：

- `README.md`
- `sources.md`
- `result.md`

运行记录：

- 论文原版与修订版只在仓库外系统临时目录做哈希、页数、文本和页面视觉核验；
- 没有 BTC 行情、basis、funding 或回测数据文件；
- 没有代码、checkpoint、缓存、manifest、图表或计算结果；
- 没有 Demo/live、账户、订单、资金或交易所变更；
- 没有修改当前 L4 事实或产品策略；
- 没有 stage、commit 或 push。
