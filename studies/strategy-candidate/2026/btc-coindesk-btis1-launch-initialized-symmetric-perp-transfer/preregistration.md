# 预注册

## 身份、试验预算与血缘

- `research_type`: `STRATEGY_CANDIDATE`
- `mechanism_family_id`: `BTC_COINDESK_BTIS1_TREND_2026`
- `candidate_family_id`: `BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_TRANSFER_2026`
- `candidate_id`: `BTC_COINDESK_BTIS1_LAUNCH_INITIALIZED_SYMMETRIC_PERP_2026`
- `predeclared_variant`: `2_OF_2_FINAL`
- `sibling_variant_1`:
  `research/studies/strategy-candidate/2026/btc-coindesk-btis1-launch-initialized-spot-transfer`
- `sibling_variant_1_outcome_at_freeze`: `NOT_REQUESTED_OR_COMPUTED`
- `baseline_commit`: `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `product_effects`: `NONE`

本题不构成第二个独立机制；它与 sibling spot 版共享 BTIS1 信号。两个版本必须独立过门，禁止
事后择优或增加第三个映射。

## 冻结信号

- source/warmup：`2023-04-20..2026-06-30`
- 首次动作：`2023-10-16`
- raw reference：每天 `15:00 ET` 开始的 Binance Spot `1h` close，四舍五入两位；
- 180 个连续日历日；
- `lambda_h=0.5**(1/h)`，`NF_h=1/(1-lambda_h**180)`；
- 半衰期组：`1>=5`、`2.5>=10`、`5>=20`、`10>=40`；
- raw：四个 `+1/-1` 的均值；
- 首日 `applied=raw`，以后最多相对上次移动两档；
- 合格日：周一至周五，排除冻结的 Federal Reserve 标准闭行日；
- 目标：`leverage=1+0.5*applied`，五档
  `0.5/0.75/1/1.25/1.5`，只做多。

## 冻结场景

- base：`21:00 ET` contract open，`20 bp`/单位名义换手，
  `effective_funding_rate=rate`；
- stress：`22:00 ET` contract open，`50 bp`/单位名义换手，
  `effective_funding_rate=rate+0.25*abs(rate)`；
- USDT 现金收益：零；
- 期末：`2026-06-30` 各场景固定当地时点，只盯市，不动作或平仓；
- split：`2025-02-21`；
- EARLY：边界只盯市，不应用边界目标；
- LATE：资本和仓位重置为 1/0，在边界应用当天目标。

## 冻结账本

对每个场景按 exact UTC 小时顺序：

1. 用 mark open 把旧数量的权益从上一 mark 推进到当前 mark；
2. 若当前是 funding event，按旧数量扣减
   `q*mark_open*effective_rate`；
3. 若当前是动作时间，按 contract open 成交，把数量调整到使
   `q_new*mark_open = target_leverage*equity_after_trade`；
4. `equity_after_trade` 必须同时包含
   `cost*abs(q_new-q_old)*contract_open` 和新增/减少数量在
   `mark_open-contract_open` 上的即时标记差；
5. 目标根必须唯一、非负、有限，且代回误差不超过冻结容差；
6. 用 mark low 检查小时内偿付缓冲，再记录小时权益；
7. terminal 时间戳不应用新目标、不平仓。

若 funding 与动作意外同时间戳，固定先 funding 后动作。不得因为结果改变顺序。

## 来源先决条件

- 所有声明的 Spot、contract、mark-price、funding ZIP 与 `.CHECKSUM` 身份闭合；
- 所有实际消费 key 唯一、精确、完整、合法，并逐 key 绑定到冻结清单中唯一的规范 `source_object`；
- 任何 key 即使时间和值合法，只要来自错误月对象、错误日对象或错误数据种类，也必须严格失败；
- funding 覆盖至场景 terminal 前最后一次事件；
- semantic seal 与两次独立重算一致；
- `equity > 0`；
- 每个小时 `equity_at_low/(q*mark_low) >= 0.50`（`q=0` 时跳过比率）。

任一失败即 `INSUFFICIENT_EVIDENCE`，不可通过临时减仓、插值、换源或缩短区间救援。

## 基准与八项经济门

B&H 在相同场景首次执行时间用 Spot open 买入 1x BTC，支付相同初始成本，按每小时 Spot open
盯市，期末不卖。最大回撤为包含初始 1、首次成本、资金费与每小时权益的最差峰谷。

八项门：

1. `base.strategy_terminal > base.bh_terminal`
2. `stress.strategy_terminal > stress.bh_terminal`
3. `stress.strategy_terminal > 1`
4. `stress.relative_to_bh >= 0.10`
5. `base.strategy_mdd >= base.bh_mdd`
6. `stress.strategy_mdd >= stress.bh_mdd`
7. `EARLY.stress.relative_to_bh > 0`
8. `LATE.stress.relative_to_bh > 0`

任一失败为 `DOES_NOT_SUPPORT`；全部通过才为
`SUPPORTS_WITHIN_SCOPE_FOR_SEPARATELY_AUTHORIZED_DEMO_OR_PAPER_FORWARD_VALIDATION_ONLY`。

## 禁止救援

封印后不得改变信号、初始化、五档、对称公式、最大 1.5x、工作日日历、执行时点、成本、
funding stress、小时账本、50% 缓冲、区间、边界、B&H 或门；不得加入估值、宏观、链上、
波动、止损、SMA/Donchian 或主观过滤器；不得换场所或隐藏 sibling 试验数。

当前禁止 fetch、真实 preflight、analysis、replay、qualification、Demo、产品、账户、资金或订单。
