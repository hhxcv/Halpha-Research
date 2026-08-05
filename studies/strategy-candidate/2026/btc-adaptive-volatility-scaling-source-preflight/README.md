# BTC 自适应波动缩放：来源与规则预检

## 问题与边界

本题在产品基准 `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`、当前正式策略 `ONE_SHOT_DONCHIAN_ATR_BREAKOUT 1.0.1 / BTCUSDT-PERP` 下开题。它只回答一个 `STRATEGY_CANDIDATE` 的前置问题：

> Habeli、Barakchian、Motavasseli 的《Adaptive Risk Allocation in Crypto Markets: Evaluating Volatility-Scaled Portfolios》是否公开了足够唯一、实时可执行且可转移到单一 BTC 的规则，并提供了足以支持“成本后绝对终值超过 1x BTC buy-and-hold”的独立证据，从而值得在查看 BTC 行情结果前建立 checkpoint 和回测？

反对本方向继续的结果是：核心正文不可核查；规则、数据或代码不能唯一复现；从多币市场组合到单一 BTC 需要研究者自行发明映射；只报告 Sharpe、alpha 或 CER 而没有成本后绝对财富对 1x BTC 的比较；或者相对仓库现有波动控仓失败研究没有新的可证伪机制。

研究类型为 `STRATEGY_CANDIDATE`，但本目录仅是 outcome-free 来源/规则预检。没有下载、读取或计算 BTC 行情和策略收益，没有建立 checkpoint、`study.py`、参数搜索、Demo、产品、账户、资金或订单操作。

## 事前最低来源门

在建立任何 BTC 回测前，外部工作至少要同时满足：

1. 可合法取得并核对与 SSRN 当前版本相符的全文；
2. 能唯一确定波动估计量与窗口、缩放公式、目标风险或归一化常数、再平衡时钟、杠杆上限、现金/融资收益和交易成本；
3. 能唯一确定市场组合、七类策略、资产纳入和退市处理，并说明如何不经结果选择地映射到单一 BTC；
4. 有可核查的代码或完整数据/规则身份，或者正文足以独立重建；
5. 把样本内与真正实时、独立 OOS 证据分开；
6. 对本题的强主张，报告适用成本后的绝对终值相对同成本 1x BTC buy-and-hold，而不只是 Sharpe、alpha、CER 或低回撤；
7. 相对 `btcusdt-spot-sp-drc40-risk-control` 提供新的机制或明显更强证据。

## 预检结果

结论为 `INSUFFICIENT_EVIDENCE`；研究决策为 `NO_GO_EXTERNAL_RULE_AND_BTC_TRANSFER_BEFORE_CHECKPOINT`。

SSRN 摘要页公开，但当前版本的两个官方 PDF 入口在本环境均返回 HTTP 403；没有找到作者公开镜像、配套代码或数据链接。摘要只说明对“市场组合和七种加密策略”按近期波动缩放，并声称部分策略的 Sharpe/异常收益改善以及紧杠杆约束下仍有效。它不能唯一回答任何核心执行参数，也不能证明成本后绝对终值超过单一 BTC buy-and-hold。

Moreira–Muir 给出了可核查的原始逆方差月度缩放方法；Cederburg 等人的同行研究则表明，使用事后全样本常数和 spanning regression 得到的强样本内结果不能直接转成实时组合价值，103 个股票策略中的实时 OOS 改善并不普遍且受结构不稳定影响。Habeli 摘要没有展示足以越过这一反证的独立时间设计。

仓库现有 DRC40 研究已经用更唯一的外部规则、显式成本、同平均敞口基准和顺序门禁检验了同属“高波动降敞口、低波动升敞口”的 BTC 风险管理 beta，并因绝对回撤、相对 Sharpe/Calmar 增量和时间块稳定性失败。当前外部材料没有提供一个可冻结的单 BTC 新机制，不能用另一个未经核查的窗口、目标波动或杠杆上限继续试错。

## 什么会改变判断

只有取得与 SSRN 当前版本绑定的合法全文或作者材料，并补齐唯一规则、代码/数据身份、预先确定的单 BTC 映射、实时 OOS 边界和成本后 1x BTC 绝对财富比较，才值得新开问题并在读取行情结果前冻结 checkpoint。届时仍必须把它视为与 DRC40 同一波动缩放机制家族的变体，不能计作独立 Alpha。

