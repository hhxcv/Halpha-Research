# 尝试记录

## 2026-07-24 — 预注册

- 独立于已关闭父研究建立来源恢复题；
- 固定两轮、同一官方 ZIP/CHECKSUM、只做 hash/member/CRC；
- 历史价格、CSV 行、策略信号和收益均未打开；
- 不涉及 Demo、产品、账户、资金或订单。

## 2026-07-24 — 两轮来源恢复探针

- 执行前脚本 SHA-256 与 checkpoint 一致；
- 两轮各请求一次官方 CHECKSUM 与 ZIP；
- 两轮官方 checksum 均为
  `e388f76fcedae45f59aacd85938687c34ccecc2b9d3cbc9006eb74b3c9b99371`；
- 两轮 ZIP 均为 68,022 bytes，SHA-256 与 checksum 完全相同；
- ETag、Last-Modified、唯一 CSV member、central directory 与完整 CRC 均一致；
- `csv_rows_parsed=0`，未打开价格、信号或策略结果；
- 判定：`PASS_TO_SEPARATELY_SEALED_FULL_SOURCE_V2_ONLY`；
- 候选增量仍为 0。
