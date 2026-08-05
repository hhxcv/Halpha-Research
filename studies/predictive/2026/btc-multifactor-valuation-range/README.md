# BTC 多因素估值区间预测

## 研究问题与用途

本研究回答一个 `PREDICTIVE` 问题：

> 在每个完整月末，使用按发布时间保守滞后的、当前版本 BTC 链上估值、价格状态、网络安全和市场化宏观历史，能否在 chronological sequential replay 中比简单历史基准更准确、校准更好地预测未来 6、12、18 个月可能触及的最低价与最高价分位区间？

结果的预期用途是判断“按现价距动态区间的位置调整 BTC 风险暴露”是否值得另立策略候选研究。它不直接回答仓位、交易成本后盈利或是否能超过 buy-and-hold，也不授权 Demo、产品策略或资金行动。

开题产品基准为 Git `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`；L4 当前正式策略为 `ONE_SHOT_DONCHIAN_ATR_BREAKOUT 1.0.1`、参数 schema `1.3.0`。本问题不修改、替代或评估该产品策略，研究效果为 `NONE_UNTIL_OWNER_SELECTS_RESULT`。

这里的“估值区间”是由当前价格乘以未来路径极值收益分位数得到的**估值信息辅助的可触达区间**，不是内在价值、保证触达的牛顶熊底，也不描述先触及低位还是先触及高位。

## 为什么需要新问题

Halpha 已有工作已经检查过固定 MVRV 顶部、MVRV 与简单趋势组合、以及若干 BTC 趋势覆盖：固定顶部阈值跨周期失效，简单覆盖在不同牛市和压力成本下表现不稳定。继续扫描 MVRV 阈值、均线或所谓减半周期价格曲线只会重复相邻尝试。

本研究保留仍未回答的差异：先独立检验“多源信息是否改善概率价格区间”，再决定是否研究仓位映射。这样不会用历史交易收益反向调节估值带。

## 目标定义

月末起点为 `t`，期限 `H ∈ {6, 12, 18}` 个日历月，Coin Metrics `PriceUSD` 为 `P`。为确保区间包含当前价格：

```text
L(t,H) = min(0, min[t < d <= t+H] log(P(d) / P(t)))
U(t,H) = max(0, max[t < d <= t+H] log(P(d) / P(t)))
```

预测分位数固定为 `q ∈ {0.10, 0.25, 0.50, 0.75, 0.90}`。价格输出为：

```text
low_price(q,H)  = P(t) * exp(Qq(L(t,H)))
high_price(q,H) = P(t) * exp(Qq(U(t,H)))
```

- `P25/P75` 组成 50% 边际区间；`P10/P90` 组成 80% 边际区间。
- 最低价和最高价是两个边际分布，不是联合路径模拟。
- BTC 的完整独立大周期太少，不估计 P05/P95，不报告“最大可能底部/顶部”。

## 数据范围与时间语义

固定研究 cutoff 为 `2026-07-21`，UTC 日频，月末决策。外部大文件写入 Git 外：

```text
${HALPHA_RESEARCH_DATA_ROOT}/
  btc-multifactor-valuation-range/2026-07-23-v3/
```

历史起点只包含完整日历月末。`2026-07-21` 只是单独标记的 `cutoff_snapshot`，永不参与评分。每行保存：

```text
reference_date             = 完整日频输入所属日期
forecast_available_date    = reference_date + 1 UTC 日
target_start               = reference_date 后的第一个完整日区间
label_available_date       = label_end + 1 UTC 日
```

Coin Metrics UpperCamelCase 日频字段代表从时间戳开始的完整日区间，因此月末记录只在次日视为完成。训练行必须满足 `label_end < 新 reference_date`。原始文件都是 2026-07-23 冻结的当前版本历史；发布日期滞后只能防止直接使用未来观察，不能恢复供应商过去曾显示的旧版本，所以证据统一称 current-vintage sequential replay，不称完整 PIT 回放。

### 长历史核心

