# 来源与可重演性预检

访问截止：`2026-07-23`。本文件在取得本题信号、交易或收益结果前冻结。

## 外部机制锚

### Yae 与 Tian 公开工作论文

- James Yae、George Zhe Tian，*Sequential Learning, Asset Allocation, and Bitcoin
  Returns*，公开 PDF：
  <https://acfr.aut.ac.nz/__data/assets/pdf_file/0009/576990/George-Tian-NZ_2021.pdf>
- PDF 标注 first draft 为 2020-08-15、当前版本为 2021-09-05，完整公开稿 83 页。
- SSRN 旧题名公开记录：
  *Emergence of Non-Speculative Demand for Bitcoin: Learning about Stochastic
  Correlations with Stock Markets*，
  <https://ssrn.com/abstract=3794697>。记录显示 2021-03-01 posted、
  2021-03-05 revised；仅用作公开时间与题名历史，不把旧稿样本当独立验证。

公开 PDF 唯一支持本题冻结的内容为：

- workhorse 为带常数均值、正态误差的 DCC(1,1)-GARCH(1,1)，并给出完整递推公式；
- 论文数据是 CoinMarketCap BTC 与 Investing.com S&P 500 日收盘，样本 2015-01
  至 2020-12；美股不开市时把多日 BTC 收益合并为一个匹配期；
- 论文明确说美股 16:00 ET 与 BTC 00:00 UTC 收盘相差 3–4 小时，但为简化而忽略；
- 样本外部分每日实时重估 DCC-GARCH 和预测回归，初始一年训练后扩展窗口，评价期为
  2019-01-02 至 2020-12-31；
- 不训练阈值的二元规则是：相关性驱动的 BTC 需求变化大于零则预测上涨，否则预测下跌；
  每日重估 DCC-GARCH，报告准确率 56.0%；
- 论文同时报告条件相关性增加预测下一日 BTC 收益降低，且直接使用相关性变化的样本外
  预测力弱于需求代理但仍存在；
- PDF 没有交易成本、long/cash 财富、相对 1x BTC 终值、作者代码、数据快照、包版本、
  优化器、起点或逐日参数文件。

因此论文可以冻结方向和模型家族，不能证明本题的执行迁移可盈利。

### 后续正式预测研究

- James Yae、George Zhe Tian，*Out-of-sample forecasting of cryptocurrency
  returns: A comprehensive comparison of predictors and algorithms*，
  Physica A 593 (2022) 127379，
  DOI：<https://doi.org/10.1016/j.physa.2022.127379>。
- 正式摘要报告：投资者关注和交易量不能稳定产生样本外预测力；与股票市场随机相关性的
  变化是比较中唯一具有有意义样本外 R² 的预测变量，经济动机增强和 LAD/Rank 等稳健线性
  方法优于机器学习。

这是一项同作者、同机制的后续支持，不是独立交易验证，也不提供本题所需的成本后绝对财富证据。

### 前视偏差反证

- James Yae，*Unintended Look-Ahead Bias in Out-of-Sample Forecasting*，
  SSRN：<https://ssrn.com/abstract=4226522>。

作者本人强调：若研究者利用测试样本形成模型直觉，即使机械预测是递归的也会污染样本外主张。
因此本题明确披露项目已知历史、多个方向搜索和 FRED 页面动暴露，不把 2021–2026 称为盲测。

## 市场数据

### FRED S&P 500

- 页面：<https://fred.stlouisfed.org/series/SP500>
- CSV：
  <https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500&cosd=2017-08-17&coed=2026-06-29>
- FRED 说明该序列为 S&P 500 每日收盘价，通常在 16:00 ET 收盘；FRED 当前仅提供滚动
  10 年日史。来源为 S&P Dow Jones Indices LLC。
- 本研究只在 Git 外保存取得时的原始 CSV、响应头、URL、UTC 取得时间和 SHA-256；仓库
  结果不复制 S&P 500 原始数值，避免把受版权约束的数据分发进版本库。
- 当前快照不是 point-in-time vintage。缺失值 `.` 只表示非交易日；有效日期必须唯一、
  严格递增、正值且覆盖冻结训练和评价边界。

### Binance Spot BTCUSDT

- 官方公共数据说明：
  <https://github.com/binance/binance-public-data>
- 官方归档根：<https://data.binance.vision/>
- 日线模型输入：`data/spot/monthly/klines/BTCUSDT/1d/`，月份从 2017-08 至 2026-06。
- 小时执行输入：`data/spot/monthly/klines/BTCUSDT/1h/`，月份从 2021-09 至 2026-06。
- 每个 ZIP 必须同时取得官方 `.CHECKSUM` 并验证 SHA-256；记录 URL、原始字节大小、
  取得时间和哈希。官方说明 Spot 归档从 2025-01-01 起时间戳改为微秒，解析器据量级
  识别毫秒/微秒后必须还原成唯一 UTC 时间。
- Kline 字段身份来自 Binance `/api/v3/klines` 官方文档：
  <https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data>
- 任何应有 BTC UTC 日线、对应 01:00/02:00 小时开盘缺失、重复、时间单位不明、OHLC
  非有限或非正，均使数据门失败；不插值、不换场所、不使用未来 bar。

## 第三方与自研边界

本题优先复用仓库研究环境已经锁定的 NumPy、pandas 与 SciPy：

- pandas 只负责 CSV/时间索引与确定性连接；
- NumPy 负责向量和矩阵运算；
- SciPy `optimize.minimize(method="L-BFGS-B")` 负责成熟优化器。

Python 代码只实现本题特有的两步正态 GARCH/DCC 似然、因果逐日重估、二状态账本、证据门和
导出；不引入新的回测框架、GARCH 包、数据库或产品运行时依赖。现有成熟 Python 包没有提供
仓库已锁定且可直接表达“逐日扩展重估的两变量 DCC-GARCH + 冻结多起点身份”的组件；增加一个
新而不成熟的 DCC 包会把核心结果交给更难审计的实现，因此本题保留小型公式实现，并用确定性
重演、合成自检和优化器收敛门约束它。

封印前在 Git 外的隔离环境以 Python `3.13.14`、NumPy `2.4.6`、SciPy `1.18.0`
完成合成自检；这三个版本与仓库研究锁的 Python/NumPy/SciPy 身份一致。脚本没有使用 pandas，
也没有把该临时环境或任何新依赖加入产品、仓库或构建。

## 预检结论

`GO_TO_SEAL`

方向、模型方程、信号时点、连续数据源、执行价、成本和绝对基准可以在结果前唯一冻结。它不是
作者实现的精确复制；若本题实现无法逐日稳定收敛，结论只能是 `INSUFFICIENT_EVIDENCE`，
不得用其他相关性估计器、窗口、阈值或场所救援。
