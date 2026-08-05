# 来源与可重演性审查

访问截止：`2026-07-24`。本目录没有取得或计算 BTC 市场收益。

## 合法取得的原始论文

### 动态配置论文

- Dmitry Parfenovich，*From Signal to Strategy: Dynamic Bitcoin Allocation Using the
  Media Pressure Index (BMPI)*，SSRN 6652421，posted 2026-04-26：
  <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6652421>
- DOI：<https://doi.org/10.2139/ssrn.6652421>
- 官方 SSRN PDF 共 12 页；通过 SSRN 页面生成的官方限时下载链接合法取得，临时访问副本
  SHA-256：
  `691EC2554A4950C34A41888830CA81DF6A356E282E1D444B290B6DF50F1C2A78`。
- 已用 `pypdf 6.8.0` 提取文字，并用 Poppler 渲染第 4 页和第 11 页核对 cascade 描述与参数表。
  PDF 和 PNG 仅在忽略的 `tmp/pdfs/` 作为本次访问缓存，不属于 Git 研究产物。

论文可核查到：

- BMPI_MA3 与 `ΔBMPI_3 = BMPI_MA3(t) - BMPI_MA3(t-3)`；
- expanding-window normalization 从 2018-01 开始，声称每个 t 只用 t-1 前信息；
- V9 附录公开 max exposure `1.10`、strong-bull max `1.35`、annual vol target `0.50`、
  bear/neutral scale `0.10/0.45`、DD soft/hard `0.10/0.18` 及 `×0.70/×0.40`、bear-risk
  multiplier `0.45`、time stop `12` 日、ΔBMPI buy/block `-0.20/+0.80`；
- 一期执行延迟，但未定义“一期”的 UTC 截止和 BTC 24/7 市场中的成交时点；
- 训练期写为 2015-10–2022-12，测试期写为 2022-12–2026-01，月份边界本身重叠且没有精确日；
- 主表明确 transaction costs excluded，另有 `2×/3×` 成本压力但没有基础成本。

论文没有公开 dual moving-average 窗口、趋势/strong-bull 公式、relative news positioning、
volatility lookback、所有级联目标仓位、rapid decline、trailing/return exit 或缺失输入规则。

### BMPI 信号论文

- Dmitry Parfenovich，*Media Pressure and Abnormal Returns in Cryptocurrency Markets:
  Evidence from Global News Data (GDELT) and the Bitcoin Media Pressure Index (BMPI)*，
  SSRN 6542901，posted 2026-04-20，date written 2026-04-07：
  <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6542901>
- DOI：<https://doi.org/10.2139/ssrn.6542901>
- 官方 SSRN PDF 共 13 页；临时访问副本 SHA-256：
  `513C495B1E948E551994B5036210132A860C725ED77E1B9105F1A2FDE09F1E49`。
- 已渲染第 3 页核对公式和校准表。

论文定义：

`BMPI = sigmoid(0.60*z_mentions + 0.40*z_tone)`，
`z_tone = (tone - mu_tone) / sd_tone`，balanced full-sample 参数为
`173.3 / 256.4 / -0.721 / 1.161`。论文明确说 60/40 是依据相对信号强度和跨 specification
稳健性“empirically calibrated”，且 z-score 参数来自 2015–2026 全样本。

论文把 2022-01 起 1,492 日称为 holdout，但 BMPI 的权重、preset、full-sample calibration 及
峰值/窗口选择已使用同一完整时期，不能把它当作方法选择之外的 untouched evidence。其
Data and Code Availability 指向 GitHub、Zenodo `10.5281/zenodo.19440767` 和网页计算器；公开
GitHub 实际内容见下节。

## 作者公开代码

### `bmpi-index`

- 仓库：<https://github.com/ParfenovichDmitry/bmpi-index>
- 本次审查 HEAD：`3465f3d2097b4f2c71f800c476cc55d26e6c8832`，2026-04-06。
- release `v1.0` 指向：
  `34ef7dce362858aad8ac3166933ffd8124107419`，2026-04-06。
- 仓库只有 4 个 commit，最后提交早于策略论文 20 日；没有 2026-04-26 V9/SHARPE_MODE
  commit、tag、配置、策略结果或逐日仓位。
- 公开 `step17_trading_strategy.py` 在合并后的完整样本上计算 BMPI 70% 分位，并比较
  long/short、long/flat、cash-on-high 三个简单规则；没有 cascade、V9、vol target、DD 或
  trailing。
