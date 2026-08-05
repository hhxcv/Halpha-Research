# BTC MVRV Momentum 365 日 long/cash 研究

## 当前状态

- 研究类型：`STRATEGY_CANDIDATE`。
- 研究子类型：`EXTERNAL_RULE_TRANSLATION_SOURCE_TRANSFER`。
- 当前结论：`INSUFFICIENT_EVIDENCE`；尚未计算本规则的信号、收益、基准或门。
- 候选 ID：`BTC_COINMETRICS_MVRV_MOMENTUM_365D_LONG_CASH_D2_V1`。
- 本题只允许检验一个固定规则，不扫描 MVRV 绝对阈值、均线窗口、确认天数、缓冲带、
  仓位比例、止损、杠杆或宏观叠加。
- 产品、Demo、账户、资金和订单影响均为 `NONE`。

## 冻结问题

> Glassnode 在 2023-02-22 公开的 MVRV Momentum 观察——MVRV 高于其一年简单均线通常
> 对应宏观牛市、低于则对应熊市——若事前翻译为单一、无杠杆的 BTC/现金状态规则，
> 在保守可得时点、显式转换成本和 current-vintage 数据限制下，能否在成熟市场全段和
> 发布后审计段都积累出相对同起点 1x BTC buy-and-hold 的实质终值优势，同时显著降低
> 日频最大回撤？

这不是 Glassnode 收益序列的复现。外部文章没有给出 100% BTC/现金状态机、成交时点、
费用、基准或历史交易业绩。本题只把文章中唯一、明确的正负状态解释翻译成一个新的可证伪
规则，并把这个差异写入结论边界。文章使用 Glassnode 的 MVRV，本题使用定义相似但
方法、参考价格与历史修订可能不同的 Coin Metrics `CapMVRVCur`；这同时是一项冻结的
跨供应商 source transfer。正结果只支持本题的 Coin Metrics 实现，负结果也不能否定
Glassnode 指标本身。

## 唯一规则

对完整 UTC 日 `d`：

```text
m_d    = Coin Metrics CapMVRVCur_d
s_d    = exact_decimal_sum(m_{d-364}, ..., m_d)
sma_d  = s_d / 365
osc_d  = m_d / sma_d - 1

target_d = 1.0 BTC if 365 * m_d > s_d
           0.0 BTC otherwise
```

- 均线恰含当前日和此前 364 个连续日；不足 365 日时不产生信号。
- 原始 decimal string 直接解析为任意精度 `Decimal`；信号只用上述交叉乘法，不用
  二进制 float、除法结果、epsilon 或舍入。等于时目标为现金。
- 只为诊断计算的 `sma`、`oscillator`、财富和自然对数统一使用 precision 80、
  `ROUND_HALF_EVEN`，中途不量化；证据中的 Decimal 使用不带指数、去除无意义尾零但
  至少保留一个 `0` 的普通十进制字符串。
- 目标只允许 `1.0 BTC` 或 `0.0 BTC`；不做空、不加杠杆、不分级建仓。
- 仅当目标和当前仓位不同且没有待执行动作时安排转换；同方向不重复交易。
- `CapMVRVCur` 行 `d` 代表完整 UTC 日，不能用该行对应的同一收盘价成交。动作固定在
  `PriceUSD` 行标签 `d+1` 的 fixing 执行；根据 Coin Metrics 的字段语义，该价格对应
  实际时点 `d+2 00:00 UTC`。这给指标计算和取得留下至少一个完整 UTC 日。
- 对每个数据标签 `D`，事件顺序固定为：先用 `PriceUSD_D` 执行日 `D-1` 安排的动作，
  再记录该 fixing 的权益与暴露，最后才用 `CapMVRVCur_D` 计算新目标并安排到标签
  `D+1`。不得在同一 `PriceUSD_D` 上使用 `CapMVRVCur_D`。
