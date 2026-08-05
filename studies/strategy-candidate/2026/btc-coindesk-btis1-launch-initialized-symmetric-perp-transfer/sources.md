# 来源与预结果审查边界

访问日期：`2026-07-24`。本文件在读取本题任一 BTI 路径、仓位、资金费或经济结果前创建。

## 外部规则与概念证据

### CoinDesk

- Trend Indicator Methodology：
  <https://downloads.coindesk.com/cd3/CDI/Trend-Indicator-Methodology.pdf>
- Trend Indicator Return Series Methodology：
  <https://downloads.coindesk.com/cd3/CDI/Trend-Indicator-Return-Series-Methodology.pdf>
- 作用：冻结 180 日 EWMA、四组半衰期、五档指标、工作日再平衡、最大两档变化和零收益现金的
  外部成熟规则。
- 限制：CoinDesk 的正式 BTIS1 是 `0–1x` 现货/现金式配置；本题 `0.5–1.5x` 是预先声明的
  Halpha 对称杠杆迁移，不是 CoinDesk 产品或业绩复制。

### 趋势过滤与杠杆

- Michael Gayed, *Leverage for the Long Run*，SSRN 2741701：
  <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2741701>
- Hurst, Ooi and Pedersen, *A Century of Evidence on Trend-Following Investing*，
  DOI `10.3905/jpm.2017.44.1.015`：
  <https://www.pm-research.com/content/iijpormgmt/44/1/15>
- 作用：外部研究支持“趋势状态用于控制风险敞口”具有跨资产先例。
- 限制：前者使用股票、200 日均线与杠杆 ETF，后者研究跨资产 time-series momentum；
  二者都不证明 BTC、BTI 五档、当前映射或 Binance 永续能够跑赢 BTC B&H。

### 永续合约

- He, Manela, Ross and von Wachter, *Fundamentals of Perpetual Futures*：
  <https://arxiv.org/abs/2212.06888>
- 作用：永续合约通过 funding 把多空现金流和期现偏离联系起来，且可提供无需展期的杠杆敞口。
- 限制：永续不保证与现货收敛，资金费、basis、交易成本与清算风险必须进入账本；理论不能替代
  本题的可执行审查。

## Binance 官方来源

- 公共归档说明与 checksum：
  <https://github.com/binance/binance-public-data>
- USD-M API 文档入口：
  <https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/Introduction>
- Spot kline 字段：
  <https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data>

代码封印后，正式 source preflight 只允许取得以下当前官方对象及各自 `.CHECKSUM`：

1. **Spot signal/benchmark**
   - `data/spot/monthly/klines/BTCUSDT/1h/` 下 `2023-04..2026-06`；
   - `data/spot/daily/klines/BTCUSDT/1h/BTCUSDT-1h-2026-07-01.zip`。
2. **USD-M contract execution**
   - `data/futures/um/monthly/klines/BTCUSDT/1h/` 下 `2023-10..2026-06`；
   - 对应 `2026-07-01` 日对象。
3. **USD-M mark-price ledger/risk**
   - `data/futures/um/monthly/markPriceKlines/BTCUSDT/1h/` 下 `2023-10..2026-06`；
   - 对应 `2026-07-01` 日对象。
4. **USD-M funding**
   - `data/futures/um/monthly/fundingRate/BTCUSDT/` 下 `2023-10..2026-06`；
   - 对应 `2026-07-01` 日对象，必须覆盖终点前最后一次实际消费 funding event。

若任一目录、日对象、checksum、字段或时间覆盖不能由当前官方归档闭合，本题直接
`INSUFFICIENT_EVIDENCE`，不得换成聚合商、网页图表、API 当前快照或估算 funding。

## 消费边界

- Spot reference：动作判定窗口并集所需的每日 15:00 ET `1h` close；
- Spot benchmark：各场景从首次执行到区间终点的每个 exact UTC 小时 open；
- Futures execution：合格动作日的 21:00 ET（base）或 22:00 ET（stress）contract open；
- Mark ledger：各场景从首次执行到终点的每个 exact UTC 小时 mark open/high/low/close；
- Funding：严格位于场景持仓区间内且 `calc_time <= terminal timestamp` 的所有官方行。

实际消费 key 必须唯一、精确、完整、时间单位可确定、OHLC 合法，并按 `kind + UTC timestamp`
唯一绑定到冻结清单中的规范 `source_object`；错误月对象或错误日对象即使含有同一时间戳也必须严格失败。
funding 的时间、间隔和 rate 必须有限且无重复，实际事件还必须保存并校验其 `source_object`。
未消费异常只保留诊断，绝不能替代消费 key。Spot 自 2025 年起微秒时间戳必须按整数位数显式解析，
不能用浮点猜测。`2026-07-01` 的终点 Spot、mark 与可能实际消费的 funding key 只绑定 daily 对象；
终点无 contract 动作，不创建 contract 消费 key，但对应 daily 对象仍属于冻结来源清单。

## 当前来源结论

`GO_TO_INDEPENDENT_PRE_RESULT_REVIEW`

当前已完成 outcome-free 设计、代码、合成自检与语义封印，尚未请求任何对象。不得在独立预结果审查通过之前请求这些对象；
尤其不得先查看 sibling spot 版本的经济结果再修改本题。