- README 声称包含 full reproducible pipeline；实际 Git tree 没有 `data/processed/`、
  validation outputs 或 V9 代码。

### 公开实现之间的版本冲突

| 载体 | 权重/输入 | 校准或 tone 方向 | 与论文的关系 |
|---|---|---|---|
| 信号 PDF | `0.60*zM + 0.40*zT` | `173.3/256.4/-0.721/1.161`；tone 越正 BMPI 越高 | 论文定义 |
| 策略 PDF | 声称原样复用上述 BMPI | expanding normalization，但保留既有权重/阈值 | 仍继承全样本选择 |
| `bmpi_core.py` | `0.25*zM + 0.20*zT` | TRAIN `312.4/274.1/-0.8834/0.6912`；FULL `379.0/305.8/-0.9121/0.7139` | 数值身份不同 |
| `step09_fake_classification.py` | `0.25*zM + 0.20*zT` | 从当前合并数据重算均值/标准差；缺失填均值 | 会随输入 vintage 改变 |
| `step14_oos_validation.py` | 还允许 `z_resid` 或 price-derived media-effect proxy | 缺分量填零，并可从目标数据构造 | 不再是纯 GDELT 两分量公式 |
| 网页计算器 | `0.60*zM + 0.40*zT` | 使用 `(mu_tone - tone)/sd`，反转论文 tone 符号 | 同一输入可得相反方向 |

这不是舍入误差，而是不同的信号。

### GDELT 输入与完整性

作者代码使用 GDELT 官方公共 raw archive：
<http://data.gdeltproject.org/gdeltv2/>，按 UTC 日期的 15 分钟
`YYYYMMDDHHMMSS.gkg.csv.zip` 生成每日 96 个对象。GKG 字段语义的官方入口为
<https://www.gdeltproject.org/data.html>。作者网页计算器另用 GDELT DOC 2.0 API：
<https://api.gdeltproject.org/api/v2/doc/doc>。

公开 repo 中可核查的日表为：

| 文件 | 行数 | 日期边界 | 边界内日历日 | 问题 |
|---|---:|---|---:|---|
| `..._ALL.csv` | 2,308 | 2015-10-31–2026-01-02 | 3,717 | 缺 1,409 日；20 个 0/空 tone |
| `..._sensitive.csv` | 2,308 | 同上 | 3,717 | 同样不完整 |
| `..._strong.csv` | 991 | 2016-05-02–2024-12-12 | 3,147 | 严重不完整 |
| `src/.../old_balanced.csv` | 1,494 | 2015-12-21–2025-11-26 | 3,629 | 不是最终 3,800 日输入 |

最终 `gdelt_gkg_bitcoin_daily_signal_balanced.csv` 不在仓库。没有 raw ZIP、对象清单、响应状态、
内容哈希、下载时间、修订/迟到策略或 daily-completeness 证明。

代码进一步阻断 PIT 重演：

- `_get`、解压和 worker 异常均可静默变成 `0/NaN`，随后该日期被 checkpoint 当作已经完成；
- `gdelt_fill_missing.py` 明确只取每小时 `:00` 的 24 个对象，而完整日有 96 个，并称其
  “still representative”；90 秒超时后也可写出部分日；
- 过滤器可对整行任意字段匹配 `bitcoin`/`btc`，不是冻结的 entity/field contract；
- downloader 的 balanced 注释说把关键词从 6 个改成 2 个以匹配 `mu=379`，与 PDF 的
  balanced `mu=173.3` 不一致；
- 网页计算器查询 English-only Doc API，`mode=artlist&maxrecords=250` 后直接以返回数组长度作为
  mentions；高新闻日会被 250 截断，且 live API 查询不是论文 raw GKG 计数的不可变身份；
- 没有定义某 UTC 日的 96 个对象何时被认为完整、迟到对象怎样处理，以及 prior-day signal 在 BTC
  24/7 市场的具体可行动时刻。

因此 GDELT 公共服务“可查询”不等于论文输入可 point-in-time 重演。

## 未采用的证据

- 没有把 LinkedIn 宣传、二手摘要或论文声称的 Sharpe 当作可交易证据；
- 没有从缺失的 V9 规则自行补齐常见 moving average、vol target 或 trailing 实现；
- 没有下载或查看 BTC 行情、信号日期、仓位、收益或 Halpha 既有候选结果；
- 没有运行作者 pipeline，因为缺失输入和版本冲突已在 outcome 前否决重演资格。
