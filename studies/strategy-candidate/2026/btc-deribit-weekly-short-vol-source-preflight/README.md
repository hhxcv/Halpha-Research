# BTC Deribit 周度卖波动来源预审

```yaml
opened_at: 2026-07-23
reviewed_at: 2026-07-23
research_kind: STRATEGY_CANDIDATE
evidence_stage: SOURCE_PREFLIGHT_ONLY
status: NO_GO_DATA_AND_OUT_OF_SAMPLE_BEFORE_CHECKPOINT
research_conclusion: INSUFFICIENT_EVIDENCE
checkpoint: NOT_CREATED
market_outcome_access: NONE
product_effect: NONE
real_account_action: NONE
```

## 目的

本预审只回答一个进入研究前的问题：

> 现有一手论文、交易场所规则和可取得数据，是否已经足以在查看新收益结果前，冻结并复演一个适合个人维护、最多两条期权腿的 BTC 周度卖波动策略候选？

当前答案是“不足”。缺少可按真实历史盘口、期权链、持仓量、资金费、保证金与清算语义复演的官方数据合约；现有直接论文也没有独立样本外或论文发表后验证。因此不创建 checkpoint，不实现策略，不读取任何拟用作开发或盲测的市场结果。

## 唯一最接近的来源候选，但尚未冻结

`DERIBIT_BTC_WEEKLY_ATM_SHORT_CALL_DELTA_HEDGED`：

- Deribit BTC 反向期权；
- 每周卖出一条 ATM call；
- 用 BTC-PERP 按小时做包含权利金调整的净 Delta 对冲；
- 采用 BTC/coin accounting；
- 一条期权腿加一个对冲工具，符合本方向不采用六腿复杂结构、优先个人可维护方案的约束。

它是本次来源审查中最接近下一步研究价值的线索，不是已经冻结的策略身份，也不是盈利、产品采用或实盘授权。论文中的周度 ATM short straddle 收益更高但有两条期权腿、尾部回撤更大，仅作为论文内比较，不与本候选共同进入后续选择。

## 决策边界

- 研究用途：只决定是否可以创建未来 checkpoint 和开始独立样本外复演。
- 对照目标：最终若进入研究，需要同时比较 BTC buy-and-hold、无覆盖卖期权和不交易；本预审未运行这些对照。
- 否定条件：关键执行字段没有可审计来源、未触达时间区间不能保留、真实费用/保证金/清算不能表达，任一成立即停止。
- 与现有 carry 家族的关系：经济机制主要是隐含波动率、实现波动率与跳跃/凸性保险溢价，和基差/资金费 carry 基本独立；但执行仍共享永续资金费、场所、BTC 抵押与清算风险，因此不构成运营独立。

## 本次实际动作

- 只审阅 `sources.md` 所列论文、作者材料和官方规则；
- 未读取或运行本工作树任何候选收益；
- 未下载市场数据，未创建缓存；
- 未创建 checkpoint、代码、Notebook、测试、配置或结果数据；
- 未调用产品运行时、数据库、凭证或交易所变更端点。

`sources.md` 记录来源及适用边界，`result.md` 记录本次 NO-GO 判断及解锁条件。
