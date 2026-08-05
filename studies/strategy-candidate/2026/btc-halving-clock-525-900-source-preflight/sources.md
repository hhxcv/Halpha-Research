# 来源

访问日期均为 2026-07-23。

## 主要来源

1. Josh Molnar, *Bitcoin Runs on a Clock: Why Every Price Indicator Dies and the
   Halving Clock Doesn't*，SSRN 6977940：
   <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6977940>
   - 用途：核对研究主张、周期样本、限制、未来预测与作者自己的结论边界。
   - 限制：2026 年发布；精确规则晚于用于形成参数的历史顶部和底部。

2. 作者公开代码仓库：
   <https://github.com/BitcoinDaily/bitcoin-runs-on-a-clock>
   - 本地只读快照：`tmp/paper-repos/bitcoin-runs-on-a-clock`。
   - 审查提交：`16b1cef90d69a50b308e4d730c84d07d184fdfe6`。
   - 首次完整公开提交：`9ff9f2b`，提交日期 2026-06-21。
   - 用途：核对 `clock_timing_backtest.py`、`clock_timing_adversarial.py`、
     `RESULTS_LOCK.md`、行情 CSV 与仓位端点。
   - 代码许可为 MIT；论文文本另有版权。本研究没有复制外部实现。

3. 作者的周期跟踪页：
   <https://bitcoin-daily.com/cycle/>
   - 用途：核对当前公开的买卖窗口和未来日期表达。
   - 限制：动态网页不是结果前不可变登记，不能替代带时间戳的 checkpoint。

## 审查时固定的外部数据身份

- 外部仓库 Bitstamp 日线 CSV SHA-256：
  `85799DED7D577F5BD3863AA49EFA6470391BD366161AB2ACB4EBE50662CF8D52`。
- 外部代码中的减半日期：
  `2012-11-28`、`2016-07-09`、`2020-05-11`、`2024-04-20`。
- 第四周期行情截止：`2026-06-10`，即 2024 减半后的 day 781。
- 固定 day 525：`2025-09-27`；固定 day 900：`2026-10-07`。

这些身份只用于审计外部结果，不是 Halpha 策略数据 manifest，也没有创建本研究的
市场结果。

## 先验时间边界

作者在 2025-01 的公开视频中曾给出 2025 年 10 月附近卖出的宽泛预测。该材料发生在
2025 顶部前，可支持“减半后约 18 个月关注顶部”的方向先验，但没有固定：

- day 525 的精确卖出端点；
- day 900 的精确买回端点；
- 全现金区间；
- 下一可成交时点；
- 费用、场所、基准和失败门。

因此不能把它追认为完整 `525..900` 规则的事前登记。

