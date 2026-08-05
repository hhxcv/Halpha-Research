# 尝试记录

## 2026-07-23：预结果设计

- 扫描 Halpha 既有 BTC predictive / strategy-candidate 研究；没有发现以 Binance Spot 日频 taker buy/sell quote-volume 对数比、固定下一 UTC 会话收益为目标的同义问题。
- 初始想法曾使用有界比例 `2*taker_buy_quote_volume/quote_volume-1` 并预期正向延续；在任何 checkpoint、取数或 outcome 前，直接核对 Anastasopoulos et al.（2026）后废弃。
- 随后核对 Makarov & Schoar（2020）原文与 Anastasopoulos et al.（2026）全文，确认方向先验实质混合：前者不含 Binance 的多交易所 BTC 公共 signed-volume 首滞后为负，后者控制 lagged return 后的跨币种 world order flow 为正；简单线性 OOS 经常失败。最终草案改为：
  - `OF=log(taker_buy_quote_volume)-log(quote_volume-taker_buy_quote_volume)`；
  - 控制同日收益与成交额变化；
  - development 只发现一次 OLS/LAD 共识 sign，后两段锁定复现；
  - OLS/LAD 失败即停止，禁止 ML、改符号或改滞后救援。
- 仅创建文档、未 seal 的 checkpoint 草案和执行骨架。没有下载、读取、绘图或统计任何真实市场时序；没有创建结果文件。
- 允许的验证仅为 `py_compile` 和完全合成的 `self-check`。

## 2026-07-23：独立审查与封存

- 结果前独立审查未发现目标泄漏、隐含阶段穿透、结果后方向选择或阻断性数据身份问题；三阶段、OLS/LAD、月度拟合覆盖、paired moving-block bootstrap 与逐年删除门保持不变。
- 审查指出 Binance kline 第 12 列 `ignore` 尚未做有限值解析。该列不参与特征或目标；在封存前补充 `Decimal` 有限值校验，不改变研究问题、模型或 gate。
- 使用声明依赖版本 `numpy 2.4.6`、`pandas 3.0.3`、`statsmodels 0.14.6` 重跑合成自检，通过；bootstrap replay digest 为 `35fd3044f86de49e2aac09bdf49810a743e6b6e1d3f45b214b7776f0e16e9839`。默认系统 Python 缺少 `statsmodels` 的一次启动失败不接触市场数据，也不属于研究结果。
- 确认专用数据根不存在、无 source/outcome/partial artifact 后执行 `seal-checkpoint`；checkpoint canonical digest 为 `7df41bdf5a2c88f487f750adbbc9144e0c2761af00b0ffd1e24c13dced0bcb76`。此后只允许向本日志尾部追加，不允许改变冻结语义。

## 2026-07-23：第一阶段来源预检停止

- `fetch --phase phase_1_2020_2021` 下载或复用 `2017-08` 至 `2021-12` 的 Spot BTCUSDT `1d`/`1h` 月归档，共 106 个 ZIP；全部通过相邻官方 `.CHECKSUM`。manifest 文件 SHA-256 为 `44ab218ced950f923a3842cf184f98390c10a1a73305cf6586dedcbd643c5dbf`。
- `prepare-phase` 在写入 preflight、model input 或 pre-result lock 之前，按冻结的全连续规则停止：官方 `1h` 序列存在 28 个相邻 open-time 非一小时间隔。26 个整小时缺口合计缺少 94 个小时，另有 2 个非整点间隔，围绕 2018-02-08 至 2018-02-11 的官方停盘/恢复片段。
- 诊断只枚举时间戳，没有计算特征、目标、loss、系数或收益。固定 gap-list SHA-256 为 `86c26300de62f2f6850b00221011e38cdd2bfac4d09417e1932b406ec7dbea38`；首个异常为 `2017-09-06 15:00 -> 23:00 UTC`，最后一个为 `2021-09-29 06:00 -> 09:00 UTC`。
- 冻结协议明确要求 `1h` 全连续、不得填补、插值或 REST 修补。故本题结论为 `CANNOT_DETERMINE`，没有运行 phase 1 模型，不启封 phase 2/3，也不改变目标时段或数据完整性门进行救援。
