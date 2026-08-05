bounded_research_conclusion: DOES_NOT_SUPPORT

# Result — NO_GO_CURRENT_VALUE_AND_EXECUTION_CONTRACT

## 决策

**停止于 source preflight，不建立 checkpoint。**

Zenodo v1 可以复现作者的数值，但不能复现其“真实可交易”主张。描述性 funding-rate 差具有
独立机制价值；当前策略证据不具有进入独立回测、Demo 或实盘前验证的资格。

决定性原因：

1. 作者 `NET` 不是真实两腿账本；
2. 清算、保证金、费用和资本分母存在结构性遗漏；
3. 所谓 walk-forward、DSR 与 factor alpha 不支持 BTC 跨场所主张；
4. 每腿 1x 的作者有利上界 `3.565%/年` 低于同期短债 `4.71%/年`；
5. 2026 年即便每腿 2x/3x，作者上界也未超过同期短债；
6. 只有新增杠杆或结果驱动的择时规则才可能救援，违反当前冻结问题。

## 实际复核结果

### 包身份

- Zenodo record：`20938723`
- 文件：`projectresearch_replication_v1.0.zip`
- 字节：`7,972,454`
- 官方/本地一致 MD5：`349a2ffd5922859338a3ba59fbcb40df`
- 本地 SHA-256：`3f1a7d0b693a2bae2179e4facfa39a3b09890eee52fe04e833dff6c7f1c8d46b`
- Zenodo 创建/更新时间：2026-06-26

### 离线重放

使用：

```text
.venv\Scripts\python.exe
```

运行冻结包的 `analysis/realistic_cross_venue.py`，与
`results/realistic_cross_venue.out.txt` 一致。BTC 输出为：

```text
spreadAPR 7.15
fundOnly Sharpe 9.19
basis std/day 2.3bp
NET APR 7.13
NET Sharpe 8.87
NET maxDD -1.89
```

一致重放只证明代码与加工 CSV 的确定性，不证明财务语义正确。

### BTC 单资产上界诊断

直接按作者 `evaluate("BTC")` 的同一归一化日收益拆分年份：

| 年份 | 作者归一化净收益年化 | 每腿 2x 资本收益 | 每腿 3x 资本收益 | 同期 3m T-bill |
|---|---:|---:|---:|---:|
| 2023 | 5.31% | 5.31% | 7.96% | 5.49% |
| 2024 | 12.13% | 12.13% | 18.19% | 5.18% |
| 2025 | 5.57% | 5.57% | 8.35% | 4.21% |
| 2026 至 06-17 | 2.18% | 2.18% | 3.27% | 3.70% |

表中“每腿 2x”时两个场所各放 `0.5N`，总资本为 `N`，所以资本收益与作者每份名义收益相同；
“每腿 3x”总资本为 `2N/3`。每腿 1x 总资本为 `2N`，全样本资本收益约为作者 7.13% 的一半。

这些仍是作者错误账本的有利上界，不能称为策略回测结果。其唯一用途是说明：当前价值门在修复
执行成本前已经失败。

## 可触达性与停止点

- 外部 ZIP 与作者离线输出：可触达；
- funding-rate 加工序列：可触达；
- HL 全样本 oracle/price：只有 5,000/26,603 行非空；
- 同步双腿实际 mark、逐事件 funding payment：未闭合；
- 真实 fills、账户费用、保证金、ADL/清算和调拨：公共包中不存在；
- 发布后未见期：不存在；
- 保守资本口径现金增量：作者上界已失败。

所以没有下载 Halpha 市场数据，没有建立 checkpoint、source manifest、pre-result lock、代码、
图表或新测试。外部 ZIP 只位于临时目录，不复制进仓库。

## 研究与产品边界

- 研究产物仅为 `README.md`、`sources.md`、`result.md`；
- 没有更改 L0–L4、当前计划、产品运行时、数据库、凭据或测试套件；
- 没有 stage、commit 或 push；
- 没有 Demo、真实账户、资金、订单或交易所状态影响；
- `product_effects = NONE`。

## 最强可保留结论

可保留：

> 2023-05 至 2026-06 的作者加工样本显示，Hyperliquid BTC funding rate 的平均值高于
> Binance 和 Bybit；这是一个可解释、与单场所 carry 不同的跨场所机制线索。

不可保留：

> 该策略已经在 basis、资本、成本和清算后证明约 7%–11% 的稳定资本收益，或 Sharpe 约 8。

后者必须由独立的逐事件双腿账本和真正未见期重建。当前价值上界已经不足，因此不继续。
