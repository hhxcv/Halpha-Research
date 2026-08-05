# 来源与可重演性审计

访问日期：2026-07-23。

## 正式记录与作者稿

- Jeremy Cheah、Richard Luo、Ziqi Zhang、Ming Sung，*Predictability of bitcoin
  returns*，European Journal of Finance 28(1)，66–85，DOI
  [`10.1080/1351847X.2020.1835685`](https://doi.org/10.1080/1351847X.2020.1835685)。
- Nottingham Trent University
  [正式仓储记录](https://ntu-repository.worktribe.com/output/1374791/predictability-of-bitcoin-returns)
  给出 2020-10-06 接受、2020-11-05 在线发表、2022 卷期出版元数据。
- [公开接受稿 PDF](https://irep.ntu.ac.uk/id/eprint/41292/1/1374791_Cheah.pdf)。
- 本次在忽略的数据目录中保存的访问副本 SHA-256：
  `64AA60AAFA2C208AEB59D1125F817DEB5C64B0DB6656FD32EA5C265FBF788513`。

论文没有附数据、逐日信号或本研究的实现代码。脚注只链接用于预测回归的一般性既有代码页面，未声明
其中包含本文的 33 个 predictors、TSMSV 构造、Bitcoincharts 字段、成本或组合实现。

## 论文能够唯一提供的定义

- 样本：2011-10-13 至 2019-01-01。
- 输入：从 `bitcoincharts.com` 取得 daily high、low、close、volume；未给出交易所或 series 名。
- 无风险收益：Kenneth French 网站的 Treasury bill rate。
- `TSM`：过去 12 日复合 daily excess Bitcoin return。
- `VOL`：过去 12 日 daily Bitcoin returns 的标准差。
- `TSMSV`：`TSM scaled by VOL`。
- 目标：未来 `h = 7/14/21/28` 日平均 BTC log excess return。
- 预测：单 predictor OLS，自样本起点 expanding，2014-05-29 起评价。
- 权重：`w_t = forecast / (gamma × forecast_variance)`，`gamma = 5`，截断到 `[0, 1]`。
- 方差：过去收益的 120 日 moving window。
- 调仓：horizon 与 rebalance frequency 相同。
- 成本：Bitcoinity bid/ask 构造相对 spread，均值 0.183%；成本为权重变化绝对值乘以 spread。

## 无法唯一冻结的语义

### TSMSV 本身

论文和表 1 没有写出 TSMSV 公式。至少存在以下不同实现：

- `TSM / VOL`；
- `TSM × VOL`；
- `TSM / annualized_VOL`；
- `TSM × target_vol / VOL`；
- 对 VOL 设置下限或 winsorization 后再除。

表 2 的 `TSM`、`VOL` 和 `TSMSV` 汇总统计量可能帮助猜测作者用了除法，但这是由论文结果反推
输入，不是公开定义。正文又写 TSMSV “scales momentum down when volatility is low and up when
volatility is high”，与除以波动率相反。引用 Moskowitz 等（2012）不能解决 12 日 BTC 版本的具体
尺度、年化和极低波动处理。

### 价格与日界线

`bitcoincharts.com` 同时包含多个交易所和货币对。论文没有给出：

- venue / symbol；
- 单一市场还是聚合价格；
- UTC 或其他日界线；
- 缺失日、异常值、交易所停运和成交量处理；
- closing price 的可成交时点。

换成 Binance、Coinbase 或 CoinDesk 指数会定义新的 transfer，不是原论文重演。

### 7 日预测与方差

论文公式把目标写成未来 h 日平均收益，但资产配置公式描述“subsequent day”，随后又称 7 日
horizon 每 7 日调仓。没有明确：

- 120 日窗口计算 daily variance 还是 7 日 holding-period variance；
- 是否将 daily variance 乘以 7，是否考虑重叠收益自相关；
- 每个 7 日区间在何时形成预测、以哪一日收盘成交；
- 7 日区间是否连续、不重叠，以及最后不足 7 日如何处理。

这些选择直接影响权重，而权重又被 `[0, 1]` 截断，不能当作微小实现差异。

## 证据设计问题

论文先对 33 个 predictors 运行全样本 in-sample regression，并要求系数显著、R²高于 0.5%，再
强调通过筛选的 TSMSV、PU、FU 等 predictor 的递归 out-of-sample 结果。虽然逐期预测只使用当时
数据，predictor 的选择使用了完整评价期结果，因此不是对“从 33 个中选择 TSMSV”这一研究流程的
纯样本外检验。

作者的主要经济量是：

`CER(predictive allocator) - CER(prevailing-mean allocator)`

这说明预测器相对另一个动态权重模型的效用增益，不等于：

`terminal_wealth(strategy) - terminal_wealth(1x BTC buy-and-hold)`

论文没有报告可用于本项目硬门槛的绝对终值、B&H 超额终值、最大回撤或强制平仓。

## 成本口径

作者使用 Bitcoinity bid/ask 相对 spread 作为 transaction cost，并按相邻权重绝对变化扣除。该
方法至少比固定“每个持仓日收费”更接近部分调仓成本，但仍未闭合：

- Bitcoinity 的 venue aggregation 与作者 BTC return series 是否一致；
- bid/ask snapshot 时点；
- 交易手续费、冲击、现金收益和不可成交时段；
- 7 日调仓时成本是仅在调仓日扣除还是按 daily weight path 扣除。

论文还把 2012-11-06 之前缺失成本用全样本成本均值填充；虽然 forecast evaluation 从 2014 开始，
这仍说明其历史规则不是完全 point-in-time 构造。

## 来源审计结论

该论文支持一个可继续关注的机制：短期动量在高波动资产中可能需要风险尺度调整，固定 0–100% 权重
可限制杠杆。但它没有提供足以唯一生成信号和权重的规则，也没有证明策略绝对财富超过持续持有 BTC。

在取得作者公式/代码之前，不应使用汇总统计量猜测 TSMSV，也不应把 CER gain 当作策略收益。任何
公开代理实现都必须另开研究、明确标记为新策略，并从零冻结公式、数据身份和试验次数。

