# 尝试账本

- 2026-07-23：扫描当前研究。确认已有 MVRV/realized-cap、多因子估值、幂律、HashRate、NFCI、CFTC、半方差、DVOL、S&P DRC40 和季度基差结果均不能支持候选；`btc-market-relationship-monitor` 明确未采用 DCC，且不做预测。
- 2026-07-23：两个相互独立的候选审查均把 BTC–S&P 500 DCC 相关性变化列为唯一条件式 GO；NVT/adjusted transfer、miner revenue/thermocap 和实际利率相邻变体因来源不可达或与既有失败高度重叠被拒绝。
- 2026-07-23：只读取外部论文、官方数据目录与包元数据，未读取本题的指标时序值或未来收益。
- 2026-07-23：本机未发现 R/Rscript、Conda 或 Mamba；现有 Python research lock 也没有成熟 DCC 实现。进入隔离 R + CRAN `rmgarch` 资格预检；在它通过前不创建 checkpoint。
- 2026-07-23：从 CRAN 下载 R 4.6.1 Windows 安装包到 Git 外研究工具目录；91,749,976 字节，MD5 与 CRAN 公布值 `7907f3a20ec8ec88cd0da279024b8e27` 一致，另记录 SHA-256。静默安装到题目专属目录，没有进入产品环境或共享研究 Python lock。
- 2026-07-23：从 CRAN Windows 4.6 binary 仓库安装 `rmgarch 1.4-2`、`rugarch 1.5-6` 及 35 个传递包，并把全部 37 个二进制包保存在 Git 外；文件逐个 SHA-256 和集合摘要见 `runtime_qualification.json`。
- 2026-07-23：资格脚本首跑发现 `multispec` 实际由 `rugarch` 导出，而非 `rmgarch`；第二次发现必须调用已注册的 S4 `coef` 泛型而非强制 `stats::coef` 默认方法。两项均为未接触市场结果前的明确 API 使用错误，修正后保留在本账本。
- 2026-07-23：固定 `solnp`、Normal sGARCH(1,1)×2 + DCC(1,1) 对 1,200 条固定种子合成收益连续拟合两次。两次收敛码均为 0，DCC 参数非负且和为 `0.2908180526 < 1`，所有条件相关矩阵正定，系数和相关矩阵最大重演差均为 0，相关立方体 SHA-256 完全一致。成熟实现资格门通过。
- 2026-07-23：方法审计在 seal 前发现，当前 FRED 最终快照不能证明历史决策时点的可得值；必须使用 `output_type=4` 的初次发布记录或等价的官方 point-in-time 记录。有限值本身也不能替代 XNYS 交易日历。由于这是来源与时间因果前置门，未继续修订统计实现，更未读取市场结果。
- 2026-07-23：无凭据官方入口资格探测：ALFRED `series?seid=SP500`、`series/downloaddata?seid=SP500` 和 `graph/alfredgraph.csv?id=SP500...` 均返回 HTTP 404；同轮 M1SL 对照入口返回 HTTP 200，排除 ALFRED 全站故障。FRED `fred/series/observations?...output_type=4` 与 `fred/series/vintagedates` 均返回 HTTP 400，明确要求 `api_key`；当前环境未发现 FRED/STLOUIS key。
- 2026-07-23：一次官方页面网页搜索摘要自动显示了少量 2026 年 5 月的当前 SP500 页面值；没有请求或读取研究区间序列、没有计算统计量，也没有据此修改设计。该片段若未来落入新问题的留出期，必须视为已暴露背景而非未见数据。
- 2026-07-23：按预先规定的来源阻断门输出 `CANNOT_DETERMINE — NO_GO_SOURCE_AUTH_UNAVAILABLE_BEFORE_CHECKPOINT`，原因码 `SP500_ALFRED_NO_KEY_404_AND_FRED_API_KEY_REQUIRED`。没有创建 checkpoint、source manifest 或 outcome artifact；没有下载/读取研究区间 SP500、BTC 时序，没有生成目标或预测。禁止改用最终修订值、其他股票代理、滚动相关或 EWMA 救援本题。
