# BTC CFTC 期权资产管理者净仓变化：来源与时钟预审

状态：`NO_GO_DIRECTION_AND_TRANSFORM_UNAVAILABLE_BEFORE_CHECKPOINT`

研究类型：`PREDICTIVE_SOURCE_PREFLIGHT`

本预审只回答一个冻结前问题：能否不用补写 Shen、Li 与 Luo（2026）未取得的论文公式，
仅用 CFTC 官方字段，定义一个独立、唯一、可重演且按真实发布时间对齐的 Halpha 预测
问题。最终答案是否定的：原始字段语义与发布时间钟可以闭合，但外部一手证据不能把
预测方向和 `nonMOM` 结论唯一映射到下述 Halpha 原始变量。缺少方向时建立 checkpoint
仍会发明规则。

## 与论文复刻的边界

既有目录
`btc-cftc-asset-manager-options-nonmomentum-source-preflight`
已经判定：当前可访问材料不足以精确复刻论文的归一化、MOM/nonMOM 分解和预测回归。
该结论保持不变。

本题不再声称复刻论文，也不使用搜索摘要补写其方法。外部论文只能确认三项边界：

- CME Bitcoin 的 CFTC futures-only 与 futures-and-options-combined 周报可用于研究
  资产管理者的期权持仓；
- 预测内容集中在期权持仓变化的 `nonMOM` 成分，而不是任意原始变化；
- 信息应在公开发布之后、而不是周二持仓日，进入预测时钟。

公开可核验材料不能确认原始 option-position change 的回归符号，也不能确认
`nonMOM` 的精确定义、残差构造、归一化和可交易方向。ScienceDirect 搜索索引出现的
局部负系数片段缺少变量定义和主回归上下文，不能用来补齐这些内容。因此当前不建立
checkpoint。

## 唯一可定义、但不足以进入 checkpoint 的原始变量

对标准 CME Bitcoin 合约代码 `133741`，在同一 CFTC 报告日期 `t` 定义：

```text
AM_net_combined_t =
    Asset_Mgr_Positions_Long_All_combined_t
  - Asset_Mgr_Positions_Short_All_combined_t

AM_net_futures_t =
    Asset_Mgr_Positions_Long_All_futures_t
  - Asset_Mgr_Positions_Short_All_futures_t

AM_option_net_t =
    AM_net_combined_t - AM_net_futures_t

AM_option_net_share_t =
    AM_option_net_t / Open_Interest_All_combined_t

x_t = AM_option_net_share_t - AM_option_net_share_(t-1)
```

该定义只使用净方向仓位，不用 gross、spreading、交易者数量、CFTC 已发布的百分比字段或
Micro Bitcoin 合约。分母固定为 combined futures-equivalent open interest，用于把
期权净方向仓位放到同一完整市场规模上；不得在看到结果后改为 futures-only OI、
option-only OI、reportable OI、滚动标准差或分位数。

## 为什么净方向差可解释

CFTC 先把期权按交易所 delta 转成 futures-equivalent long/short，再与期货 long/short
相加。TFF 的 spreading 是同一交易者等量 long 与 short 的抵消量，剩余方向仓位进入
Long 或 Short。因此对每个交易者及其分类汇总，
`published Long - published Short` 保留净方向敞口；等量 spreading 在相减中抵消。
在同一 TFF 分类与同一报告日期下，combined 净方向减 futures-only 净方向可解释为
资产管理者期权的净 futures-equivalent 方向敞口。

这个推导不允许扩展到 gross option positions 或 option spreading；这些量不能用简单
差分唯一恢复。CFTC 也按交易者的主要业务分类，而不是按每笔交易目的分类，因此
`Asset Manager/Institutional` 不能被称为“聪明钱”或纯投机仓位。

## 可用时间契约

`report_date` 是持仓基准日，不是公开时间。正常报告反映周二持仓并在周五
15:30 America/New_York 发布；节假日、技术事故和政府停摆会改变该时点。

后续 checkpoint 必须对每个 `t` 同时取得并哈希：

1. `t` 的 TFF futures-only 历史周报页；
2. `t` 的 TFF combined 历史周报页；
3. `t-1` 的 TFF futures-only 历史周报页；
4. `t-1` 的 TFF combined 历史周报页。

`x_t` 的最早可用时间取四页可证 `Updated` 日期/时间的最晚者：

- 正常、及时且为周五更新的页面，采用官方常规发布时刻 15:30 ET；
- 非周五、积压或报告日后超过四天的更新只证明到日期，保守等待该美东自然日完整结束；
- 页面缺失、`Updated` 无法解析、报告日期不一致或必要字段缺失时，不猜测常规周五，
  该观察不可用；
- 同一可行动作时点若有多份补发报告，后续 checkpoint 必须事先固定去重规则，不能让
  已过时报告在同一价格时点制造多个重叠信号。

官方历史公告证实固定 `report_date + 7 days` 会泄漏：2023 年 ION 事故造成多周积压，
2025 年联邦拨款中断使部分报告延迟一个多月。因此不得用固定周五或固定七天替代实际页。

## 来源门通过，但研究方向门失败

来源与时钟部分可以闭合，理由是：

- CFTC 官方 TFF futures-only 和 combined 数据集提供同一套必要字段；
- 官方历史周报页可逐期核对当前 API 值，并提供实际更新日期；
- 净方向差的语义可由 CFTC futures-equivalent 与 spreading 定义唯一推出；
- 原始变量只有一个固定转换，没有阈值、窗口扫描或类别扫描；
- 数据免费、周频、维护成本低，且机制与价格趋势、链上估值和宏观状态不同。

不过这不足以形成一个冻结问题。决定性失败项是：

- 论文的预测内容集中在 `nonMOM`，而本题原始 `x_t` 同时含 MOM 与 nonMOM；
- 当前一手材料不能确认原始 `x_t` 的正负预测方向；
- 在 development 中同时尝试两个方向或按结果学习符号，会把一个外部支持问题变成
  双向选择问题；
- 仅凭局部索引片段、库存压力叙事或“反转”常识冻结方向，仍是在补写作者方法。

即使未来取得方向，仍须处理以下限制：

- 可用样本从 CME Bitcoin 期权进入报告后才开始，周频样本较短；
- 当前 API/年包是 current-vintage，必须以逐期历史页及其哈希约束修订风险；
- TFF 分类会随 CFTC 判断改变，类别不代表每笔交易的经济目的；
- 2025 年停摆造成密集补发，可能显著减少独立可评分观察；
- 既有 leveraged-money CFTC 研究在开发期未超越简单基线，说明 COT 方向统计容易承载
  BTC beta，而不是独立 Alpha；
- 本变量只是对论文对象的最小、透明邻近原语，不继承论文的统计结论。

## 决策边界

- 未建立或封存预测 checkpoint；
- 未下载、查询或读取 BTC/CFTC 候选数值；
- 未读取价格、收益、相关性、系数或任何结果；
- 未选择预测方向、目标期限、基准、模型、统计门槛或策略映射；
- 未创建代码、测试、持仓、交易成本或账户净值；
- 未进入 Demo、产品运行时、真实账户、资金或订单操作。

产品影响：`NONE`。

重新开启的最低条件：取得合法可核验的作者稿、代码或作者说明，能够逐项确认原始
option-position change 与 `nonMOM` 的定义、归一化、变量方向、主回归符号及
`R_(t+2)` 对齐。满足后仍须另立 checkpoint，不得在本目录原地改写为通过。
