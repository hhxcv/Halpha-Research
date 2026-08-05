# 来源与对象合同

访问日期：`2026-07-24`。规则来源和 BTC-specific 证据沿用保留的
`btc-predetermined-monthly-trend-long-cash-source-preflight/sources.md`；本文件只补足
实现实际依赖的原始规则、官方对象和传输语义。

本目录是全新来源尝试 v2。v1 的
[`fetch_failure.json`](../btc-faber-10m-monthly-long-cash/evidence/fetch_failure.json)
保持 `CANNOT_DETERMINE`；v2 仅因
[`source-recovery-manifest.json`](../btc-faber-10m-binance-2023-09-01-source-recovery-v2/evidence/source-recovery-manifest.json)
在不解析 CSV 行的前提下证明原失败对象两轮均与官方 CHECKSUM 一致而获准建立。全量
203 对对象仍必须从头获取和校验。

## 规则与证据来源

| 来源 | 固定事实 | 本实现边界 |
|---|---|---|
| Mebane T. Faber, [Journal of Wealth Management 正式页](https://www.pm-research.com/content/iijwealthmgmt/9/4/69), Spring 2007, DOI `10.3905/jwm.2007.674809` | 正式发表身份、卷期和页码 | 规则在 BTC genesis 前公开，但这不使今天的 BTC 历史成为 untouched OOS |
| Faber, [作者托管 working paper/更新版](https://mebfaber.com/wp-content/uploads/2016/05/SSRN-id962461.pdf) | 月价格高于包含当月的 10 月 SMA 时持有风险资产，低于时现金；原文用月末同 close 和 T-bill 现金，并排除核心回报中的税、佣金、滑点 | 保留唯一 10M 逻辑；为避免同 close 前视，固定改成下一月 `00:01Z`；现金改为零收益 USDT，加入 15/30bp 成本 |
| Moskowitz, Ooi, Pedersen, [Time Series Momentum 作者稿](https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf), JFE 2012, DOI `10.1016/j.jfineco.2011.11.003` | 12 月符号、long/short futures、逆波动率组合 | 只作排除对照；晚于 BTC genesis 且机制不等同 1x spot long/cash |
| Hudson & Urquhart, [Technical Trading and Cryptocurrencies](https://link.springer.com/article/10.1007/s10479-019-03357-1), DOI `10.1007/s10479-019-03357-1` | 大规模技术规则搜索中只有小比例绝对超过 B&H，BTC 样本外没有可预测性证据 | 支持严格绝对 B&H 门和禁止近邻搜索 |
| Deprez & Frömmel, [Ghent University accepted manuscript](https://backoffice.biblio.ugent.be/download/01HY3C3S169G1N6QNYR55NZMFB/01HY60XZGZYHNQ6188MSVJT0SG), DOI `10.1016/j.iref.2024.05.003` | 75,360 条规则、FDR、现实成本和样本外检查；主要优势偏风险收益 | 强化选择偏差约束；不能用 risk-adjusted 指标替代绝对终值 |
| Detzel et al., [作者稿](https://apps.olin.wustl.edu/faculty/liuh/Papers/Bitcoin_Predictability.pdf), DOI `10.1111/fima.12310` | BTC 周尺度 MA ratio 的 alpha、Sharpe/效用和 break-even cost 证据 | 不是本实现的 10 自然月、next-month `00:01` 或严格绝对终值复制 |

## Binance 第一方资料

| 官方资料 | 可核对事实 | 本实现 |
|---|---|---|
| Binance [`binance-public-data`](https://github.com/binance/binance-public-data) | `data.binance.vision` 提供 spot daily/monthly kline ZIP 与 `.CHECKSUM`；档案可能修订；2025-01-01 起时间戳存在微秒迁移 | 保存 exact bytes、官方 checksum、本地 SHA-256、URL 和获取时间；逐行处理 ms/µs，不把事后档案称作历史 PIT |
| Binance Spot API [`Kline/Candlestick data`](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data) | kline 由 open time 唯一标识，含 open/high/low/close、close time、volume 等 12 个归档字段；默认 UTC | 冻结 12 列 schema、UTC open grid 和唯一 key；REST API 不作为缺口替代源 |
| Binance Spot API [Commission FAQ](https://github.com/binance/binance-spot-api-docs/blob/master/faqs/commission_faq.md) | 实际 standard/tax/special commission 依账户和时点而变，示例不是历史账户费率 | 15/30bp 是预注册研究成本，不声称为官方历史实收 |
| Binance Spot API [Filters](https://github.com/binance/binance-spot-api-docs/blob/master/filters.md) | `LOT_SIZE`、`MIN_NOTIONAL`/`NOTIONAL` 等约束真实订单 | 单位财富研究不证明任意账户规模可执行；真实执行需另行授权和当时过滤器检查 |

## 唯一官方对象集合

根 URL：`https://data.binance.vision/data`

### 月度打包的 spot `1d`

```text
spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-YYYY-MM.zip
spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-YYYY-MM.zip.CHECKSUM
```

- key：`2017-09` 至 `2026-06`，含首尾，共 106 ZIP + 106 CHECKSUM。
- 每个 ZIP 唯一 member：`BTCUSDT-1d-YYYY-MM.csv`。
- 每月必须恰有该 UTC 月的每一天，按 `00:00Z` 严格递增，无缺失、重复或额外行。
- 最后一日 close 是该月 `C_m`；评价期间每日 low、close 用于固定 MDD 路径。

### 每月首日的 spot `1m`

```text
spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-YYYY-MM-01.zip
spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-YYYY-MM-01.zip.CHECKSUM
```

- key：每月首日 `2018-07-01` 至 `2026-07-01`，含首尾，共 97 ZIP + 97 CHECKSUM。
- 每个 ZIP 唯一 member：`BTCUSDT-1m-YYYY-MM-01.csv`。
- 每个对象必须恰有 1440 个 UTC 分钟，从 `00:00` 到 `23:59`，无缺失、重复或额外行。
- 固定消费 row 0 第 4 列 `low` 作为 `00:00:00–00:00:59` 的执行前风险点、row 1 第 2 列
  `open` 作为 `00:01:00Z` 执行价，以及 rows 1..1439 第 4 列 `low` 的最小值作为执行后
  首日风险点。缺失时不得用邻近分钟、日线 open/low 或 API 补值。

总计固定为 203 ZIP + 203 CHECKSUM = 406 个保留对象。对象列表由 `study.py` 按闭区间
算法生成并计算 `source_contract_digest`；fetch manifest 再绑定每个对象的
`path,url,size,current-byte SHA-256`。preflight、analyze、replay、qualify 每次都从
当前字节重算，不信任早先摘要。

## CSV、时间戳与价格完整性

- 行必须严格 12 列，无 header。
- open/close time 只接受十进制 epoch 毫秒或微秒；同一行两者单位一致。
- open time 必须精确命中该对象的日/分钟 UTC 网格；close time 必须等于下一网格点减去
  1 个本行时间戳单位。
- OHLC 必须有限且严格为正，`low <= open,close <= high`；volume、quote volume、
  trade count、taker volumes 和 ignore 字段必须是有限非负值。
- 除仅用于终点清算且没有 `2026-07` 日线对象的最后 key 外，每个 `00:01` open 必须落在
  同一 UTC 日的官方 `1d` low/high 内，且 `min(minute-0 low, post-action low)` 必须严格
  等于同日 `1d` low，否则视为跨对象身份不一致。
- ZIP 只能有唯一预定 member、CRC 必须通过，member 不得为空或异常膨胀。
- 任何 key 只能由冻结路径中的唯一对象提供；actual binding digest 同时绑定对象路径、
  归档 SHA-256、规范 UTC key，以及 minute-0 low、row-1 execution open 和
  rows-1..1439 post-action-low reduction 的精确行列范围。

## 传输、原子性与修订边界

`fetch` 不接受既有 data root。它在目标外部 data root 的父目录中新建 `.fetch-*` 临时目录，
逐个先取 CHECKSUM、再取 ZIP，校验官方 SHA-256 和 ZIP 后才写入；全部 406 个对象及
manifest 复核完成后才把临时目录原子改名为所指定的完整 `data-root`。失败时只清理已验证属于当前
目标父目录且名称以 `.fetch-` 开头的临时目录。

有界重试明确包括 `ConnectionError` 与 `http.client.IncompleteRead`，也覆盖
`RemoteDisconnected`、连接重置、timeout、`URLError`、429 和 5xx；每次请求前节流
0.5 秒，最多五次。非 429 的 4xx、redirect、空 body、checksum/schema/source mismatch
不是传输异常，立即停止。

官方档案可以后续修订。因此结果只对 fetch manifest 保存的这次官方快照可重放，不是
historical point-in-time 声明；文件变化会改变 source identity 并使后续命令拒绝旧 lock。

## replay 独立读取边界

primary 与 replay 只共享不可变对象常量、seal/review 和当前 fetch manifest/checksum
复核，并共享 canonical JSON/Decimal 格式、冻结常量和 dataclass。replay 必须另行从每个
当前 ZIP raw byte 开始，使用不同的 ZIP/CSV 解码、epoch ms/µs、Decimal、12 列 schema
和 UTC grid 验证函数生成独立 `MarketData`；随后用不同的 monthly-close、10M SMA 和
action-ledger 函数生成信号，并独立实现期间/行动映射、执行价/首日风险访问、MDD、权益
路径 digest、scenario 汇总、经济门和完整 core 结论。它不得调用 primary 的 parser、
source scan、signal ledger、风险/路径计算、scenario、gate 或 core。内嵌 synthetic
自检同时检查 replay 关键函数的 `co_names` 和 AST 直接调用，并精确比较两条路径的 source
binding、ledger、动作、switch、权益路径 digest、终值、相对 B&H、MDD、gate inputs、
gate outputs 与 final core canonical digest。
