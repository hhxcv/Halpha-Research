# BTC 实时 NFCI 修订与未来 21 日风险

本目录只研究一个预测问题：在 BTC 已更接近机构风险资产的 2021 年后，芝加哥联储每周发布时对
`T-1` NFCI 的实时修订，能否在控制当前金融条件、VIX 与 BTC 自身趋势后，增量预测下一可行动
UTC 日线开盘至 21 日后的 BTC-USD 收益。

它不是策略回测。即使两个历史阶段都通过，也只说明一个已经暴露历史上的顺序筛选结果；本题不会
创建 Demo、策略计划、资金、订单或产品配置，也不会把 `+0.05` 直接变成交易阈值。

## 为什么单独研究修订

此前多因素估值研究因为没有可重建的历史版本而排除了 NFCI。ALFRED 现在提供每次历史发布的
as-released vintage，可以恢复当时真正可见的 `T-1` 值，避免用今天修订后的整段历史回填过去。

Chicago Fed 的外部研究发现，连续 `T-1` 修订对高 VIX 状态最多有约三周领先关系；`|revision| >
0.05` 只是在图中标记异常大修订，并不是已经验证的预测或交易阈值。因此本题保留连续值：

```text
revision_r = NFCI_r(T-1) - NFCI_(r-1)(T-1)
x_r = revision_r / 0.05
```

`x` 的系数表示 NFCI 向“比此前估计更紧”修订 `0.05` 时，未来 21 日 BTC 简单收益的变化。
正负修订全部保留；不查看 `revision > 0.05` 条件下的 BTC 收益。

## 可用时点

- 正常 NFCI 在周三 08:30 America/New_York 发布，覆盖前一个周五；周三或更早遇联邦假日时通常
  顺延至周四。ALFRED vintage date 是发布日。
- `T` 必须是该次发布覆盖的最新周五，`T-1 = T-7d`。修订比较相邻两个公开 vintage 对同一个
  `T-1` observation date 的值。
- 若 ALFRED 绑定清单中的相邻 vintage 相隔超过 8 个自然日，且上一 as-of 快照不可能包含后一
  发布所需的 `T-1`，该行按 `listed_vintage_gap` 机械排除；正常周频/节假日周四节奏下缺值则
  判为数据失败。不得为年末空档合成发布。
- 技术变更 release 仍保留在相邻完整 vintage 序列中，但不进入分析样本。固定排除表见
  `preregistration.md`。
- action 是发布以后第一个 Coinbase BTC-USD UTC 00:00 日线开盘，通常是次日开盘。
- 目标是 `P(action+21d) / P(action) - 1`；标签区间记为半开 `[action, action+21d)`。
- VIX 控制保守地使用发布日前已经结束的最新 CBOE 日收盘；其五日变化按五个有效 VIX 交易观察
  计算，并限制最大陈旧度为七个自然日。BTC 21 日动量截止 action 开盘，不包含 action 后价格。

## 唯一主模型

```text
R21_simple ~ const
             + x
             + NFCI_r(T)
             + log(VIX_pre_release)
             + delta_5_observations_log(VIX_pre_release)
             + BTC_log_momentum_21d_to_action
```

采用 statsmodels WLS：每个固定 era 等权、era 内每行等权；协方差固定为 HAC `maxlags=3` 并启用
小样本修正。simple return 是唯一决策目标，log return 只作非决策诊断。

## 顺序回放

- `development_replay`：`2021-01-01 <= action`，且完整标签
  `action+21d <= 2024-01-11`。固定 eras 为 2021 年、2022 年至 ETF 边界。
- `post_etf_replay`：`2024-01-11 <= action`，且 `action+21d <= 2026-07-22`。固定 eras 为
  2024 年 ETF 阶段、2025 年至数据截止。

2021-01-01 是 Karau 所述“late-2020 后 BTC 开始像风险资产响应美国紧缩”的第一个完整日历年，
不是从本题 BTC 结果选择的断点；2024-01-11 是美国现货 ETF 开始交易的外部制度边界。所有跨边界
标签在阶段外被 purge，不把未来 21 日收益泄漏到前一阶段。

两个阶段都已被其他 Halpha 研究广泛暴露，只能称 sequential replay。只有 development 全部门槛
通过才打开 post-ETF；两阶段使用完全相同的方向、经济幅度和统计门。

## 运行边界

运行顺序在 checkpoint 后固定为 `fetch -> preflight -> lock -> analyze -> replay -> qualify`。原始数据
只写入 Git 外缓存，目录内保留规范化请求身份、解压成员/规范化内容 SHA-256、预检、锁、两次排他
结果和门禁证据。ALFRED 直接使用官方 `All Observations` 完整 vintage，而不自研稀疏 delta 状态机；
ZIP 自身可能因容器元数据变化而改变，不能作为唯一内容身份。任何数据质量、
样本、模型或结果门失败都停止，不改变 horizon、控制变量、阶段、阈值或模型救援。

即使两阶段全部通过，结论也至多为
`SUPPORTS_HISTORICAL_SEQUENTIAL_SCREEN_REQUIRES_FUTURE_CONFIRMATION`。必须用冻结后的真正未来
NFCI 发布和同期保存的数据版本做独立确认，之后才允许另开策略候选，固定一个减仓映射、加入成本并
比较 BTC buy-and-hold 总财富。

`product_effects = NONE`。
