bounded_research_conclusion: CANNOT_DETERMINE

# 来源预审结果

**状态：`NO_GO_DIRECTION_AND_TRANSFORM_UNAVAILABLE_BEFORE_CHECKPOINT`**

**研究结论：`CANNOT_DETERMINE_STOP`**

## 能够闭合的内容

在不取得论文精确公式的情况下，仍可把一个更窄、明确标注为 Halpha 自定义的问题定义
到唯一可重演：

```text
x_t = Δ(
  ((AM long - AM short)_combined - (AM long - AM short)_futures)
  / OI_combined
)
```

净方向差消除了 spreading 的等量 long/short 部分；CFTC 官方定义支持把该量解释为
Asset Manager/Institutional 类别的期权净 futures-equivalent 方向仓位占 combined OI
之比。它不恢复 gross 或 spreading，也不继承论文的 nonMOM 定义。

信息时钟也可闭合，但必须使用四份逐期官方历史页的最晚实际更新时点：本期与前期各自的
futures-only 和 combined。固定周五或固定七天不可用；2023 年 ION 事故和 2025 年政府
停摆提供了明确反例。

## 停止原因

- 一手材料只确认预测集中在 `nonMOM` 成分，不能确认本题原始 `x_t` 的回归符号；
- 本题 `x_t` 同时包含 MOM 与 nonMOM，不能把局部负系数索引片段直接转移；
- `nonMOM` 的残差构造、归一化、变量方向和完整主回归仍未取得；
- 同时测试正负方向、在 development 中选择符号或用“库存压力/均值回归”叙事指定符号，
  都会在外部证据缺口处增加研究者自由度；
- 既有 CFTC leveraged-money 研究已显示毛方向统计可能只是 BTC beta，不能因数据源和
  时钟可用就打开另一个未闭合方向。

因此来源与时钟可用不等于预测问题可用。本题在 checkpoint 和任何候选数据读取前停止。

## 重新开启条件

只有取得合法可核验的作者稿、作者代码或作者说明，能够确认以下内容，才另立新问题：

1. 原始 option-position change 与 `nonMOM` 的完整公式和归一化；
2. 变量正负方向以及主回归和稳健性回归中的系数符号；
3. `R_(t+2)` 的准确价格、周界与信息对齐；
4. 从论文变量到 Halpha 可执行原语的无歧义映射。

届时仍须在读取任何候选数值前另行冻结方向、目标、基线、阶段、统计门、积压去重和
source manifest；本目录不原地改写为通过。

## 当前未发生

- 未建立、封存或解封 checkpoint；
- 未下载、查询或读取 CFTC/BTC 候选数值；
- 未读取价格、收益、相关性、系数、命中率或回测结果；
- 未创建代码、模型、测试、策略、交易成本或账户净值；
- 未进入 Demo、产品运行时、真实账户、资金或订单操作。

产品影响：`NONE`。
