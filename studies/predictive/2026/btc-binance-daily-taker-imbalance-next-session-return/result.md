# BTCUSDT 日频主动订单流预测：结构预检结果

**结论：`CANNOT_DETERMINE`。**

本结论不是订单流假设的经济否证。研究在第一阶段任何模型、系数、预测误差或收益被计算之前，因官方小时归档不满足预注册的数据完整性合同而停止。

## 已完成的证据

- checkpoint 已在任何市场下载前封存；canonical digest：`7df41bdf5a2c88f487f750adbbc9144e0c2761af00b0ffd1e24c13dced0bcb76`。
- 第一阶段包含 `2017-08` 至 `2021-12` 的 Binance Spot BTCUSDT `1d` 与 `1h` 月归档，共 106 个 ZIP；每个 ZIP 均与相邻官方 `.CHECKSUM` 一致。
- source manifest SHA-256：`44ab218ced950f923a3842cf184f98390c10a1a73305cf6586dedcbd643c5dbf`。

## 停止原因

冻结协议要求 `1h` 从上市后首个实际小时起连续，且禁止填补、插值或 REST 修补。实际官方序列发现：

- 28 个相邻 open-time 间隔不等于一小时；
- 其中 26 个为整小时缺口，合计缺少 94 个小时；
- 另有 2 个非整点间隔，出现在 2018-02-08 至 2018-02-11 的停盘/恢复片段；
- 首个异常为 `2017-09-06 15:00 -> 23:00 UTC`，最后一个为 `2021-09-29 06:00 -> 09:00 UTC`；
- 完整时间戳 gap list 的 canonical JSON SHA-256 为 `86c26300de62f2f6850b00221011e38cdd2bfac4d09417e1932b406ec7dbea38`。

Binance 官方 public-data issue 列表也包含 [BTCUSDT `2018-06-26` 历史缺数报告](https://github.com/binance/binance-public-data/issues/445)；但本结论直接依据本次 checksum 绑定归档中的时间戳，不依赖 issue 叙述。

## 未发生的事项

- 未生成 preflight、model input 或 pre-result lock；
- 未拟合 OLS/LAD；
- 未读取任何阶段预测指标、方向、skill 或收益；
- 未启封 `2022-2023` 与 `2024-2026H1`；
- 未改变目标时段、场所、缺失策略或 gate，未进行救援式重跑；
- 未形成策略候选，不授权 Demo、真实账户、资金或订单操作。

若未来另立不同数据合同或不同目标，它必须作为披露本次结构停止的新问题，而不能覆盖本结果。
