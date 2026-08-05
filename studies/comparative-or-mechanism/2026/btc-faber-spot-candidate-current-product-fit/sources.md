# 来源与边界

初次审计时间：2026-07-30；当前产品语义复核时间：2026-07-31。

## 已保存研究证据

- `btc-faber-10m-monthly-long-cash-v2/preregistration.md`：冻结 Binance Spot
  BTCUSDT、1x/0x、10 个完整 UTC 月 SMA、下一月 `00:01Z` 执行、目标不变不
  交易、无 funding，以及 15/30 bp 单边成本。
- `btc-faber-10m-monthly-long-cash-v2/evidence/analysis.json`：父候选的
  `SUPPORTS_WITHIN_SCOPE` 结论、经济门和完整目标账本。
- `btc-faber-10m-monthly-long-cash-v2/evidence/result.md`：明确限制为另行授权的
  paper forward 或 Demo 考虑，不授权产品、资金或订单动作。

## 当前产品语义

- `HALPHA-TRADEPLAN-002`：每次激活只运行一个入场与退出周期；新直接执行计划
  必选 `ONE_TIME | PRICE_LADDER | TIME_SLICED | EVENT_TRIGGERED`，订单和退出
  均属于该单次周期。
- `HALPHA-ALP-002`：研究候选只有在所有者明确选中后才成为产品实现输入；研究
  决策与产品执行模型无法解释的一致性差异会阻止启用。
- 当前 L4：交易场所为 Binance USDⓈ-M，Demo 工具为 `BTCUSDT-PERP` 与
  `ETHUSDT-PERP`。
- `order_policies.py` 与 `order_schedule.py`：直接执行必须保留自动止盈、收益
  锁定或时间退出之一；时间退出上限为 `2_592_000` 秒，即 30 天。
- `NewPlanPage.tsx`：当前直接计划创建器固定 `BTCUSDT-PERP`，计划入场有效窗口
  为 15–10080 分钟。该窗口不是跨月目标仓位状态。

这些产品文件在当前工作树可能尚未形成提交；`audit.py` 绑定的是本次审计实际读取
的精确内容哈希，而不是把 `HEAD` 误称为这些文件的完整身份。任一内容变化后必须
重新审查语义，不能只更新哈希让旧结论继续成立。

## 外部依据

父研究的市场数据、Faber 规则出处、Binance Spot kline、费用和过滤器来源仍由父
研究的 `sources.md` 负责。本审计不重复抓取行情，也不新增市场结果。

永续合约 funding 会形成现货候选不存在的路径依赖现金流，永续价格锚定和执行对象
也不同；因此不能用“同为 BTC”代替工具与成本迁移验证。
