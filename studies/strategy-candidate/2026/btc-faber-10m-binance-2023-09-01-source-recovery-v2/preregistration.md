# 预注册

```yaml
fixed_at: 2026-07-24
question_status: FROZEN_BEFORE_TWO_ACQUISITION_HASH_PROBE
trial_count: 1
acquisition_rounds: 2
csv_rows_parsed: 0
market_price_outcomes: UNOPENED
strategy_outcomes: UNOPENED
```

## 唯一允许的来源

```text
https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2023-09-01.zip
https://data.binance.vision/data/spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-2023-09-01.zip.CHECKSUM
```

每轮先获取 CHECKSUM，再把 ZIP 流式写入系统临时文件并计算 SHA-256。脚本验证：

1. HTTP 200；
2. CHECKSUM 首 token 是 64 位十六进制 SHA-256；
3. ZIP 只有
   `BTCUSDT-1m-2023-09-01.csv` 一个 member；
4. ZIP central directory 与完整 CRC 通过；
5. ZIP 当前 SHA 等于同轮官方 checksum；
6. 两轮官方 checksum 相同；
7. 两轮 ZIP SHA 和字节数相同。

ZIP 临时文件在每轮完成或失败后删除；study 内只保存 checksum 原始小文件和
metadata/hash manifest，不保存或解析 CSV 内容。

## 结论映射

- 全部通过：
  `PASS_TO_SEPARATELY_SEALED_FULL_SOURCE_V2_ONLY`
- 任一失败：
  `CANNOT_DETERMINE_SOURCE_BYTES_STILL_UNSTABLE_OR_INCONSISTENT`

通过不允许直接重跑父研究。完整 v2 必须另立目录，重新绑定语义文件、来源对象集合、
独立审查、seal、fetch、preflight、lock、analyze、replay 与 qualify。策略规则、成本
和经济门不得因本预检改变。

## 既有暴露与禁止救援

已知父研究在 2026-07-23T21:06:58Z 观察到同一对象 checksum mismatch；失败前仅做
来源完整性读取，未生成信号或收益。

禁止：

- 增加第三轮或改变请求顺序来挑选通过快照；
- 使用镜像、GitHub、其他交易所或邻近日期；
- 忽略官方 checksum、只接受 ZIP 自身 CRC；
- 解析 CSV、查看价格或运行父研究；
- 因通过而宣称策略支持、创建 Demo、账户、资金或订单动作。
