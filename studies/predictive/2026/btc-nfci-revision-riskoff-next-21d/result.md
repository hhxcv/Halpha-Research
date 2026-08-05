bounded_research_conclusion: DOES_NOT_SUPPORT

# Result — DOES_NOT_SUPPORT_STOP

## 结论

冻结的 development replay 不支持“正向 NFCI 实时修订预示未来 21 日 BTC 收益下降”。主系数
方向反而为正，统计不显著，两个固定 era 也均为正；六项结果门全部失败。因此研究在 development
阶段停止，`post_etf_replay` 永久封存，不做阈值、期限、控制变量、非线性模型或交易映射救援。

这不是“NFCI 与 BTC 没有任何关系”的证明，而是：在 2021 年至美国现货 ETF 前的冻结定义下，
`T-1` 实时修订没有提供足以独立于最新 NFCI 水平、发布前 VIX 状态和 BTC 自身动量的稳健负向
21 日预测信息。

## 数据与预检

- 154 个 ALFRED 官方 listed vintages 全部绑定；4 个固定 audit vintage 与分块列逐值完全一致。
- 144 个可评估周度样本：2021 era 49 行，2022 至 ETF 前 era 95 行。
- 固定排除：baseline 1 行、技术变更 6 行、真实年末 vintage gap 1 行、跨 era 边界标签 2 行。
- 正/负修订占比为 53.47% / 46.53%，修订 IQR 为 0.02521。
- 标准化设计矩阵条件数 1.791，修订 VIF 1.053；来源、VIX、BTC 控制与标签端点检查全部通过。
- 主运行与独立重演的语义摘要均为
  `194244112e61d7285948c7acaf924cdfdc76527d1273d871116310b02b1ed81b`。

## 冻结结果

`x = revision / 0.05`，所以 `beta_x` 表示 NFCI 向更紧方向修订 0.05 时，未来 21 日 BTC 简单
收益的条件变化。

| 指标 | 结果 | 事前要求 |
|---|---:|---:|
| 主模型 `beta_x` | +0.02126 | <= -0.05 |
| HAC(3) 标准误 | 0.02241 | — |
| HAC(3) t 值 | +0.949 | <= -1.65 |
| HAC p 值 | 0.343 | — |
| 5,000 次联合块 bootstrap P5 | -0.01866 | — |
| bootstrap 中位数 | +0.01945 | — |
| bootstrap P95 | +0.05614 | < 0 |
| 2021 era `beta_x` | +0.01743 | < 0 |
| 2022 至 ETF 前 era `beta_x` | +0.01978 | < 0 |
| 删除最大修订重叠块后 `beta_x` | +0.02618 | <= -0.025 |

Leave-one-action-year-out 系数分别为：删除 2021 后 +0.01978，删除 2022 后 -0.00458，删除
2023 后 +0.01634。方向依赖年份，且仅一个 refit 为负，不能满足“每次均为负”的稳定性门。

## 决策

- gate：`DOES_NOT_SUPPORT_STOP`；六项结果门全部失败。
- 不打开 post-ETF 阶段；不把正系数解释成可交易的反向信号，也不扫描 `±0.05` 阈值或邻近 horizon。
- 不创建策略候选、Demo 计划、资金、订单或产品配置；`product_effects = NONE`。
- 若未来重开，只能以另行冻结、前瞻保存的 NFCI 发布形成新问题，不能重切现有历史。

## 证据身份

- checkpoint SHA-256：`85601746fc29d0bc0ab03db6df4ea9a05dedcdbdda09b23350d5910f69fa733d`
- source manifest SHA-256：`58f38db485849457d622b863e6dd7aded164dd089caf84f5deb8c19cb138985b`
- preflight SHA-256：`3830536da7f036997a9b55e2e62de4b33b20d566304350e5cb51f06d8db1e295`
- pre-result lock SHA-256：`94495157d9f546bfde040d121bcdf654d22e28159a7113787358ca37aeb595f7`
- main result SHA-256：`a05cd129f9ad67fe4a616f188d479ea0f4096fb8e6cce6c44c22c705bae6da92`
- replay SHA-256：`a2cdccd696d7412f83f3a22c0e8e3779ab96ba3a03d75d9becc8b817533e3747`
- gate SHA-256：`33bf45327fca59b2eb206c306a360d68e937b9e334892e809cc719cf36bf42a7`

