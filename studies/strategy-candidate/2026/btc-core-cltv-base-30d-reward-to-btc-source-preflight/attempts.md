# 来源探针尝试记录

## 尝试 1：部分成功后在冻结 symbol 停止

2026-07-24 首次运行固定 SHA-256 的 `source_probe.py`：

- 四个 Core staking current 端点成功并保存原始 JSON；
- 到 Binance `COREUSDT` symbol metadata 时返回 HTTP 400，脚本按 fail-fast 停止；
- 错误体经相同 URL 的只读诊断确认为
  `{"code":-1121,"msg":"Invalid symbol."}`；
- `BTCUSDT` 同期返回 `TRADING`，但首次脚本尚未保存该响应；
- 没有请求 reward-rate、历史 round/log、kline、价格、账户或本地策略结果。

失败发生在 endpoint/schema 门，尚未接触收益结果。根据预注册，本研究不能把
Binance 换成事后找到的其他场所。

## 允许的 HTTP 修复

首次脚本只接受 2xx，因而不能把结构化 HTTP error body 和状态码写入 manifest。
按预注册允许的“HTTP 与原始响应保存修复”，第二版仅做：

- 捕获 `HTTPError`；
- 验证 error body 仍为 JSON；
- 保存原始 body、status、hash；
- 继续访问原 checkpoint 中已经固定的其余端点。

端点、请求参数、策略规则、symbol 和研究结论均不改变。修复后必须重新计算脚本
SHA-256、更新 checkpoint，再允许一次有界重试。
