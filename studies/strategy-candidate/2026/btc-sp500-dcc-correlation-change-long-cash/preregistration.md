# 预注册

## 身份

- `research_type`: `STRATEGY_CANDIDATE`
- `candidate_family_id`: `BTC_SP500_DCC_CORRELATION_CHANGE_LONG_CASH_2026`
- `baseline_commit`: `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `opening_date`: `2026-07-23`
- `external_public_rule_date`: `2021-09-05`
- `evaluation_stock_dates`: `[2021-09-07, 2026-06-30)`
- `product_effects`: `NONE`

## 最强主张

外部论文固定方向的 BTC–S&P 500 DCC 条件相关性下降信号，在 Binance Spot 可执行迁移中，
经过信号后延迟和双层转换成本，仍能以至少 10% 的压力情景终值优势超过同起点 1x BTC
buy-and-hold，同时在两个连续子区间都保持相对优势并把最大回撤至少降低 10 个百分点。

## 原假设与反证

- `H0_economic`: 冻结策略不能满足任一绝对终值、相对 B&H、回撤或子区间门。
- `H0_identity`: 数据身份、时间对齐、逐日收敛或独立重演不能闭合。
- `DOES_NOT_SUPPORT`: 身份门通过但任一经济门失败。
- `INSUFFICIENT_EVIDENCE`: 身份、数据、优化或重演门无法完成。
- `SUPPORTS_WITHIN_SCOPE`: 仅当所有冻结门同时通过；最多允许建议另行授权 Demo/paper
  前向验证。

## 输入与时间

1. FRED `SP500` 有效日收盘，2017-08-17 至 2026-06-29，当前快照。
2. Binance Spot `BTCUSDT` 官方 `1d` UTC kline，2017-08 至 2026-06。
3. Binance Spot `BTCUSDT` 官方 `1h` UTC kline，2021-09 至 2026-06。
4. 对每个有效 S&P 日期 `D_i`，取 Binance UTC 日 `D_i` 的 close。BTC 与 S&P
   匹配收益均为相邻有效 S&P 日期价格的自然对数差。
5. 信号在 `D_i+1 00:00 UTC` 之后才可用；base/stress 分别取
   `D_i+1 01:00/02:00 UTC` 小时 bar open。

## 模型与优化身份

- 所有收益乘 100。
- 每个边际为 constant-mean Gaussian GARCH(1,1)，总体方差初始化。
- GARCH 参数化：
  `omega=exp(log_omega)`；
  `alpha=0.999*exp(u)/(1+exp(u)+exp(v))`；
  `beta=0.999*exp(v)/(1+exp(u)+exp(v))`。
- GARCH L-BFGS-B bounds：
  `mu [-20,20]`、`log_omega [-20,10]`、`u/v [-12,12]`。
- 首个评价日每个边际的固定起点为 `(alpha,beta)`：
  `(0.05,0.90)`、`(0.10,0.80)`、`(0.15,0.75)`；后续评价日只使用前一日最优
  无约束参数和固定锚 `(0.05,0.90)` 两个起点。每个起点 `maxiter=1000`、
  `ftol=1e-12`、`gtol=1e-8`；在报告成功且目标有限的解中选目标最小者，目标完全
  相同时按起点顺序选最早者。
- 标准化残差的 `Qbar` 为除以样本数的二阶矩；`Q_0=Qbar`。
- DCC 参数 `a,b` 使用同一 0.999 softmax 变换，bounds `[-12,12]`；首个评价日固定
  起点为 `(0.02,0.95)`、`(0.05,0.90)`、`(0.10,0.80)`，后续评价日使用前一日
  最优无约束参数和固定锚 `(0.02,0.95)` 两个起点。优化设置与 GARCH 相同。
- DCC 相关似然为每期
  `0.5*(log(det(R_t)) + z_t' inv(R_t) z_t - z_t'z_t)` 之和。
- 任一矩阵非正定、条件方差非正/非有限、所有起点失败或选中结果未报告成功时，当日失败；
  任一评价日失败使完整研究为 `INSUFFICIENT_EVIDENCE`。
- 每个评价日使用从首个匹配收益至该日的扩展训练样本重新估计；没有滚动窗口、参数复用估计、
  月度重估或结果后降频。

## 信号与账本

- 同一次当日拟合的 `rho[-1] < rho[-2]` 时目标为 1x BTC，否则为 cash。
- 仅目标状态变化时交易；不设阈值、缓冲、确认日或最短持有期。
- 买入：`btc=cash/(price*(1+cost))`，cash 归零。
- 卖出：`cash=btc*price*(1-cost)`，btc 归零。
- 期末不强平；BTC 以最终评价执行价盯市。
- base：01:00 UTC、每次转换 `0.002`。
- stress：02:00 UTC、每次转换 `0.005`。
- 现金收益、借贷、资金费、返佣均为零；无杠杆、无做空、无仓位缩放。

## 基准

每个场景的 B&H 从第一个策略可执行时点开始，使用相同价格与成本：

`bh_btc = 1 / (first_price*(1+cost))`

最终 `bh_terminal = bh_btc*last_price`，不虚构卖出。策略与 B&H 都从资本 1 开始。

## 固定评价子区间

评价执行区间按对应的 S&P 信号日期切为：

- `EARLY`: `[2021-09-07, 2024-01-02)`
- `LATE`: `[2024-01-02, 2026-06-30)`

每段资金重置为 1，并用该段首个信号目标重新建立状态；段末不强平。子区间只是稳定性门，
不是独立样本或牛熊标签。

## 指标

- `terminal`: 期末盯市财富。
- `relative_to_bh`: `strategy_terminal / bh_terminal - 1`。
- `maximum_drawdown`: 逐执行时点盯市财富相对历史峰值的最小比例变化；首次买入成本纳入。
- `mdd_improvement`: `strategy_mdd - bh_mdd`。
- `transitions`: BTC/cash 状态转换次数。
- `transition_rate_per_year`: `transitions / elapsed_calendar_days * 365.25`，仅诊断。

所有门使用未四舍五入的 double 结果；JSON 导出使用 17 位有效数字。独立重演必须逐字段得到
完全相同的 canonical JSON SHA-256。

## 经济门

对完整评价期：

1. `base.strategy_terminal > base.bh_terminal`
2. `stress.strategy_terminal > stress.bh_terminal`
3. `stress.strategy_terminal > 1`
4. `stress.relative_to_bh >= 0.10`
5. `base.mdd_improvement >= 0.10`
6. `stress.mdd_improvement >= 0.10`
7. `EARLY.stress.relative_to_bh > 0`
8. `LATE.stress.relative_to_bh > 0`

八项全部为真才通过。准确率、回归 R²、Sharpe、Calmar、胜率或低换手不能替代任何门。

## 顺序与封印

1. 完成来源、语义、代码和不含市场结果的合成自检。
2. 对 `README.md`、`sources.md`、`preregistration.md`、`checkpoint.json`、`study.py`
   建立 SHA-256 seal。
3. seal 后才下载冻结市场对象，保存 URL、响应身份、官方 checksum 和原始 SHA-256。
4. 先数据预检，再分析，再从同一原始对象独立重演。
5. 只有重演 digest 相同后才评价经济门和写 `result.md`。

seal 后允许修复不改变规则的下载、解析、数值实现或导出缺陷；任何语义修复都必须保留旧 seal
并明确声明结果已暴露，不能重新声称事前冻结。禁止增加或改动阈值、模型、窗口、起止日、成本、
延迟、子区间、场所、基准或门。

## 已知暴露

- 外部论文已经公开 2015–2020 结果、2019–2020 二元分类与多个稳健性结果。
- 项目已经看过 BTC 至 2026H1 的广泛历史和多个失败/受限策略方向。
- 来源预检的 FRED 页面摘要动展示了少量近期 S&P 500 收盘水平。
- 本题尚未在 seal 前请求、计算或查看 2021–2026 的 DCC 信号、long/cash 交易、
  BTC 收益、相对 B&H 终值或回撤。

因此本题是外部机制约束下的历史压力重演，不是盲测；整个研究计划的跨方向选择次数没有可靠
统计修正。若通过，仍必须依赖真正冻结后的 Demo/paper 前向证据。