| 证据族 | 原始字段 | 预注册变换 | 经济含义与限制 |
|---|---|---|---|
| 链上估值 | `PriceUSD`, `CapMVRVCur`, `CapMrktCurUSD` | `log_mvrv`; `realized_price = PriceUSD / CapMVRVCur`; realized-price 365 日增长 | realized price 是最后链上移动成本代理，不是全体投资者成本或内在价值 |
| 价格状态 | `PriceUSD` | 365 日对数动量；90 日年化实现波动率 | 控制 BTC 自身趋势与区间尺度，不把日行数当独立周期数 |
| BTC 项目/安全 | `HashRate` | 30 日均值的 365 日对数增长 | 哈希率是估计量且会被价格反向驱动，只作状态修正，不作价格硬底 |
| 市场化宏观 | Federal Reserve Board H.15 `RIFLGFCY10_XII_N.B`、H.10 `JRXWTFB_N.B` | 90 日实际利率变化；90 日广义美元对数变化 | H.15 日度值滞后 1 日、H.10 日度值滞后 7 日后才可用；分别限制最多延续 10/14 日，且不能恢复所有历史修订 |

### 较短历史流动性卫星

`USDT + USDC` 的 Coin Metrics `CapMrktCurUSD` 合计后计算 365 日增长。该变量不向发行前回填，也不把稳定币供给解释为等待购买 BTC 的现金。开发期在 60 个成熟起点门槛下只有 6m/12m/18m 分别 10/3/0 个可评分起点，因此 `S1` 不参与开发选择或门槛；只有核心模型通过且 later era 被启封后，才在与冻结核心完全相同的近期起点上做描述性配对敏感性分析。

### 不进入首轮监督模型

- NFCI、M2、央行资产负债表和 BIS 全球流动性：存在发布日期、修订、频率或概念混用问题；只有获得可重建历史版本后才可预注册扩展。
- ETF 流、期权曲面、basis、funding、open interest：历史太短，保留为 2024 年后前向观察或外部交叉校准。
- 政策：只允许将可核查的 `first_public_time` 与 `effective_time` 分开的客观制度状态用于后续卫星层；首轮不人工标注利多/利空。
- 交易所地址流、活动地址和调整后转账量：标签/启发式回填与价格内生性较强，不进入首轮核心。

## 预注册特征组

首轮最多八个经济量，不再逐项追加：

```text
V (估值):
  log_mvrv
  realized_price_growth_365d

S (BTC 状态):
  price_momentum_365d
  realized_volatility_90d

N (网络):
  hashrate_growth_365d

M (宏观市场):
  real_yield_change_90d
  broad_usd_change_90d

L (近期卫星):
  stablecoin_cap_growth_365d
```

所有标准化只在每个训练折内拟合。线性模型使用训练折中位数/IQR 的 `RobustScaler`；不使用全样本 winsorize、全样本标准化或平滑牛熊标签。

实现复用现有研究环境的 pandas、NumPy 与 scikit-learn `QuantileRegressor` / `GradientBoostingRegressor`；没有交易动作，因此不为了形式使用 VectorBT Portfolio，也不自研统计框架或新增依赖。

## 最小模型族与搜索预算

| ID | 模型 | 固定作用 |
|---|---|---|
| `M0_EMPIRICAL` | 已成熟标签的扩展窗口经验分位数 | 主要朴素基准 |
| `B_VOL_SCALED` | 以起点 90 日波动率缩放的扩展经验分位数 | 检查改善是否仅来自波动状态 |
| `B_REALIZED_ANCHOR` | current realized price × 历史未来极值估值倍数分位数 | 检查 MVRV 均值回归这一最简单估值表达 |
| `M1_LINEAR_V` | 仅 V 特征的 L1 线性分位数回归 | 估值块增量 |
| `M1_LINEAR_CORE` | V+S+N+M 的 L1 线性分位数回归 | 主要可解释模型 |
| `M2_GBR_CORE` | V+S+N+M 的浅层梯度提升分位数回归 | 唯一非线性挑战者 |
| `M3_EQUAL_ENSEMBLE` | M0、选定 M1_CORE、选定 M2 的同分位数等权平均 | 预注册主要候选；不学习权重 |
| `S1_LINEAR_LIQUIDITY` | CORE+L 的线性模型 | 只在共同近期样本做卫星消融，不参与长历史主门 |

三个基准在结果前固定为：

- `M0_EMPIRICAL`：成熟训练目标的线性插值经验分位数（NumPy `method="linear"`）。
- `B_VOL_SCALED`：先以训练起点的 `realized_volatility_90d * sqrt(H/12)` 标准化目标，取经验分位数后乘回当前相同尺度。
- `B_REALIZED_ANCHOR`：对训练样本的 `log(future_extreme_price / origin_realized_price)` 取经验分位数，再加上当前 `log(realized_price / origin_price)`。

