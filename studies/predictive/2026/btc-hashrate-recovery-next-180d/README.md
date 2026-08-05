# BTC hashrate recovery and next-180-day return

本目录只研究一个预测问题：BTC 网络日均 HashRate 的 30 日简单移动平均向上穿越
60 日简单移动平均后，未来 180 日 BTC 收益是否不仅为正，而且优于价格自身的
10/20 日均线向上交叉事件和同时代任意日期持有 180 日的无条件基线。

它不是策略回测。预测门禁全部通过后，仍需另开 `STRATEGY_CANDIDATE`，使用交易所
可执行开盘价、成本和账户账本；本题不把 Coin Metrics 日参考价当成成交价。

## 固定事件

```text
hash_event_t = SMA30(HashRate)_t > SMA60(HashRate)_t
               and SMA30(HashRate)_(t-1) <= SMA60(HashRate)_(t-1)

price_event_t = SMA10(PriceUSD)_t > SMA20(PriceUSD)_t
                and SMA10(PriceUSD)_(t-1) <= SMA20(PriceUSD)_(t-1)
```

只测试向上交叉，不测试向下交叉、均线斜率、交叉幅度、减半、MVRV、Puell、难度或
矿工收入过滤。HashRate 事件是唯一候选；价格事件是强对照，不用于增强候选。Capriole
后来把“哈希恢复后首次价格动量转正”称为完整 Hash Ribbons 买点，本题没有测试该组合，
所以无论结果正负都不能声称复现或否定完整 Hash Ribbons。

Coin Metrics 日记录按完整 UTC 日处理，但没有历史发布 SLA。这里只保守假设 `t` 日记录
到 `t+2` 日期才可用于评估，并使用 `PriceUSD_(t+2)` 到 `PriceUSD_(t+182)` 的简单与
对数收益，正好覆盖 180 个自然日。分母本身是日参考价，在预测时并非可执行成交价；
该口径只是预测标签，不是策略入场或 PnL。

所有重叠的 `[t+2,t+182]` 标签组成一个连通簇。先在簇内平均，再在固定时代内对簇
等权，最后对时代等权，避免把同一轮牛市里的多次交叉当成多次独立成功。价格基线采用
相同的时代权重；无条件基线也只使用候选覆盖的时代，并用按时代分层的 180 日块重采样
保留重叠标签的时间依赖。若一个连通簇跨越固定时代边界，按簇内第一个 reference date
归属时代；不得为增加时代计数而切断重叠簇。

## 顺序回放阶段

- `pre_publication_replay`：`2010-09-16 <= t < 2019-10-30`，即 Capriole 公开规则之前；
- `post_publication_replay`：`2019-10-30 <= t < 2026-01-21`，保证 `t+182` 不晚于
  2026-07-21 数据截止。

2019-10-30 是指标公开日，不是按事件密度选择的切点。两个阶段都使用已被当前估值研究
广泛查看过的 current-vintage Coin Metrics 文件，因此都不是独立 confirmation；第二段
只是第一段通过后才打开的顺序回放。程序门只防止在本问题内看到结果后改规则。真正的
独立确认只能来自本次冻结后积累到另行冻结门槛所要求数量的新事件，以及当时保存的
数据版本；一个新事件本身不构成确认。

## 运行

从本仓库根目录，使用 Research 仓库环境：

```powershell
$py = '.\.venv\Scripts\python.exe'
$study = 'studies/predictive/2026/btc-hashrate-recovery-next-180d/study.py'
& $py $study checkpoint
& $py $study manifest --phase pre_publication_replay
& $py $study preflight --phase pre_publication_replay
& $py $study lock --phase pre_publication_replay
& $py $study analyze --phase pre_publication_replay --output pre_publication_replay.json
& $py $study analyze --phase pre_publication_replay --output pre_publication_replay_replay.json
& $py $study qualify --phase pre_publication_replay
```

只有 `pre_publication_replay` `PASS` 才按相同步骤打开 `post_publication_replay`。任何
失败都保留，不用价格确认、其他链上变量或均线邻域救援。即使两段都通过，结论也仅是
“该固定组件通过历史筛选”；随后仍需另开使用交易所价格、固定动作、成本和 B&H 基线的
策略候选研究，并等待真正前向证据，不能直接计为值得实盘验证的策略。

`product_effects = NONE`：不创建 Demo，不更改产品策略，不触碰真实账户、资金或订单。
