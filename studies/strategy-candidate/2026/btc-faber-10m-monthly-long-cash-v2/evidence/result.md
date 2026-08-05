# 结果：首个中等强度前向验证候选

```yaml
candidate_id: FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V2
qualification: SUPPORTS_WITHIN_SCOPE
candidate_decision: COUNT_AS_HIGH_VALUE_CANDIDATE_FOR_FORWARD_VALIDATION
candidate_increment: 1
evidence_strength: MEDIUM
demo_authorized: false
product_effects: NONE
```

该结论只表示：一个事前冻结、低频、无杠杆的 BTC 趋势规则在当前已暴露历史中，通过了
来源、重放、成本、绝对终值、回撤和分段稳定性门，可供项目所有者以后另行决定是否进入
paper forward 或 Demo 验证。它不证明稳定盈利、未来 Alpha 或必然超过 buy-and-hold，
也不授权 Demo、产品接入、账户、资金或订单操作。

## 冻结规则

- 每个完整 UTC 月末，若当月收盘严格高于包含当月在内的 10 个月简单移动平均，下一月
  持有 1x BTC；否则持有零收益 USDT。
- 信号月完全结束后，固定在下一自然月首日 `00:01Z` 的 Binance Spot BTCUSDT
  `1m` open 执行；目标不变不交易。
- base / stress 单边成本分别为 15bp / 30bp，阶段末按同一执行代理强制清算。
- 基准从同一起点、同一执行价、同一成本买入 1x BTC，并在同一终点卖出。
- 唯一精确候选的 `trial_count=1`；没有运行 200 日、3–12 个月、缓冲、阈值、
  cash yield、其他场所或邻近执行分钟版本。

## 资格结果

| 时段 | stress 策略终值 | stress B&H 终值 | 相对 B&H | 策略 MDD | B&H MDD | 切换数 |
|---|---:|---:|---:|---:|---:|---:|
| 2018-07–2026-07 | 26.4407 | 9.1250 | +189.76% | -54.69% | -77.08% | 8 |
| 2018-07–2021-07 | 5.1472 | 5.4364 | -5.32% | -54.69% | -71.12% | 5 |
| 2021-07–2024-07 | 3.5455 | 1.7841 | +98.73% | -42.47% | -77.08% | 3 |
| 2024-07–2026-07 | 1.4315 | 0.9296 | +54.00% | -35.34% | -53.38% | 2 |

base 全期终值为 26.7606，B&H 为 9.1525，相对优势为 +192.39%；base 与 stress
行动时点完全相同。预注册的 4 项行动样本门和 8 项经济门全部通过。

全期八次目标切换实际形成四个完整 BTC 持有区间：

1. 2019-05 至 2019-12；
2. 2020-02 至 2020-03；
3. 2020-05 至 2022-01；
4. 2023-02 至 2025-12。

因此不能把 96 个自然月当成 96 份独立交易证据。三个 context 也是同一路径的连续切片，
其中 2024-07 的重置把最后一个持有区间人为拆到两个 context，不能视为两次独立复制。

## 身份与复现

- 203 个官方归档和 203 个 CHECKSUM 共 406 个对象，独立复核大小与 SHA-256 后零不一致。
- 406 个对象的精确 URL、Git 外相对身份、字节数和 SHA-256 另固定在
  `evidence/source-objects.json`；raw 本身仍在 Git 外，可按该清单核对重取。
- 主路径与从 raw ZIP/CSV 独立解析、独立记账的 replay 得到完全相同的 core digest：
  `43d3a9c186d8f28b88605ea29cdace01a068a13b2399c8bd465f95c387e930c4`。
- qualification 的主重算、独立来源、独立 replay 重算与最终 replay match 均为 `true`。
- v1 在任何收益计算前因一个官方 ZIP/CHECKSUM 不一致而保持 `CANNOT_DETERMINE`。
  v2 先用两次独立获取证明该对象当前恢复一致，再重新封印并从头获取全部对象。
- v1→v2 的 `study.py` 计算逻辑只更换 candidate ID 与 checkpoint digest；信号、期间、
  成本、基准、MDD、样本门和经济门均未改变。

关键摘要：

