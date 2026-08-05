# BTC DVOL 未来 30 日实现方差：Binance 来源迁移

状态：`DRAFT_BEFORE_SEAL`。

本研究只回答一个冻结的预测问题：在每周一 `00:05 UTC`，把当时保守可得的 Deribit
BTC DVOL 加入固定 HAR-RV 基线，是否能稳定改善从次日开始的未来 30 个完整 UTC 日
BTC 实现方差预测。

这是已停止研究
`../btc-dvol-next-30d-realized-variance` 的 **outcome-free 来源迁移**。旧研究只在来源
预检发现 Coinbase 缺 13 根小时线后停止，没有计算小时收益、实现方差、未来目标、预测
或损失。新版本只把价格源改为 Binance 官方 Spot `BTCUSDT` 小时归档；模型、时钟、
训练窗、评价、门槛和停止规则不变。

## 结论边界

- 最强可能结论：
  `SUPPORTS_WITHIN_SCOPE_FOR_NEXT_30D_VARIANCE_PREDICTION`。
- 它不支持涨跌 Alpha、牛熊转折、价值区间、期权波动溢价、仓位规则、组合收益、
  Demo 或真实交易。
- 只有预测门通过后，才允许另立一个具有期权报价、对冲、资金费、保证金和成本合同的
  策略问题；预测通过本身不计入合格策略数量。

## 唯一变更

| 项目 | 冻结定义 |
|---|---|
| 保持不变 | Deribit DVOL、每周一 `00:05` origin、周日特征、未来 30 个完整日目标、730 日滚动训练、HAR/HAR+DVOL、QLIKE、log-MSE、三等分、8/13 周块 bootstrap、删年门 |
| 旧价格源 | Coinbase Exchange `BTC-USD` 小时 candles；因 13 根缺口停止 |
| 新价格源 | Binance 官方 public-data Spot `BTCUSDT` `1h` ZIP + `.CHECKSUM` |
| 固定对象 | `2021-03..2026-06` 共 64 个月档；`2026-07-01..21` 共 21 个日档 |
| 固定消费区间 | `2021-03-31T23:00:00Z` 至 `2026-07-21T23:00:00Z` |
| 缺失策略 | 任一对象、checksum、小时、字段或 OHLC 结构失败即停止；不插值、不换源 |

在创建本目录前，只对上述 85 个 `.CHECKSUM` URL 做了 HTTP HEAD 可达性检查：
`85/85` 返回 200。没有读取 ZIP、价格或数值结果。

## 固定执行顺序

```powershell
python study.py self-check
python study.py seal
python study.py fetch
python study.py preflight
python study.py lock
python study.py analyze
python study.py replay
python study.py qualify
```

- `seal` 绑定本目录四个语义文件和旧 DVOL 依赖身份。
- `fetch` 在 Git 外全新目录原子获取 85 个 ZIP 与 checksum；任一失败清理临时树。
- `preflight` 只检查来源、字段与小时网格，禁止计算收益或目标。
- `lock` 在首次数值计算前绑定代码、来源、预检和运行环境。
- `analyze` 才能首次计算方差目标、预测与损失。
- `replay` 使用独立的 Binance CSV 读取路径重建相同输入，再重算；它是
  `csv.reader` 与 `pandas.read_csv` 的 parser cross-check，ZIP、时间归一化、frame
  构造和冻结模型仍共享，不冒充独立研究复现。
- `qualify` 要求 main/replay 核心结果一致并逐项执行冻结门。

外部 raw root 固定为：

```text
${HALPHA_RESEARCH_DATA_ROOT}/
btc-dvol-next-30d-realized-variance-binance-source-transfer/2026-07-24-v1
```

旧研究已校验的 DVOL 原始页不复制、不重取；本研究绑定旧 manifest、preflight、checkpoint、
实现文件及每页 SHA-256，并在每次运行时重新核验字节身份。这样只改变价格来源，不把
同一 DVOL 历史重新采样为新的选择自由度。

## 停止规则

- 来源或身份失败：`CANNOT_DETERMINE_STOP`。
- 结构/覆盖不足：`INSUFFICIENT_EVIDENCE_STOP`。
- 任一预测或稳健性门失败：`DOES_NOT_SUPPORT_STOP`。
- 不得以其他 venue、日频 DVOL、不同窗口、GARCH、非线性、阈值或策略收益救援。
