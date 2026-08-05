# 来源与审查

## 主来源

- Giacomo De Nicola, “On the Intraday Behavior of Bitcoin,” *Ledger* 6 (2021).
  DOI: <https://doi.org/10.5195/ledger.2021.213>
- 期刊页面与开放 PDF：
  <https://ledgerjournal.org/ojs/ledger/article/view/213>
  <https://ledgerjournal.org/ojs/ledger/article/download/213/212/1232>

论文直接报告：

- 2015 年 3 月至 2018 年 6 月 Bitstamp 样本；
- 1h、2h、4h 一阶自相关分别约为 `-0.0557`、`-0.0858`、`-0.0564`；
- 大幅涨跌后，下一等长周期的反向收益幅度更大；
- 简单策略在前一周期下跌后做多、上涨后做空，并持有一个等长周期。

## 数据与选择限制

- 数据引自论文参考文献中的 Kaggle “Bitcoin Historical Data”，不是交易场所不可变官方归档。
- 原始一分钟缺口被前向填充；这会把无交易/缺失与零收益混合，且不能重建盘口。
- 论文跨七个时间尺度和多个 sigma 阈值展示结果；没有为当前问题提供唯一、事前固定的周期与
  冲击阈值。
- sigma 由完整研究样本估计，不是逐时点扩展或滚动可用估计。
- 论文展示的是 gross retrospective strategy；对费用的讨论不是逐笔真实成本账本。
- 作者结论本身要求在其他时间段和交易所继续检验。

## 当前项目内的独立反证

- `research/studies/legacy/2026/ethusdt-2h-extreme-reversal/README.md`

该项目证据不能直接否定 BTC，但能否定“相邻资产/场所自然复制即可”的默认假设，也提高了在已见
BTC 历史上再挑周期、阈值或退出长度的选择风险。

