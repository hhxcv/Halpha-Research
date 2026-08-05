# Binance Wallet / Predict.fun 事件市场机会表面

## 固定问题

- 主要研究类型：`DESCRIPTIVE`
- 最强主张：探索，只描述 2026-07-27 当前公开表面并给出后续可证伪问题的优先级，不主张稳定预测或成本后可交易性。
- 对象：Binance Wallet 内接入的第三方 Predict.fun 市场，不是 Binance 自营事件合约。
- 决策用途：判断政治、体育、电竞、宏观、金融/科技、币价和文化/天气中，哪些领域值得另开预测或策略候选研究。
- 问题：当前公开合约、数据、时间、费用、流动性代理和结算规则，怎样限制或支持个人可维护的深入调查优势？
- 否定条件：公开目录和规则不足以形成领域差异，或各领域都缺少可重复结果与可取得数据。
- 基准：仅凭“我比市场懂得多”的主观确信挑题；经济基准为不交易。

当前产品基准为提交 `40742582694f37cbfe6c0a11b8fa4e0183cf4eb3`，正式策略为
`ONE_SHOT_DONCHIAN_ATR_BREAKOUT 1.0.1`。本题不比较、不修改该策略，不连接产品运行时，
也不产生产品、资金或真实交易效果。

## 数据与暴露边界

脚本抓取 Predict.fun 的 `sports`、`politics`、`crypto`、`esports`、`finance`、
`economy`、`culture` 七个公开类别页，解析服务端 React Flight 数据，保存紧凑市场表、
汇总、验证和原始页面身份。原始 HTML 按 SHA-256 放在 Halpha Git 外研究数据根，Git
内只保留紧凑证据和 root-relative manifest。

在确认产品身份时已经人工看过当前页面和代表性规则，因此本题全部数据都是已暴露的描述性
证据；没有留出区间，也没有历史结果、预测模型、下单、成交或回测。

## 重演

```powershell
.venv/Scripts/python.exe research/studies/descriptive/2026/binance-wallet-predictfun-opportunity-surface/study.py
```

使用固定原始来源离线重演：

```powershell
.venv/Scripts/python.exe research/studies/descriptive/2026/binance-wallet-predictfun-opportunity-surface/study.py `
  --source-manifest research/studies/descriptive/2026/binance-wallet-predictfun-opportunity-surface/evidence/source_manifest.json `
  --output-dir ${HALPHA_RESEARCH_DATA_ROOT}\replay\predictfun-surface\2026-07-27
```

固定证据输出：

- `evidence/markets.csv`
- `evidence/results.json`
- `evidence/source_manifest.json`
- `evidence/validation.json`
- `result.md`

## 当前状态

已完成 2026-07-27 横截面抓取、规则核对、离线重演和领域机会评估：

- 96 个表面条目、95 个唯一市场、607 个子市场；
- 83 个条目带活动奖励，累计成交量不能直接当作独立信息或可执行深度；
- 7 个类别的容量和集中度差异很大，文化类尤其被单个猎奇市场支配；
- 固定原始来源的离线重演与提交证据逐字节一致；
- 没有历史结果、主网盘口或预测模型，不能交付策略或资金建议。

完整结论、领域排序和下一步可证伪问题见 [`result.md`](result.md)。