主门中所有模型（包括基准）对每个期限使用相同的 core-feature-complete 训练和评分起点，并都遵守 60 个成熟训练起点门槛，避免用不同覆盖期比较分数。

搜索在查看结果前固定：

- `QuantileRegressor` 的全局 `alpha ∈ {0.0, 0.01, 0.05}`；在开发期用唯一主指标选一个 alpha，所有期限、目标和分位数共用。
- `GradientBoostingRegressor(loss="quantile")` 只比较深度 1 与深度 2；共同参数为 `n_estimators=60`、`learning_rate=0.03`、`min_samples_leaf=12`、`subsample=1.0`、`random_state=1729`。开发期选一个深度后冻结。
- `M1_LINEAR_CORE` 单独按开发 pooled WIS 选择 alpha；`M2_GBR_CORE` 单独选择深度。若差异在 `1e-12` 内并列，线性选更大 alpha，GBR 选深度 1。`M1_LINEAR_V` 复用核心 alpha，不参与选择。
- 不为不同期限、上下方向或分位数分别选模型。
- 原始与处理后输出都保存。先记录原始分位数交叉和支持集违规，再将五个分位数升序排列，最后统一投影为 `low=min(pred,0)`、`high=max(pred,0)`；主门只评分该固定处理后的输出。`M3` 先平均 M0、选定 M1_CORE 与选定 M2 的同分位数原始预测，再统一处理一次。期限嵌套只报告违规，不修复。
- 首轮不增加 HMM、EVT、深度学习、Bayesian MCMC、动态模型切换、学习型 ensemble 权重或额外特征。

开发搜索共 5 个超参数变体（3 个线性 alpha、2 个 GBR 深度）；基准、固定组合和消融不是未披露的人工尝试。

## Walk-forward 与泄漏控制

- 每月产生一次预测；最少需要 60 个已经成熟、特征完整的训练起点。
- 对预测起点 `t`，训练行必须满足 `label_end < t`。因此近 6/12/18 个月尚未完整实现的标签不能进入对应模型。
- 特征只使用预测时间前已发布的数据；Coin Metrics 与 Federal Reserve Board H.15 按次日可用，H.10 按 7 日后可用。较长滞后故意偏向不偷看。
- 开发结果截止 `2021-12-31`。2022 年以后是事前固定的 later-era evaluation；但 BTC 历史在项目内已被多轮查看，因此它只能称为固定规则的 sequential replay，不能称为 untouched confirmation。
- 月度重叠标签的损失不按独立样本解释。按每个 H 报告至少有 3 个观察的全部 `(calendar_year*12 + month) mod H` 非重叠相位；主门 bootstrap 固定使用 18 月非循环连续块，有放回抽取并截断到原样本长度，seed 1729，重复 5000 次。
- 当前 cutoff 后尚未实现的区间只生成 prospective forecast，不参与评分。

## 评价指标

主指标是有限分位数的 Weighted Interval Score（WIS）。对 50% 与 80% 中心区间及中位数：

```text
IS_alpha = (upper-lower)
           + 2/alpha * (lower-y) * I(y<lower)
           + 2/alpha * (y-upper) * I(y>upper)

WIS = [0.5*abs(y-median) + Σ(alpha/2 * IS_alpha)] / 2.5
```

每个 `方向 × 期限` 先相对 M0 计算 skill，再对六个单元等权汇总：

```text
skill = 1 - mean(WIS_candidate) / mean(WIS_M0)
pooled_skill = mean(skill across {low, high} × {6m, 12m, 18m})
```

同时报告：各分位数 pinball loss、50%/80% 边际覆盖率与宽度、联合路径包络覆盖率、原始分位数交叉率、期限嵌套违规、按时间段和非重叠相位的结果、moving-block bootstrap 概率。

## 开发门与停止条件

`M3_EQUAL_ENSEMBLE` 只有同时满足以下条件，才允许进入 later-era evaluation 和另立仓位映射问题：

