# 数据与可得性审计

审计日期：2026-07-23。模型尚未运行。完整机器可读证据见 `evidence/data-manifest.json`；原始大文件位于 Git 外 `${HALPHA_RESEARCH_DATA_ROOT}/btc-multifactor-valuation-range/2026-07-23-v3/`。

## 输入身份

| 冻结文件 | 行数/字节 | SHA-256 |
|---|---:|---|
| Coin Metrics BTC 日频 | 5,848 行 / 1,178,046 B | `a3db438f73d903d22a4260be36b85da784e2d3a5f5122b62ea21199b870f874d` |
| Coin Metrics USDT+USDC 日频 | 7,161 行 / 760,890 B | `88122d622fb52ad7c29c32a5e521d976e632385c589c5ea5ae70b113cafc0287` |
| Coin Metrics BTC catalog | 7,182 B | `2c1209d797538986be3df8c7e677cae0c8de23a12bfa1194fc13cd828fa6e6cb` |
| Coin Metrics stablecoin catalog | 12,424 B | `ccd5ae93f1769eb035792cbc2804fe2db9f3b237c4c16c60cc0c6631984988fc` |
| Federal Reserve H.15 日度 TIPS | 6,143 行 / 221,912 B | `9a4c9d846a5ae7615807e61f3e858219fb0ac5164959004e3f8521dc6834f2c4` |
| Federal Reserve H.10 日度指数 | 5,360 行 / 199,518 B | `f339a09cd53a1b7eceec93b66741ae487b8b94b972fda3440f01cf2ef21a2171` |
| 处理后月度面板 | 193 行 / 78,750 B | `a43791eedf72d800ea8a6c5b77e6d04b6fea9f7602bee000066bb09f379a1c90` |

每个原始文件同时在 Git 外 `source-manifest.json` 绑定 canonical URL、实际获取 UTC 时间、字节数和哈希。缓存复用会重新核验 URL 与 SHA-256；没有来源记录的同名文件会被拒绝。

## 覆盖与完整性

- BTC：2010-07-18 至 2026-07-21，共 5,848 个连续日历日；缺日 0、重复资产日 0，四个必需字段均为有限正数。
- `realized_price = PriceUSD / CapMVRVCur` 的两条等价重建路径最大相对误差为 `2.22e-16`。
- 10 年 TIPS：`RIFLGFCY10_XII_N.B` 有 5,890 个有效工作日，2003-01-02 至 2026-07-20；按次日可用，最多延续 10 日。
- 广义美元：`JRXWTFB_N.B` 有 5,149 个有效工作日，2006-01-02 至 2026-07-17；因 H.10 周度发布，统一滞后 7 日，最多延续 14 日。
- 稳定币：USDT 4,307 行，自 2014-10-06；USDC 2,854 行，自 2018-09-28；各自开始后缺日为 0，不向发行前回填。
- 月度面板：192 个完整月末和 1 个独立 `cutoff_snapshot`；180 行核心特征完整，130 行含稳定币卫星特征完整。
- 6/12/18 月完整标签分别为 186/180/174 行；每一标签路径都验证预期日数、精确终止日、有限正价格，不允许 `min/max` 静默跳过缺失值。

在核心特征完整、标签已成熟且至少 60 个训练起点的共同规则下，开发期 6m/12m/18m 首次可预测日分别为 2017-02-28、2017-08-31、2018-02-28，对应评分数 59/53/47。18m 的 18 月 block 所含有效独立大周期非常少；5000 次重采样只估计既有样本的不稳定性，不增加经济信息量。

## 时间语义

- `origin_date` 是输入所属的日终参考日，不等于同日可执行预测。
- `forecast_available_date = origin_date + 1 day`；目标从同一下一完整 UTC 日区间开始，参考日本身不进入目标。
- 宏观变量先按各自发布滞后映射到 BTC 日历，再计算 90 日变化。
- 训练标签必须满足 `label_end < 新 origin_date`，并单独保存 `label_available_date = label_end + 1 day`。
- 2026-07-21 不是月末，只保留为不评分的 prospective cutoff snapshot。

## 仍无法消除的限制

这些文件都是抓取日的当前版本完整历史，不是逐日保存的历史 vintage。Coin Metrics reference rate 与派生指标可能回算，H.10 权重和历史指数可能调整。发布滞后可以消除明显的观察日偷看，却不能重建供应商在每个旧时点曾展示的字节。因此后续结果只具有 current-vintage sequential replay 强度。

Federal Reserve 已公告 DDP package/build 入口准备退役；上述 Git 外原始快照属于研究结论的必要证据，应随研究归档持久保存。未来从 FRED、XML 或新接口重取只能视为新输入版本，除非哈希完全一致。
