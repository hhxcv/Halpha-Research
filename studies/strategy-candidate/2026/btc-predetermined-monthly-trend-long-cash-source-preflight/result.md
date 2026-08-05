bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 预检结果

```text
PRECHECK_DECISION: GO
EVIDENCE_CONCLUSION: INSUFFICIENT_EVIDENCE
CANDIDATE_COUNT: 1
CANDIDATE_ID: FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V1
MARKET_DATA_READ: NO
BACKTEST_RUN: NO
PRODUCT_OR_L4_CHANGE: NO
```

## 裁决

允许该候选进入一次固定历史复现，因为：

1. 10 个月月频 SMA long/cash 的逻辑能追溯到 2006 working paper / 2007 正式论文，早于 Bitcoin genesis；
2. 它能冻结成一个无参数搜索、无做空、无杠杆、月度维护的唯一 spot 规则；
3. 原文月末同收盘成交的不可实施语义已经在看结果前改成下一月固定的 first actionable 1m 代理；
4. 官方 Binance spot 月线和分钟线具备第一方审计路径，尽管需要保存下载快照才能重放；
5. 主问题可以被一次严格绝对门证伪：成本后终值是否同时在 base 和 stress 下严格超过同起止点 1x BTC buy-and-hold。

当前仍必须记为 `INSUFFICIENT_EVIDENCE`，因为没有读取行情或运行研究，外部文献也没有提供这条精确实现对严格绝对 B&H 终值门的直接验证。

## 已冻结、不得在结果后改变的核心合同

- 信号：完整 UTC 月收盘 `C_m` 严格大于包含当月的 10 个月简单均线时目标 `1.0 BTC`，否则 `0.0 BTC`；等号归现金。
- warmup：10 个连续、完整、有效月；不足时保持现金。
- 执行：信号月关闭后，使用下一自然月 `00:01:00 UTC` 开始的官方 spot `1m` kline 开盘价；这是固定的一分钟处理延迟。
- 现金：USDT 名义收益 `0%`。
- 成本：base 单边 `15 bps`，stress 单边 `30 bps`，按目标变动名义金额扣除。
- 基准：同起点、同终点、同执行分钟、同成本情景的未杠杆 1x BTC buy-and-hold。
- 截止：持仓评价到 `2026-06` 完整月结束，并在 `2026-07-01T00:01:00Z` 同价口径强制清算；最后执行的月度信号来自 `2026-05`。
- 主门：

```text
W_strategy_base  > W_btc_buy_hold_base
AND
W_strategy_stress > W_btc_buy_hold_stress
```

## 为什么 risk-adjusted 证据不能代替绝对主门

Faber 的资产配置论证和多篇 BTC 技术分析研究都强调波动、Sharpe、alpha、效用或回撤改善。已有 Halpha 同族研究也显示，进入现金可以显著减少回撤，却仍落后于连续 BTC 多头。这里的问题不是“是否更平滑”，而是“支付冻结成本后是否累积出更多终值”。因此：

- Sharpe 更高但终值较低：主门失败；
- 最大回撤更浅但终值较低：主门失败；
- base 胜出但 stress 不胜出：主门失败；
- 与 B&H 相等：主门失败；
- 只在另一起点、另一个仓位倍数或另一个执行分钟胜出：不属于本候选。

## 最强支持与最强反证

支持一次检验的最强理由，是规则在 BTC 之前公开、实现简单、维护频率低，并能在结果不可见时压缩成唯一候选。

反对预称有效的证据更强且直接影响解释：

- Hudson–Urquhart 在约 14,919 条加密技术规则中发现，绝对超过 B&H 的只是小部分，且 BTC 样本外没有可预测性证据；
- Deprez–Frömmel 在 75,360 条规则及 false-discovery-rate、现实成本框架下仍主要得到风险收益维度的条件性结论；
- Detzel 等人的正向 BTC 证据使用周尺度日频 MA ratios，重点是 alpha、Sharpe/效用和 break-even cost，不是本候选的 10 自然月严格终值门；
- Halpha 自己的 spot 多周期 long/cash 新鲜确认已经 `DOES_NOT_SUPPORT`，daily Donchian ensemble 和 ETH SMA200 也没有建立稳定绝对终值优势。

这意味着预 BTC 来源是“减少参数追逐的设计优点”，不是可以覆盖 BTC-specific 反证的经济证据。

## 重叠与增量裁决

该候选明确归入现有价格趋势 long/cash 同族。它与 daily Donchian ensemble 在频率、venue、仓位缩放和资金费率上不同，与 legacy spot multihorizon 在 lookback 和来源上不同，但都没有增加 BTC 价格之外的新信息。

允许一次复现的增量仅有：

- 一个 pre-BTC、可追溯的固定机制；
- 1x/0x spot、零收益现金和 monthly cadence 的低维护实现；
- next-month actionable 1m 的可执行语义；
- 不允许 risk-adjusted 指标救场的严格绝对 B&H 主门。

它不构成第二个独立策略机制，不授权改变当前 L4 正式策略、创建产品计划、真实交易或资金使用。

## 后续结果映射与停止条件

| 观察 | 结论/动作 |
|---|---|
| 官方月线或指定 `00:01` 分钟线无法形成可审计连续快照 | `CANNOT_DETERMINE`；停止，不换源、不插值 |
| base 或 stress 任一终值不严格超过同口径 B&H | `DOES_NOT_SUPPORT`；停止，不跑 3–12M、200d、MOP 或近邻成本 |
| 两个成本情景均严格超过 B&H，且完整性检查通过 | 只支持该冻结规则在暴露历史上的回顾性命题；不得称 untouched OOS，也不得直接产品化 |
| 只有 Sharpe/回撤/效用更好 | 仍按绝对终值门判失败 |

## 本预检未产生的工件

没有 `checkpoint.yaml`、`study.py`、行情文件、特征文件、回测输出、图表、数据库记录或订单。三份 Markdown 只冻结来源、规则、成本、基准、数据审计和停止边界。