1. pooled WIS skill 相对 M0 至少 `+5%`；
2. low 与 high 两个方向的 pooled skill 都大于 0；
3. 任一 `方向 × 期限` 不得比 M0 恶化超过 `5%`；
4. 50% 与 80% 区间的平均绝对覆盖偏差分别不超过 10 个百分点；
5. 长度按期限设置的 block bootstrap 中 `P(pooled_skill > 0) >= 80%`；
6. `2017–2019` 与 `2020–2021` 两个预先固定开发阶段都取得正 pooled skill；
7. 从已生成的 walk-forward 评分起点中删除任一完整日历年、但不重新训练后，pooled skill 不得低于 `-5%`；
8. 改善不能只来自一个期限、一个方向、一个分位数或一次顶部/底部事件；所有尝试必须保留。

若开发门失败，不添加新变量或模型寻找赢家；仍以已经冻结的选择恰好运行一次 2022+ `confirmation-of-rejection`。原因在结果前固定：现货 ETF 与宏观联系增强后的制度期对当前问题具有决策价值。该检查只能诊断阶段异质性或强化拒绝，不能挽救开发门、授权策略研究或触发新搜索。

结论映射也在结果前固定：开发门失败即 `DOES_NOT_SUPPORT`，不因后期诊断变好而救活；开发通过但尚未运行 later 为 `INSUFFICIENT_EVIDENCE`；开发通过而 later 失败为 `DOES_NOT_SUPPORT`；两道门都通过才是 `SUPPORTS_WITHIN_SCOPE`。

若开发门通过，later-era evaluation 仍须满足 pooled skill > 0、上下方向都不为负、最差方向×期限 skill 不低于 -5%、平均覆盖偏差不超过 10 个百分点、删除任一评分年度后 skill 不低于 -5%；否则结论不得升级。只有开发门与 later-era 门都通过，才生成 cutoff snapshot 的 prospective 价格区间；失败模型不发布貌似精确的当前区间。

## 研究阶段

1. **资料与可得性审计**：冻结来源、许可、覆盖、发布日期和历史修订风险。
2. **数据管线**：下载 Git 外原始响应，保存请求、获取时间、SHA-256、字段范围与缺失。
3. **开发 replay**：执行预注册模型与 5 个变体，保存全部预测和评分。
4. **开发门**：决定停止、启封 later-era rejection check，或冻结后评价。
5. **稳健性**：非重叠相位、block bootstrap、时间段、去年度和近期流动性卫星消融。
6. **当前区间**：仅在模型冻结后生成 cutoff 时点的 prospective 6/12/18 月区间；不宣称已验证。
7. **下一问题**：只有预测门通过，才创建独立 `STRATEGY_CANDIDATE`，固定按区间距离映射仓位并加入费用、成交和 B&H 基准。

## 预期产物与重演入口

计划产物：

- `checkpoint.json`：结果前固定的问题、数据、模型、门槛与允许修复；
- `sources.md`：实际影响设计的外部研究与官方资料；
- `attempts.md`：全部尝试、失败和启封记录；
- `prepare_data.py`：Git 外下载、身份固定与月末面板；
- `study.py`：walk-forward、评分与稳健性；
- `evidence/`：小型 manifest、预测、完整候选摘要与验证结果；Git 外 `v3/raw` 是必须持久保存的证据，因为 Federal Reserve 已宣布 DDP package 入口将退役，不能假定未来相同 URL 会重建相同字节；
- `result.md`：最强支持、最强反证、结论和不能推出的结论。

研究不创建 VectorBT Portfolio，因为当前主张不含交易动作。

## 已执行状态

数据与方法身份冻结后，已执行：

```powershell
.\.venv\Scripts\python.exe `
  studies/predictive/2026/btc-multifactor-valuation-range/study.py `
  --phase all
```

随后以 `--validate-only` 再次核对 checkpoint、面板与方法哈希，且逐项复算 `run-manifest.json` 中全部结果产物的 SHA-256。两项检查均通过。

预注册结论为 `DOES_NOT_SUPPORT`：开发期 M3 相对 M0 的 equal-cell pooled WIS skill 为 `-7.65%`，开发门八项条件全部失败；2022 年后的拒绝确认回放 pooled skill 为 `-1.71%`，later gate 也失败。按停止规则，不生成当前美元价格区间、不进入仓位映射或 Demo。完整结果见 `result.md`，指标与逐点预测见 `evidence/`。
