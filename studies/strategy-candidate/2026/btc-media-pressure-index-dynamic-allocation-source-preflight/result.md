# 来源预检结果

- 状态：`NO_GO_UNIQUE_V9_RULE_PIT_GDELT_AND_SELECTION_INTEGRITY_BEFORE_CHECKPOINT`
- 结论：`INSUFFICIENT_EVIDENCE`

## GO / NO_GO 表

| 门禁 | 一手证据 | 判定 |
|---|---|---|
| V9/SHARPE_MODE 在测试前唯一冻结 | 只有 2026-04-26 PDF 的高层 cascade 和 11 个附录参数；公开 repo 最后提交 2026-04-06 且只有简单 threshold 策略 | `NO_GO` |
| 全部仓位与保护规则可复现 | trend/strong-bull/vol lookback/DD cascade/trailing/return exit/状态优先级缺失 | `NO_GO` |
| BMPI 信号身份唯一 | PDF、core、step09/14 与 calculator 的权重、校准、tone 符号及输入不一致 | `NO_GO` |
| 2022–2026 真正 untouched | 信号权重、preset、校准和多版本均在完整 2015–2026 样本后形成，无事前 checkpoint 或完整搜索记录 | `NO_GO` |
| GDELT PIT 输入可重演 | 公共入口可达，但论文 balanced 文件、raw object manifest、hash、完整性和可得时点均缺失；代码静默降级 | `NO_GO` |
| 成本后绝对终值超过 1× BTC B&H | 主表明确不含成本；只有未定义基础值的 `2×/3×` 压力，没有 venue、成交价、spread/slippage、融资或逐笔账本 | `NO_GO` |
| 论文内部结果可核对 | 同名 V4 两表结果冲突；trailing ablation 与 NO_TRAIL 叙述冲突；无结果文件或 V9 代码 | `NO_GO` |
| 个人维护复杂度可接受 | 需要持续抓取/校验 96 个日内对象并处理迟到、词表和修订；现实现会把故障写成信号 | `NO_GO` |

## 最强支持与最强反证

最强支持是机制并非纯粹方向预测：BMPI 试图在媒体压力和波动上升时降低暴露，并配合趋势和
volatility targeting；这种风险配置思路具有可检验性，论文也承认 trailing attribution、full-sample
calibration 和单一牛市恢复样本的局限。

最强反证不是本地回测失败，而是策略身份无法建立。公开资料没有一个能同时匹配论文公式、GDELT 输入、
V9 决策和成本账本的不可变版本。即便照附录自行实现，得到的也会是研究者新设计的策略，不能继承论文的
`Sharpe 2.27`、`+943%` 或 permutation p-value。

## 版本污染与“样本外”判断

论文的 expanding-window 只解决每个时点均值/标准差的数值未来函数，不能解决方法选择污染：

1. BMPI 60/40 权重、balanced preset 和阈值是根据 2015–2026 全样本稳定性选出的；
2. 信号论文已经查看 2022–2026，并把它用于 holdout、preset/窗口稳健性和事件分析；
3. 六天后的策略论文继续在重叠的 2022-12–2026-01 上形成 V4/V7/V9/SHARPE_MODE；
4. 论文提到 earlier versions、full-sample calibration 和移除的检验，却没有总版本数、全部结果和
   事前选择规则；
5. 事后 rolling OOS 和 bootstrap 重采样同一已暴露历史，不能创造新的独立时间证据。

因此所谓 OOS 只能视为已暴露样本上的时间顺序计算，不是最终策略选择之外的确认期。

## 可触达率

- SSRN 原始论文、作者仓库与 GDELT 公共入口：`HIGH`
- BMPI 概念公式：`HIGH`，但版本唯一性：`LOW`
- V9 完整代码与逐日目标仓位：`ABSENT`
- 论文 3,800 日 balanced 输入与 raw-object 身份：`ABSENT`
- 完整版本/参数搜索记录：`ABSENT`
- 成本后同口径 1× BTC B&H 绝对终值：`ABSENT`
- 当前值得创建 checkpoint 或运行 Halpha 市场回放：`NO`

## 实际边界

本预检只读取两份官方 SSRN PDF、作者公开 GitHub/网页代码和其中声明的 GDELT 获取契约。PDF 临时
缓存及渲染位于 Git 忽略的 `tmp/`，三份研究说明留存在当前工作树但尚未进入 Git 历史。

没有创建 checkpoint、`study.py`、行情缓存、信号、仓位或收益结果；没有运行回测、参数搜索、
Demo、产品代码、账户、资金或订单操作；没有 stage、commit 或 push。
