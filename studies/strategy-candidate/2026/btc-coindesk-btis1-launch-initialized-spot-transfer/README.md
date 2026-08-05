# CoinDesk BTIS1 发布后初始化规则向 Binance Spot 的迁移重试

- 研究类型：`STRATEGY_CANDIDATE`
- 开题日期：`2026-07-24`
- 产品基准：`60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `candidate_family_id`：`BTC_COINDESK_BTIS1_BINANCE_SPOT_TRANSFER_2026`
- `candidate_id`：`BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_BINANCE_SPOT_TRANSFER_2026`
- 状态：`SEALED_BEFORE_SOURCE_PREFLIGHT_OR_OUTCOME`
- 产品、Demo、账户、资金与订单影响：`NONE`

## 父项与本次唯一变化

本题是
[`btc-coindesk-btis1-spot-allocation-transfer`](../btc-coindesk-btis1-spot-allocation-transfer/)
的显式后继，不是独立发现，也不重写父项结果。父项在读取任何 BTI 路径、配置、交易或经济结果前，
因 2017–2018 年 Binance 官方小时归档不能提供冻结规则要求的连续整点参考价格而停止：

- 父项语义封印：
  `184f9278f1cd0cafe72f0216f99dacb0252cb4f38c6b7c0ff67090dd04a13bad`
- 父项结论：`INSUFFICIENT_EVIDENCE_STOP`
- 父项经济结果：`NOT_COMPUTED`

本次唯一允许的研究语义变化，是采用独立预结果审查认可的“发布后初始化”：

1. 数据与 warmup 从 `2023-04-20` 开始，只使用 BTI 于 2023-04-13 发布后可获得的价格历史；
2. `2023-10-16` 首次动作的 applied 档位直接等于当天 raw BTI 档位；
3. 之后每个合格再平衡日相对上次 applied 档位最多移动两档；
4. 不再用发布前或 BTIS1 发布前数据恢复一个假想的既有 applied 状态。

父项的信号公式、五档映射、最大两档、工作日代理、21:00/22:00 ET 执行、20/50 bp 成本、
零收益现金、B&H、`EARLY`/`LATE` 边界、终止日和八项经济门全部原样保留。

## 冻结问题

从 `2023-10-16` 起，把 CoinDesk 已发布的 BTIS1 五档趋势配置规则按上述发布后初始化语义迁移到
Binance Spot BTCUSDT。在现实延迟和换手成本后，它能否同时：

1. base 与 stress 终值都严格超过同起点、同场景价格和同初始成本的 1x BTC buy-and-hold；
2. stress 终值保持高于初始资本，且相对 B&H 至少高 10%；
3. base 与 stress 的固定日频最大回撤都至少改善 10 个百分点；
4. 两个预先固定的连续子区间在 stress 下都严格跑赢重置 B&H。

通过也只表示值得另行授权 Demo/paper 前向验证，不授权产品、账户、资金或订单动作。本轮不运行
Demo，也不读取或计算真实 BTI 路径、配置、交易、收益、回撤或相对 B&H。

## 冻结规则

### raw BTI

每天采用纽约当地 15:00 开始、16:00 结束的 Binance Spot BTCUSDT `1h` bar close，
按两位小数处理。对最近 180 个连续日历日参考价格，分别计算半衰期
`1/2.5/5/10/20/40` 日、固定 180 观察的归一化 EWMA：

`MA_h,t = sum(i=0..179, (1-lambda_h) * lambda_h^i * NF_h * P_(t-i))`

其中 `lambda_h = 0.5^(1/h)`，`NF_h = 1/(1-lambda_h^180)`。四组比较为
`1>=5`、`2.5>=10`、`5>=20`、`10>=40`；每组为 `+1/-1`，算术平均只可得到
`-1/-0.5/0/0.5/1`。

### applied 档位

- 首个动作日：`2023-10-16`，其 applied 档位等于当天 raw BTI；
- 后续合格日：周一至周五且不是冻结的 Federal Reserve 标准闭行日；
- 相对上次 applied 档位最多上移或下移两档；
- 档位映射为 BTC 权重 `0/25/50/75/100%`；
- applied 不变时不交易；
- `2026-06-30` 只做期末盯市，不读取或应用当天 raw BTI，不强制清仓。

这项初始化是本迁移规则的组成部分，不声称复原 BTIS1 在 2023-10-16 的真实历史档位。

## 数据、消费 key 与前置检查

唯一行情来源为 Binance 官方 Spot BTCUSDT `1h` 归档：

- 月度对象：`2023-04` 至 `2026-06`，每个 ZIP 与官方 `.CHECKSUM`；
- 独立终点对象：官方日归档
  `BTCUSDT-1h-2026-07-01.zip` 与 `.CHECKSUM`，用于取得纽约
  `2026-06-30 21:00/22:00 ET` 的 UTC 次日终点 bar；
- source/warmup 边界：`2023-04-20` 至 `2026-06-30`；
- raw BTI 实际消费的参考 key：所有动作判定所需窗口的并集，即
  `2023-04-20` 至 `2026-06-29` 的每日 15:00 ET 小时 open；
- 盯市 key：`2023-10-16` 至 `2026-06-30` 每个日历日的
  21:00 ET（base）和 22:00 ET（stress）小时 open；
- 动作 key 是上述盯市 key 在合格再平衡日且早于终止日的子集。

任一实际消费 key 缺失、出现多行、不是精确整点、K 线关闭时间不对应一小时，或对应 OHLC
非有限、非正数、顺序非法，前置检查立即失败。归档内其他未被公式、动作或盯市消费的异常只计入
诊断，不得以其失败，也不得用它们替代消费 key。不得插值、前值填充、重采样、换源或借用未来 bar。

## 执行、账本与区间

- base：合格日 `21:00 ET` bar open，单边换手成本 `0.002`；
- stress：合格日 `22:00 ET` bar open，单边换手成本 `0.005`；
- 资本由 BTC 数量与零收益 USDT 现金组成；无杠杆、做空、借贷、收益或返佣；
- 再平衡求解成本后精确目标权重，不使用覆盖现金的近似账本；
- B&H 在同场景首次执行价一次性买入 100% BTC、支付相同成本，期末不卖出；
- 完整区间：`2023-10-16` 首次动作至 `2026-06-30` 期末盯市；
- `EARLY`：`2023-10-16` 应用首个目标；`2025-02-21` 只按边界价盯市，不应用边界目标；
- `LATE`：`2025-02-21` 资本重置为 1 并应用当天目标；至 `2026-06-30` 盯市。

最大回撤曲线包含初始资本 1、首次建仓成本和每个日历日在各场景固定时点的成本后权益；它是固定
日频抽样回撤，不覆盖小时内或分钟内回撤。

## 八项经济门

来源身份、消费 key、公式与确定性重算是先决条件，不计入下列八项经济门。八项必须全部为真：

1. `base.strategy_terminal > base.bh_terminal`
2. `stress.strategy_terminal > stress.bh_terminal`
3. `stress.strategy_terminal > 1`
4. `stress.relative_to_bh >= 0.10`
5. `base.mdd_improvement >= 0.10`
6. `stress.mdd_improvement >= 0.10`
7. `EARLY.stress.relative_to_bh > 0`
8. `LATE.stress.relative_to_bh > 0`

来源、消费 key、公式或确定性重算不能闭合为 `INSUFFICIENT_EVIDENCE`；任一经济门失败为
`DOES_NOT_SUPPORT`；全部通过才可 `SUPPORTS_WITHIN_SCOPE`。

## 迁移边界与方法变化

BTIS1 使用 CoinDesk 的主要资产、治理日历与真实历史 applied 状态。本题全程使用单一 Binance
价格、Federal Reserve 闭行日代理和本题发布后初始化状态，因此是冻结的
`Binance venue/rule transfer`，不是 BTIS1 点位、收益或状态复制。

CoinDesk 当前 BTI 方法披露：自 `2026-06-28` 起，BTI 的 underlying 从 XBX 切换为
CoinDesk Bitcoin Benchmark Rate。CoinDesk 把它标为非重大变更，但本题不会把该判断外推到
Binance 迁移；尤其终点前两天已经跨过该方法边界。全程 Binance 代理保证规则内部一致，却进一步
限制了它与正式 BTI/BTIS1 点位的可比性。

## 禁止救援与当前证据状态

不得在结果后改变半衰期、180 日窗口、等号方向、五档映射、两档限制、初始化、工作日日历、
执行时点、成本、现金收益、区间、边界、B&H 或门；不得加入 Donchian、SMA、宏观、估值、链上、
波动或主观过滤器。

当前只创建并封印研究语义与可执行代码。允许的验证仅为语法、静态检查和不含市场数据的合成自检；
尚未取得本题来源对象、运行真实来源前置检查，或生成 `preflight.json`、`analysis.json`、
`replay.json`、`qualification.json`、`result.md`。
