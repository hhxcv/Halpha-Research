bounded_research_conclusion: CANNOT_DETERMINE

# 来源预检结果

## 双重判定

```text
EXACT_CHEAH_14D_REPLICATION = NO_GO
NEW_HALPHA_ALFRED_PIT_14D_METHOD = SEALABLE_WITH_MANDATORY_GATES
NO_KEY_ALFRED_HUMAN_FORM_SOURCE = CANNOT_DETERMINE_NO_GO
```

## 精确复刻结论

`NO_GO_EXACT_CHEAH_REPLICATION`

缺失或冲突的不是次要排版，而是会改变结果的核心定义：逐次成熟标签截止、标准化窗口、
14 日预测与方差缩放、BTC 数据身份、交易时点，以及 2011–2014 逐日 EPU 历史版本。
论文 9.19% 成本后 CER 也不是相对 BTC 持有的终值收益。不得用它反推实现、设置通过门或
宣称策略可盈利。

## 新 transfer 结论

`METHOD_SEAL_YES_WITH_MANDATORY_GATES`

EPU 机制仍有研究价值：

- 外部论文的 14 日预测统计量为正且显著；
- EPU 是一种与价格趋势、链上估值、funding/carry 不同的宏观新闻机制；
- ALFRED 能在结果前冻结 2014-03-27 以后每个决策日可见的历史版本；
- 通过完整日历日缓冲、成熟标签和原始响应 hash，可形成可证伪的数据合同。

但后续必须明确是 Halpha 新规则：

- 不称 Cheah 复刻；
- 不继承论文动态权重、方差缩放或 CER；
- 先通过独立预测门，再看 BTC/现金经济映射；
- 只能检验一个冻结 horizon、一个方向和一个执行映射；
- 未通过时不得改成 7/21/28 日、阈值、非线性模型、EPU 变化率或宏观组合救援。

这只是方法进入独立 checkpoint 的许可，不是来源已经通过。后续 ALFRED 审查把状态进一步
拆为：

```text
METHOD_SEAL = YES_WITH_MANDATORY_GATES
SOURCE_GO = NOT_YET
```

原因是 `type=3` 修订必须覆盖 1985 年以来的完整 observation 历史，并与独立
`type=2` 全快照逐点一致；单次完整历史 POST 在结构探针中不可稳定取得。正式协议需在
结果前冻结无缝 observation-date shards、vintage 批次容量、overlap 摘要与快照审计，
只有完整采集和零差异重建后才允许打开 BTC 标签。获取失败归为
`CANNOT_DETERMINE`，不得退回近期窗口。

## 来源可达性最终结果

```text
SELECTED_VINTAGE_BATCH_CAPACITY = NONE
SOURCE_REACHABILITY = CANNOT_DETERMINE
CURRENT_SOURCE_CONTRACT = NO_GO
```

来源列表固定到 `2026-06-09`，包含从 `2014-03-27` 开始的 3,041 个官方 vintage
date；保存的 HTML 身份 SHA-256 为
`be1e0b884bfa4b6dc56f35251f2b79cb8478de7fc79a907a33fe6134c85641ac`。
审查先冻结五年无缝 observation shards，再按
`400 → 200 → 100 → 50 → 32` 的顺序选择首个全部代表探针成功的最大批量。
真实首批必须包含初始 vintage `v0` overlap；在最早 shard
`1985-01-01..1989-12-31` 上：

| 最大列数 | 真实批次数 | 首/中/末批列数 | 结果 |
|---:|---:|---:|---|
| 400 | 8 | 400 / 400 / 248 | 官方端关闭连接 |
| 200 | 16 | 200 / 200 / 56 | 官方端关闭连接 |
| 100 | 31 | 100 / 100 / 71 | 官方端关闭连接 |
| 50 | 63 | 50 / 50 / 3 | 60 秒超时 |
| 32 | 99 | 32 / 32 / 3 | 60 秒超时 |

事前规则要求 early、middle、late 三类代表探针和最慢项重复均通过；任一失败就停止该档。
因此没有继续挑选更容易的分片，也不降到 32 以下，不截取近期历史，不移除 v0 overlap。
本次没有获得可执行来源合同，不能创建策略候选。

未来只有另立来源 checkpoint 才能继续 EPU：优先由 owner 另行提供官方 FRED API key，
使用 documented `series/observations output_type=2/3`；或独立审查 `type=1`
real-time-period 是否可完整重建。这些都不是本次失败合同的静默回退。

## 当前边界

本预检没有产生策略候选，也不计入“值得 Demo/实盘前验证”的数量。当前来源门已经
`CANNOT_DETERMINE`，因此没有实现、盲算或经济回测。只有未来新的来源 checkpoint
重新通过来源绑定与结构预检后，才允许形成候选结论。

没有 Demo、真实账户、资金或订单操作；没有 stage、commit 或 push。