| 工件 | canonical digest |
|---|---|
| checkpoint | `f2378d2818162159cb8ff662362edf973fb8a4dae46d614e26533abf6dc9d4d2` |
| semantic files | `6122a5cac93570b08303b9225bf3b1344727b1285c5f637356f1dffcc22c6107` |
| pre-result lock | `71b6b2e375f2c795e4536849ff84256412eb08b3a0d10f8dd3f5a949405fedf1` |
| analysis | `5d83ae56a6dcbded3eec0245d1146cb75a97700e29bceab3886d14f232e83895` |
| replay | `7faa27daf7f7b06c2e1e4fcae5a1e8feccd73a6d2fb450108594a8563943201c` |
| qualification | `33ead455d009ccf23606ed33116f4aa9fc420cd2ec1b29db7b1a1b0b8e940d81` |

## 为什么可计入候选

1. Faber 的 10 个月月频规则在 BTC 出现前已经公开，明显降低了为 BTC 历史调出该参数的
   风险；本研究只运行一个精确规格。
2. 下一月 `00:01Z` 执行消除了原论文同一月末 close 同时成信号和成交价的前视问题，
   30bp stress 成本下结果仍有较大余量。
3. 绝对终值、同成本 B&H、最大回撤、两个正 context、最差 context 和行动样本门同时
   通过；不是只靠 Sharpe 或较低敞口获得放行。
4. 来源快照、规则封印、结果锁、主计算、独立重放和最终重算形成闭合身份链。

## 为什么只能是中等强度

1. BTC 历史与趋势家族早已被外部研究和本项目观察；规则虽早于 BTC，但“在看过 BTC
   历史后选择 Faber 家族”仍有文件柜和家族级选择偏差。
2. 只有四个完整持有区间，且 2018–2021 的 stress 结果仍落后 B&H 5.32%。全期优势
   完全来自后两个连续 context，主要符合避开 2022 熊市和 2025 年末下跌的尾部规避机制。
3. 当前工件没有逐持有区间收益归因，不能证明结果未由一两个大熊市规避主导；不得在本题
   中追加事后指标或参数邻域来强化结论。
4. 没有 untouched BTC 时间段、真正冻结后的长期 forward、walk-forward 选择记录或
   跨场所独立复制。

外部一手证据同样是混合的：

- [Faber 原始规则](https://www.pm-research.com/content/iijwealthmgmt/9/4/69)与
  [作者更新稿](https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf)
  支持长期趋势的回撤控制逻辑，但原作者将其主要定位为风险削减而非稳定增收。
- [Detzel 等](https://onlinelibrary.wiley.com/doi/10.1111/fima.12310)为 BTC
  移动平均预测和“难估值资产中的学习”提供机制支持，但使用的是 1/2/4/10/20 周，
  不是本题的 10 个自然月。
- [Hudson 与 Urquhart](https://link.springer.com/article/10.1007/s10479-019-03357-1)
  在近 15,000 条技术规则中发现样本内风险控制价值，但 BTC 在真正后续的 2018 上半年
  没有正向样本外表现。
- [Deprez 与 Frömmel](https://biblio.ugent.be/publication/01HY3C3S169G1N6QNYR55NZMFB)
  在 2012–2022 的大规模规则研究中支持部分移动平均组合，优势主要是风险收益，且不同
  子期的最佳规则、频率和成本敏感性并不稳定。

## 执行与现实风险

- `1m` open 是成交代理，不是可保证成交的 bid/ask；没有订单簿、延迟、部分成交、拒单、
  容量、当时 filters、停机或账户实际费率。
- 15/30bp 是预注册研究成本，不是任何账户历史实收费用。
- 零收益 USDT 对收益是保守的，但没有计入脱锚、赎回、交易所、托管和运营风险。
- 没有计税；多次卖出相对长期持有可能产生显著税务差异。
- MDD 使用日内 low，并只对月首动作日作分钟切分，不是真实 tick 最大回撤。
- 2026-07-24 获取的 Binance 档案是可重放的当前快照，不是每个历史时点的不可变
  point-in-time 档案，未来官方修订会形成新的来源身份。

## 最终边界

本候选计入当前研究清单的第一个高价值候选，证据强度为中等。后续若获单独授权，合理下一步
是固定代码和规则后的长期 paper/Demo 前向观察，并用真实可执行报价、账户费用和运营异常验证；
不是继续在同一历史中搜索邻近均线或阈值。

当前仍为：

```text
Demo = NOT_AUTHORIZED
Product integration = NONE
Real account / capital / order action = NONE
```
