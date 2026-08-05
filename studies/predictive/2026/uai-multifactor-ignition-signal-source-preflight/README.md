# UAI 多因子点火告警来源与事件预检

本目录研究一个单一、可证伪的问题：

> 对所有者明确加入观察清单的 `UAIUSDT`，在真实可得时间下，价格成交、合约仓位与主动流、链上和临近事件的组合，能否比简单价格—成交量异常更早且更有选择性地识别后续急涨启动？

## 当前结论

`INSUFFICIENT_EVIDENCE`

2026-07-29 这次 UAI 急涨存在可以实时取得的早期微结构线索：约 05:40 UTC，Bitget 永续 5 分钟成交额在价格几乎不动时达到前 24 小时中位数的约 43 倍；Binance 同期约 6 倍，并伴随轻微 OI 上升和正溢价。06:10 UTC，两个场所同时出现约 1.3% 的 5 分钟上涨，成交显著放大，Binance taker 买卖比约 2.29；这可以构成“点火确认”。

但本次事件已经被查看，阈值是事后描述，不是预注册预测；没有假阳性分母、未触碰留出期，也没有证明链上、事件、资金费率或多空比在简单价格—成交量基线之外提供增量价值。因此，本目录只支持：

- UAI 已具备可实现只读前向监控的数据来源；
- “预警 → 点火确认 → 过热/追价风险”分层状态机值得进入前向研究；
- 当前不能宣称 Halpha 已能稳定预测拉盘，也不能据此自动交易。

## 已冻结的数据边界

- Binance USDⓈ-M `UAIUSDT`：5 分钟、1 小时、4 小时 K 线，mark/index，OI、主动买卖量、多空账户比、资金费率和当期 ticker；
- Bitget `UAIUSDT` 现货与 USDT 永续：5 分钟 K 线、ticker、资金费率、多空账户比与当前 OI；
- DEX Screener：BSC 合约 `0x3e5d4f8aee0d9b3082d5f6da5d6e225d17ba9ea0` 的交易对快照；
- 截止时间由 `evidence/manifest.json` 固定；这些响应只覆盖各端点允许的回看长度；
- 2026-07-29 事件以及所有当前结果均为**已暴露开发证据**，不得日后改称留出或确认结果。

## 复现

重新从固定响应生成结果，不访问网络：

```powershell
python research/studies/predictive/2026/uai-multifactor-ignition-signal-source-preflight/study.py analyze
```

首次采集命令已执行一次，固定证据默认禁止覆盖：

```powershell
python research/studies/predictive/2026/uai-multifactor-ignition-signal-source-preflight/study.py capture
```

## 产品边界

`product_effects = NONE`

本研究不修改 L0–L4 当前事实，不创建或启用策略计划，不接入 Demo/实盘，不使用账户、API Key、资金或订单。若所有者后续选择继续，应先在 `research/**` 建只读前向采集与回放，不直接进入产品运行时。