- 现金名义收益固定为 0；终点对开放 BTC 仓位按最后一个 `PriceUSD` fixing 盯市，
  不虚构卖出或收取终点卖出成本。
- 固定延迟敏感性把 pending 锁定两天；等待期间仍计算中间信号以便审计，但它们被丢弃，
  不覆盖、不排队，也不在 pending 执行后补做。

## 数据与来源复用

本题不重复下载同一份 661,188 字节的 Coin Metrics 响应。它在本规则冻结前已经由相邻
NUPL 问题取得并固定：

```text
research/studies/strategy-candidate/2026/
  btc-coinmetrics-nupl-zero-070-cycle-allocation/
    evidence/raw/page-0000.json
```

固定身份：

- 请求：BTC，`CapMVRVCur,PriceUSD`，`1d`，2010-07-18 至 2026-06-30，UTC；
- 原始响应 SHA-256：
  `2c7d329b78e7f5b61567b52c58aa657112fc35f46cd81f56ab6a067d2a0ed052`；
- 原来源 manifest canonical digest：
  `77a39f7a44bb1e7a0e79ecfa28c63581f4aca83a155ead49792c33a36a59e246`；
- 原 manifest 原始字节 SHA-256：
  `6a6fe3cdce95b358fd8d4c06d7828656f25ccf9b4e2bab7c47340c760765eb3c`，
  字节数 `3069`；
- 原始响应只可按上述路径和 hash 只读复用，不复制、更新、补页或换源。

复用降低重复数据治理和供应商快照差异，不让前一问题的 NUPL 收益、交易或结论进入本题。
本题在 checkpoint 封印和结果前复核通过前，不得解析该响应以计算 MVRV 均线、状态或收益。

## 固定窗口

所有窗口高度重叠，只是来源和制度边界压力，不是独立样本：

1. `MATURE_MARKET`：信号起点固定为 `2017-08-17`，对应 Binance BTCUSDT 现货公开历史
   起点附近的成熟可交易边界；主经济门使用该窗口。
2. `POST_PUBLICATION`：信号起点固定为 Glassnode 文章发布后的下一完整 UTC 日
   `2023-02-23`；只能称发布后审计，不称纯净 OOS。
3. `EARLIEST_365D`：从首个具备 365 个连续值的日期开始，仅作历史诊断，不参与支持门。

每个窗口独立从 `1.0` 现金开始。首个有效信号按同一 D+2 时点规则执行；同起点
buy-and-hold 与候选首个目标无关，主规则固定在
`PriceUSD_(signal_start+1 calendar day)` 以相同情景的一次转换成本买入 BTC；
延迟敏感性固定在 `PriceUSD_(signal_start+2 calendar days)` 买入。
两者在 `PriceUSD` 标签 `2026-06-30`（实际 `2026-07-01 00:00 UTC`）的最后 fixing
同时盯市，不强平。最大回撤的 running peak 从转换前 `1.0` 初始化，因此首笔买入成本
进入候选与 B&H 的回撤，不能把首个 post-execution 值重置为新峰值。

固定三段协议时钟只用于检查跨期分散，不称统计独立：

- `2017-08-19` 至 `2020-05-11`；
- `2020-05-11` 至 `2024-04-20`；
- `2024-04-20` 至 `2026-07-01`。

以上日期全部是实际 `00:00 UTC` fixing 时点，不是 `PriceUSD` 行标签。每段 factor
固定为终点 fixing 的 post-execution equity 除以起点 fixing 的 post-execution equity；
相邻段共享一个边界 mark，但收益区间不重复，三段 factor 可连乘还原全段 factor。
边界 fixing 上发生的转换成本进入以前一边界为起点的那一段。分界来自 Bitcoin halving
日期、成熟窗口首个实际执行时点和最终实际 fixing，不按价格高低选择。

## 成本与基准

