# 来源

访问日期：`2026-07-24`。

## 论文

- Kai-Yuan Chen, Kai-Hsin Chen, Jyh-Shing Roger Jang,
  *Dynamic Grid Trading Strategy: From Zero Expectation to Market Outperformance*：
  <https://arxiv.org/abs/2506.11921>
- arXiv v1 提交：`2025-06-13`
- 论文自述样本：BTC、ETH minute data，`2021-01..2024-07`
- 论文主张：DGT 通过越界后动态重置网格改善传统网格的近零期望，并在 IRR/风险控制上超过
  traditional grid 与 B&H。

适用限制：7 页论文和图示不能唯一确定现实成交账本，也没有独立样本外或发布后证据。

## 作者代码

- 仓库：<https://github.com/colachenkc/Dynamic-Grid-Trading>
- 早期审查 commit：`4659510`，`2024-09-10`
- 当前 README 配置示例：BTCUSDT Spot、`2021-01-01..2024-07-31`、grid sizes、half levels、
  principal 100、fee `0.0008`。

只读审查发现：

- 早期实现使用确定的 `Open -> Low -> High -> Close` bar 内路径；
- 参数网格为 8×5；
- 论文发布后 `2025-12-11/12` 有显著重构和 profit-accounting 修复；
- 当前 HEAD 的 `handle_down_break` / `settle_last_grid_segment` 调用与签名不闭合。

代码历史说明作者在修正重要语义，不能把不同 commit 的规则、代码和论文图拼成一个已验证策略。

## 数据与执行

- Binance Public Data：<https://github.com/binance/binance-public-data>
- 论文/代码的 minute OHLC 只能提供 bar 聚合，不提供挂单排队、历史可成交 BBO、部分成交或
  同分钟真实路径。
- 代码费用取 OKX maker，和 Binance 数据场所不一致；费率页也不能回填历史成交概率与队列。

## 可重新开启的必要新证据

同时满足才可重开：

1. 作者冻结一个可运行版本及 commit，并发布从论文输入到表格的确定性重演；
2. 明确同 bar 多次穿格、成交优先级、库存、现金、外部本金、费用和期末结算；
3. 使用同一场所的历史 BBO/订单级或足以保守证明成交的来源；
4. 在不参与参数选择的后续区间，按一个预先固定参数超过 1x BTC B&H；
5. 提供完整成本、分期、最大回撤、资金占用和补本金统计。

