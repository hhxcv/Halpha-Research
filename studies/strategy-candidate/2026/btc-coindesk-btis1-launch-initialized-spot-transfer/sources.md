# 来源、父项证据与预结果来源审查

访问日期：`2026-07-24`。本文件在读取本题任何 Binance BTI 路径、配置、交易或经济结果前冻结。

## 父项失败与血缘

- 父项：
  [`../btc-coindesk-btis1-spot-allocation-transfer/`](../btc-coindesk-btis1-spot-allocation-transfer/)
- 父项结果：
  [`result.md`](../btc-coindesk-btis1-spot-allocation-transfer/result.md)
- 父项封印：
  [`seal.json`](../btc-coindesk-btis1-spot-allocation-transfer/seal.json)
- 父项 `semantic_digest`：
  `184f9278f1cd0cafe72f0216f99dacb0252cb4f38c6b7c0ff67090dd04a13bad`

父项只揭示了官方源对象中 2017–2018 年的结构异常；未计算 BTI 路径、配置、交易、收益、回撤或
相对 B&H。本题保留同一 `candidate_family_id`，只把 source/warmup 与 applied 初始化改为
外部规则发布后可成立的最短边界。父项的异常不是本题的经济证据，也不从父项复制任何市场值。

## CoinDesk Trend Indicator Methodology

- 官方当前方法：
  <https://downloads.coindesk.com/cd3/CDI/Trend-Indicator-Methodology.pdf>
- 适用内容：
  - BTI 于 2023-04-13 发布；
  - 每天约 16:10 ET 计算，使用 16:00 ET underlying 参考价；
  - 最近 180 个观察；
  - 半衰期交叉为 1/5、2.5/10、5/20、10/40 日；
  - 短均线大于等于长均线为 +1，否则 -1；
  - 输出为五档 `-1/-0.5/0/0.5/1`。
- 2026-06-28 方法变化：
  - 之前 BTI underlying 为 CoinDesk Bitcoin Price Index（XBX）；
  - 之后为 CoinDesk Bitcoin Benchmark Rate；
  - 官方将其列为非重大变更。
- 对本题的限制：
  本题用 Binance Spot 参考价，不复制任一 underlying；上述公式只约束规则，不能把正式 BTI
  点位或历史业绩移植到本题。

## CoinDesk Trend Indicator Return Series Methodology

- 官方当前方法：
  <https://downloads.coindesk.com/cd3/CDI/Trend-Indicator-Return-Series-Methodology.pdf>
- BTIS1 固定参数：
  - launch date `2023-10-13`；
  - primary constituent XBX、secondary `CASHIDX`（零收益）；
  - 周一至周五且排除 U.S. Bank Holidays；
  - 20:00 ET 再平衡，Trend Indicator Lag 0；
  - Max Indicator Change 2；
  - `1/0.5/0/-0.5/-1` 映射到 `100/75/50/25/0%`；
  - applied 不变时跳过再平衡。
- 适用方式：
  直接冻结配置语义；不使用 CoinDesk 的指数点位、回填历史或历史 applied 状态。
- 未解决差距：
  方法没有规定“一个外部场所迁移在首个可执行日如何初始化 applied 状态”。本题把首日
  `applied=当天 raw BTI` 作为显式迁移规则，而不是声称这是 BTIS1 的历史状态。

## SEC 独立公开材料

- Global X Bitcoin Trend Strategy ETF prospectus：
  <https://www.sec.gov/Archives/edgar/data/1432353/000143235324000225/a497k-bitcointrendstrategy.htm>
- 作用：
  独立说明五档趋势配置、反复翻转、滞后和换手风险已经公开。
- 不适用：
  该产品使用 CME futures/T-bill，不是 Binance Spot；其产品表现不能证明本题经济有效。

## Federal Reserve 闭行日

- Federal Reserve Board K.8：
  <https://www.federalreserve.gov/aboutthefed/k8.htm>
- Federal Reserve Financial Services holiday schedule：
  <https://www.frbservices.org/about/holiday-schedules/>
- 本题代理：
  使用 Federal Reserve 标准闭行日的机械规则，不添加临时或地方银行假日。
- 限制：
  CoinDesk 没有把 “U.S. Bank Holidays” 唯一绑定到该日历，所以该选择进一步确认本题只做
  规则级迁移，不做 BTIS1 点位复制。

## Binance 官方小时归档

- 官方公共数据仓库：
  <https://github.com/binance/binance-public-data>
- 官方 Spot kline 字段：
  <https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data>
- 冻结对象：
  - `data/spot/monthly/klines/BTCUSDT/1h/` 下 `2023-04` 至 `2026-06` 的每个 ZIP
    与 `.CHECKSUM`；
  - `data/spot/daily/klines/BTCUSDT/1h/BTCUSDT-1h-2026-07-01.zip`
    与 `.CHECKSUM`，这是取得纽约 2026-06-30 终点 21:00/22:00 ET bar 的必需独立对象。
- 时间戳：
  Binance 说明自 2025-01-01 起 Spot 归档时间戳从毫秒改为微秒；解析器按量级做精确整数转换，
  不用浮点时间换算。
- Git 外缓存：
  默认位于
  `${HALPHA_RESEARCH_DATA_ROOT}/btc-coindesk-btis1-launch-initialized-spot-transfer/`；
  ZIP、checksum、响应身份、UTC 获取时间与 SHA-256 不进入 Git。

## 严格消费与诊断边界

前置检查先按官方 checksum 和当前字节重算完整对象身份，再扫描 CSV：

- 只对公式、动作判定或日频盯市实际消费的 exact UTC open key 强制唯一、精确小时、
  一小时 close-time 和有效 OHLC；
- 落在消费小时但不是精确整点的行视为消费 key 非精确并停止；
- 任一消费 key 缺失或重复停止；
- 其他未消费行的非整点、重复、短行、非法 OHLC 或 close-time 只计数并保留少量诊断样本，
  不替换消费 key，也不导致前置检查失败；
- 不插值、前值填充、重采样、换源或借用未来 bar。

这条边界不是在父项结果后忽略不利经济证据：父项从未计算经济结果。它只让源质量门与新题
实际消费集合一致，并保留其他官方源异常供审计。

## 三方与自研边界

成熟能力直接复用 CoinDesk 已发布规则、Federal Reserve 官方日历规则来源与 Binance 官方归档。
代码使用 Python 标准库的 `zoneinfo`、`csv`、`zipfile`、`hashlib`、`urllib`；Windows 所需的
IANA 时区数据库直接复用现有 `research/requirements.txt` 已锁定的 `tzdata==2026.3`。不新增大型
指标库、日历包、回测框架、数据库或产品依赖。问题特有代码只保留固定公式、五档状态、成本账本和证据门。

## 当前来源结论

`GO_TO_INDEPENDENT_PRE_RESULT_REVIEW`

该结论只表示问题、来源边界和代码可供独立预结果审查。当前没有下载本题对象、运行真实
`preflight`、解析 BTI 路径或计算任何经济结果。独立审查至少要确认：

1. 发布后初始化是否仍然忠实标注为迁移规则而非 BTIS1 历史复制；
2. 实际消费 key 集合是否与公式、动作和盯市代码完全一致；
3. 2026-07-01 terminal 对象是否被强制绑定；
4. 父项八项经济门与 `EARLY`/`LATE` 边界是否逐字义保持；
5. 未消费异常只诊断的实现是否不会掩盖消费 key 缺失、重复或非精确。
