# BTC 多因素估值区间预测结果

**结论：`DOES_NOT_SUPPORT`。**

本结果只评价月末信息对未来 6/12/18 个月最低与最高路径极值分位数的预测；不评价仓位、费用后收益或相对 buy-and-hold 表现。

## 固定方法与运行

- 命令：`python study.py --phase all`
- 开发期全局选择：QuantileRegressor alpha = `0.05`；GBR max_depth = `1`。
- M3 是 M0、冻结的 M1_CORE、冻结的 M2 同分位数原始预测等权平均，再按预注册顺序做分位数排序与支持集投影。
- 共有 5 个超参数变体进入开发选择；没有按期限、方向或分位数分别选择。

## 开发证据

- M3 equal-cell pooled WIS skill：`-0.076453`。
- low/high direction skill：`-0.059831` / `-0.093076`。
- 最差 cell skill：`-0.155468`；平均绝对覆盖误差：`0.130460`。
- 18 月非循环 moving-block bootstrap 的 P(skill>0)：`0.035000`。
- 最强 cell：high 6m，skill `0.026084`；最强反证 cell：high 12m，skill `-0.155468`。
- 开发门：`FAIL`。

## Later-era sequential replay

- 启封原因：`automatic_confirmation_of_rejection`；该时期是历史已暴露的 sequential replay，不是 untouched confirmation。
- M3 pooled skill：`-0.017099`；平均绝对覆盖误差：`0.078224`。
- later 检查：`FAIL`。

## 边界

- cutoff snapshot prospective forecast：`未生成`；永不参与上述评分。
- 当前版本历史只能支持 current-vintage sequential replay，不能恢复供应商全部历史修订。
- 该研究不产生策略、订单、仓位、交易成本或 Demo/产品授权。
- 真正独立确认需要模型冻结后的未来数据。
