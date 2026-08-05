# 来源与预检

访问截止：`2026-07-23`。本文件在取得 Binance 迁移信号或收益前冻结。

## CoinDesk Trend Indicator Methodology

- 官方当前方法：
  <https://downloads.coindesk.com/cd3/CDI/Trend-Indicator-Methodology.pdf>
- 初始版本日期：2023-03-13；BTI launch：2023-04-13。
- 当前 revision history 只列 2024、2025 年年度 minor edits/clarifications，以及
  2026-06-28 后 XBX 向 CoinDesk Bitcoin Benchmark Rate 的输入身份切换；四组半衰期、
  180 日窗口和五档计算没有列为变更。
- 官方公式固定：
  - 180 个最近日观察；
  - 半衰期交叉 1/5、2.5/10、5/20、10/40 日；
  - `lambda=0.5^(1/h)`，固定窗口归一化；
  - 短均线 `>=` 长均线为 +1，否则 -1；
  - 每日约 16:10 ET 计算。

## CoinDesk Trend Indicator Return Series Methodology

- 官方当前方法：
  <https://downloads.coindesk.com/cd3/CDI/Trend-Indicator-Return-Series-Methodology.pdf>
- TIRS family 初始版本：2023-10-12；BTIS1 launch：2023-10-13；base date：
  2018-01-01。
- BTIS1 参数表明确：
  - Primary `XBX`；
  - Secondary `CASHIDX`，固定 1,000、无收益；
  - 周一至周五，排除 U.S. Bank Holidays；
  - 20:00 ET 再平衡；
  - Trend Indicator Lag 0；
  - Max Indicator Change 2；
  - `1/0.5/0/-0.5/-1` 对应 `100/75/50/25/0%`。
- 方法还规定应用信号与上次相同则跳过再平衡，并解释最大信号变化是“档位数”而非数值绝对值。
- revision history 记录 2024、2025、2026 为 minor edits/clarifications，没有列出 BTIS1
  参数变更。

## SEC 独立披露

- Global X Bitcoin Trend Strategy ETF 的 SEC prospectus：
  <https://www.sec.gov/Archives/edgar/data/1432353/000143235324000225/a497k-bitcointrendstrategy.htm>
- SEC 文件独立列出同一五档映射：100%、75%、50%、25%、0%，并披露趋势识别滞后、
  反复翻转、特定期间敏感和高换手等风险。
- 该产品使用 CME futures 与 T-bill，不是本题的 Spot 迁移；这里只用于核验五档经济语义已经
  对外公开，不使用产品收益证明本题可盈利。

## CoinDesk 自身历史宣传的限制

- BTI brochure/tearsheet：
  <https://downloads.coindesk.com/cd3/CDI/Bitcoin-Trend-Indicator-Tearsheet.pdf>
- 文件展示 BTC/现金动态配置并说明周频示例是 gross of fees。它使用已知 2018–2025 历史，
  不能作为发布后、成本后、绝对超过 1x BTC 的证据。
- BTIUSF factsheet 截至 2024-02-29 的多段年化收益多数低于 XBX；它至少说明风险控制与绝对
  B&H 超额不是同一目标，也支持本题必须使用更强基准。

## 美国银行假日

- Federal Reserve Board K.8：
  <https://www.federalreserve.gov/aboutthefed/k8.htm>
- Federal Reserve Financial Services holiday schedule：
  <https://www.frbservices.org/about/holiday-schedules/>
- 迁移使用 Federal Reserve 标准闭行日作为 CoinDesk “U.S. Bank Holidays”的可审计代理：
  New Year、MLK、Washington’s Birthday、Memorial、自 2021 年起的 Juneteenth、Independence、Labor、
  Columbus、Veterans、Thanksgiving、Christmas；固定节日落周日则周一闭行，落周六时
  Reserve Banks 不在周五补休。规则机械生成并在结果前封印。

CoinDesk 没有在公开方法中把 “U.S. Bank Holidays” 唯一链接到某一日历，因此即使公式结果
通过，本项代理边界仍限制为规则级迁移，不能称点位复制。

## Binance 数据

- 官方公共归档与字段：
  <https://github.com/binance/binance-public-data>
- 官方 Spot kline API 字段：
  <https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data>
- 使用 `data.binance.vision/data/spot/monthly/klines/BTCUSDT/1h/`，
  2017-08 至 2026-06；每个 ZIP 必须同时取得并验证官方 `.CHECKSUM`。
- 2026-06-30 的 21:00/22:00 ET 期末价格位于 2026-07-01 UTC，额外取得官方
  `data/spot/daily/klines/BTCUSDT/1h/BTCUSDT-1h-2026-07-01.zip` 及 checksum；
  该对象只补齐固定期末本地时点，不扩展评价日期。解析器对 02:00 UTC 之后的行只需 ZIP
  封装已完成读取；不会解析 OHLC、生成参考价、信号、收益或诊断，避免把同一物理对象内的
  后续本地日期当作评价证据。
- 原始 ZIP、checksum、响应身份、UTC 取得时间和 SHA-256 只保存在 Git 外
  `${HALPHA_RESEARCH_DATA_ROOT}/`。
- 官方说明 2025-01-01 起 Spot 归档时间戳由毫秒变为微秒；解析器按量级识别后还原唯一 UTC。
- 任何所需 16:00 ET 参考 close、21:00/22:00 ET 执行 open、连续日历参考价、重复、非法
  OHLC 或 checksum 缺陷均失败；不插值、不换源、不借未来 bar。

## 三方与自研边界

外部核心能力直接采用 CoinDesk 已发布规则和 Binance 官方数据；Python 标准库的 `zoneinfo`、
`csv`、`zipfile`、`hashlib` 与 `urllib` 足以完成时区、数据身份和公式重演。问题特有代码只保留
六条固定 EWMA、五档约束、部分仓位成本账本和证据门，不引入新指标库、日历包、回测框架、
数据库或产品依赖。

## 预检结论

`GO_TO_SEAL`

公式、仓位、最大变化、时点、连续官方市场数据和绝对 B&H 门可以在结果前唯一冻结。XBX→Binance
和未唯一指明的 bank-holiday 日历是明示迁移，不用结果选择代理。若必要数据或时钟不能闭合，
停止为 `INSUFFICIENT_EVIDENCE`。
