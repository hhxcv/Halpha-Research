# BTC FOMC 鹰派冲击后 72 小时转现金来源预审

```yaml
opened_at: 2026-07-23
reviewed_at: 2026-07-23
research_kind: STRATEGY_CANDIDATE
evidence_stage: SOURCE_AND_PRIOR_ART_PREFLIGHT_ONLY
candidate_family_id: BTC_FOMC_EVENT_TIMING_FAMILY
proposed_candidate_id: BTC_FOMC_HAWKISH_SURPRISE_72H_CASH_V1
status: NO_GO_WINDOW_AND_PIT_SIGNAL_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE_STOP
checkpoint: NOT_CREATED
btc_market_outcome_access: NONE
product_effect: NONE
demo_action: NONE
real_account_action: NONE
```

## 冻结问题

本预审只回答一个结果前问题：

> 现有一手研究和无凭证公开数据，是否足以在不自创信号、不使用未来信息的前提下，
> 冻结“FOMC 鹰派意外后转为现金 72 小时、随后恢复 BTC”的低自由度策略，并值得占用
> 一次本地 BTC 回测预算？

答案为否。外部研究没有事前定义“信号完整可得后精确 72 小时”的稳定负漂移；最规范的
公开事件数据库只能提供当前可变快照，没有历史公开 vintage、历史发布时间账本或实时
发布 SLA。官方货币政策意外因子还会用全样本重新估计历史值。

因此本题在 checkpoint、代码、BTC 数据和经济结果之前停止。当前文件可用于回顾性机制
研究，但不能支持历史可交易信号或未来会议后即时动作。

## 两项独立阻断

### 1. `72h` 不是已发表规则的可执行转录

Ma 等报告的是 FOMC 会议日到后续日 `h=0...5` 的日频累计响应，其中 `h=3` 的样本内
系数最负。会议日收益包含会前和事件本身，`h=3` 也是同时查看多个期限后的最低点；它不
等于在声明和记者会信息完整后入场并持有精确 72 小时。

其他一手证据对符号和持续时间存在冲突：有研究发现美国纯紧缩冲击令 BTC 上涨，有研究
发现 2013 年后符号反转；纽约联储的 2017–2022 高频研究只在 30 分钟窗口发现部分负反应，
扩展到一小时后即不稳健。2026 年覆盖较新样本的研究支持首小时波动和成交量上升，但不
支持鹰派方向或 72 小时漂移。

把上述日频结果改造成“记者会后 72 小时”，会同时改变入场时点、持有期和信息集合，
属于 Halpha 自创候选，不是对外部成果的唯一复演。

### 2. 当前可下载不等于历史决策时点可用

SF Fed USMPD 是当前最规范的公开一手事件数据库。2026-07-23 的无凭证直链预检全部
成功，当前快照可用于回顾研究；但它在 2025 年才公开，WordPress 只提供会被覆盖的当前
文件，没有官方历史 vintage 或逐次发布时刻。

`monetary-policy-surprises.zip` 中的 `mps.R` 默认在当前完整样本上标准化并运行 PCA，
再用当前完整样本回归一年期收益率变化。随着新事件加入，载荷、缩放和历史因子均会
变化。因此当前 `mps.csv` 不能被当作每次历史会议当时已知的信号。

USMPD 原始事件字段可做回顾性描述，但底层来自 LSEG Tick History，公开文件只写
“regularly updated”，没有声明事件结束后即时或 D+1 的发布 SLA。当前只观察到
2026-06-17 事件在 2026-06-18 文件中出现这一例，不能据此倒推全部历史发布时点，也
不足以授权下一次会议后依赖公开文件行动。

## 可触达率裁决

| 能力 | 实际观察 | 裁决 |
|---|---:|---|
| 当前 USMPD/MPS 无凭证下载 | `4/4` 端点返回 200 | `100% CURRENT_SNAPSHOT_REACHABLE` |
| 当前快照回顾性研究 | 事件字段覆盖至 2026-06-17 | `GO_RESEARCH_ONLY` |
| 历史 public vintage / PIT 重演 | 官方 archive 与发布账本均不存在 | `0% / NO_GO` |
| 当前官方 MPS 因子的历史可交易重演 | 全样本 PCA 与归一化会重估历史 | `0% / NO_GO` |
| 事件后即时公开信号 | 无实时发布 SLA | `NO_GO` |
| 未来 D+1 公开监测 | 最近一次观察为 `1/1`，样本不足 | `PROSPECTIVE_MONITOR_ONLY` |

这里的“100%”只描述四个当前下载端点在一次预检中的网络可达，不代表历史可用率、未来
服务等级、数据正确率或策略可交易率。

## 禁止的结果后救援

本题不得通过以下改动继续：

- 把当前全样本 `mps.csv` 当成历史 PIT 信号；
- 用单一 `UST2Y > 0`、`SP500 < 0`、加息决定或文本情绪替换纯货币政策冲击；
- 自建 rolling/expanding PCA、调整主成分符号或阈值；
- 把 72 小时改为 30 分钟、1 小时、1 日、3 个交易日或 2 周；
- 只保留 2020 后、SEP 会议、带记者会会议或表现有利的会议；
- 改用 BRW 停更序列、旧 Bauer–Swanson 批量文件、Harvard 当前快照或付费 CME
  DataMine 来补写本题历史时点；
- 先查看 BTC 会议窗口收益，再决定上述任一选择。

这些方向各自可能构成新的、事前冻结的问题，但不能救活本研究。

## 允许的未来工作

USMPD 可作为 append-only 来源监测对象：在每次会议前固定下载时刻、预期事件行、文件
哈希和 fail-closed 规则，至少积累三次按时发布观察后再审查 D+1 数据合同。即使该监测
通过，也只能开启一个以 D+1 为行动时点的新问题，不能追认本题的即时 72 小时策略。

本预审没有创建策略、计划、代码、测试、缓存或订单，没有进入 Demo，也没有访问产品
运行时、账户、资金或凭证。