| 情景 | 每次单边 BTC/现金转换全包成本 | 用途 |
|---|---:|---|
| base | 15 bp | 低频现货的研究基准 |
| stress | 50 bp | 费用、点差、滑点及历史执行不确定性的压力 |

成本按转换前权益扣除。它们不是某个账户的历史实收，也不覆盖税务、托管失败、USDT 风险、
早期容量或交易所停机。主基准是同窗口、同 fixing、同情景初始买入成本的 1x BTC
buy-and-hold；不得换成现金、0.5x BTC、风险调整指标或另一时间起点。

## 支持门与停止规则

只有全部通过才可给出 `SUPPORTS_WITHIN_SCOPE`：

1. 原始来源 hash、连续性、字段和独立重放完全一致。
2. `MATURE_MARKET`：
   - base 与 stress 终值均严格为正；
   - base 和 stress 相对同成本 B&H 的终值优势均至少 25%；
   - stress 日频最大回撤比 B&H 至少改善 15 个百分点；
   - stress BTC 暴露占比在 35%–90%（含）；
   - 至少 3 个完成的 BTC 持有 episode，其中至少 2/3 净收益严格为正；
   - 完成 episode 与终点未平仓 episode（若有）的正对数财富贡献中，最大 episode
     占比不超过 60%；若不存在正贡献则失败。
3. `POST_PUBLICATION`：
   - stress 终值严格为正；
   - stress 相对同成本 B&H 终值优势至少 10%；
   - 把实际成交再延迟一个完整 fixing 的固定敏感性中，相对优势仍严格为正；该敏感性
     的 B&H 也在其首个延迟后 actionable fixing 买入，不沿用主规则较早的基准起点。
4. 三个协议时钟段中，stress 相对 B&H 严格为正的段至少 2 个。

任一经济门失败为 `DOES_NOT_SUPPORT`；来源身份、完整性或精确重放失败为
`CANNOT_DETERMINE`。不得查看失败项后改为 364/366 日、EMA、三日确认、阈值缓冲、
部分仓位、杠杆、价格趋势、MVRV-Z、NUPL、宏观或 ETF flow 来救援。

episode factor 的唯一口径：

- 完成 episode：退出后现金除以入场前现金，包含入场和退出两次成本；
- 终点仍持 BTC：终点 fixing 盯市权益除以入场前现金，包含入场成本、不含虚构退出成本；
- 仅 `factor > 1` 的 `ln(factor)` 进入正贡献集合；
- 现金且只有 pending buy 不算开放 episode；持 BTC 且 pending sell 仍算开放 episode。

未有效 seal、协议审查未通过或尚未分析时保持 `INSUFFICIENT_EVIDENCE`，不得提前映射为
来源失败。

## 证据边界

- Coin Metrics 响应是 2026-07-23 取得的 current-vintage 历史，不是逐日发布时的
  point-in-time 序列。链上度量和外部价格可能历史重算；D+2 只修复成交时间，不修复
  历史 revision look-ahead。
- 外部规则锚来自 Glassnode，而执行数据来自 Coin Metrics。两者都称 MVRV，但 realized
  cap、价格、供应与修订过程并非同一数据产品；本研究检验的是冻结的跨供应商翻译。
- 规则文章在 2023 年已展示全部既往周期图，Halpha 也已接触广泛 BTC 历史和相邻
  realized-cap 研究。任何正结果都只能称历史压力证据。
- `POST_PUBLICATION` 仍受 current-vintage 修订、作者后续观察和只有一个当前制度期限制。
  真正未触碰证据只能来自 2026-07-24 以后逐日保存的 append-only 前向快照。
- 本候选与 NUPL、MVRV 和 realized-cap 估值研究同族；即使通过，也只计一个
  “链上估值状态”候选，不能作为第二个独立 Alpha。
- 历史支持最多说明值得另行申请 Demo/paper forward validation；本题不执行 Demo，
  不改变产品策略、L4、账户、资金或订单。
