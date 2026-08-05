# 尝试与暴露记录

## 2026-07-23：开题前审计

- 读取当前 L2/L3 研究设计、当前计划和 `research/**` 目录契约。
- 核对已有 BTC 研究：固定 MVRV 顶部、MVRV+趋势覆盖和简单宏观趋势覆盖均不足以支持稳定超过 buy-and-hold；因此不再扫描阈值或均线。
- 外部调研分为链上估值、宏观/政策/流动性、概率区间预测三条独立证据线，并在 README 与 `sources.md` 中固定采用/排除理由。
- 冻结研究类型为 `PREDICTIVE`。先验证区间信息，不进行策略收益、仓位、成本或 Demo 验证。

## 2026-07-23：工作树与检查点

- 从 `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92` 创建独立分支 `codex/btc-valuation-range-forecast`。
- 工作树：`<local-worktree>`。
- 在产生任何本研究模型结果前写入 `README.md`、`sources.md` 和 `checkpoint.json`。
- 已知暴露：项目此前已广泛查看 2010–2026 BTC 历史；后期时间段只能作为事前固定规则的 sequential replay。真正独立确认必须依靠模型冻结后的未来数据。

## 开题时尚未运行（历史状态）

- 当时尚未运行数据下载与完整性审计；
- 任何特征—目标关系摘要；
- 任何模型预测、WIS、覆盖率或候选排名；
- later-era evaluation 或当前 prospective range。

## 2026-07-23：宏观源替换（结果前）

- Coin Metrics 四个原始响应成功冻结到 Git 外缓存。
- FRED graph CSV 在本环境通过代理间歇超时；仅重试同一官方地址，没有切换到不明镜像，也没有查看任何特征—目标或模型结果。
- 在结果封存前，将宏观来源改为底层一手 Federal Reserve Board DDP：H.15 日度 TIPS constant-maturity 全部观察与 H.10 日度指数全部观察。最终数据检查点升为 v3；经济变量、目标、模型、搜索预算、指标和门槛不变。
- 为降低月末偷看风险，H.15 日度观察按次日可用，H.10 日度观察按 7 日后可用，并限制最大延续年龄。
- v1/v2 缓存保留为未用于模型的取数尝试；v3 才是绑定 URL、获取时点与 SHA-256 的研究输入。

## 2026-07-23：v3 数据审计

- v3 原始文件与月度面板构建通过；完整行数、覆盖、缺失、有限值、标签路径日数和 realized-price 恒等式见 `data-audit.md`。
- 结构检查命令误将面板首行完整打印到终端，因而暴露了最早一个起点的 6/12/18 月目标值；没有查看任何汇总、相关性、模型结果或候选排名，也没有据此改变问题、特征、模型、指标或门槛。该意外暴露保留在记录中。
- 仍未运行任何预测模型、WIS、覆盖率、候选选择、later-era evaluation 或 prospective forecast。

## 2026-07-23：结果开封前冻结

- checkpoint v3 已固定三项基准公式、五个超参数变体、共同样本、并列规则、M3 组合顺序、分位数处理、支持集投影、18 月 block、固定分段、年度剔除、later gate、结论映射和 prospective 输出条件。
- 输入身份已绑定六个原始文件、Git 外来源 manifest、处理面板和 Git 内 data manifest 的 SHA-256；方法身份已绑定 `prepare_data.py` 与 `study.py` 的 SHA-256。
- `study.py --phase all --validate-only` 通过，输出 `models_run: false`；该命令只核对配置、时间语义、有限值和身份，没有拟合或评分。

## 2026-07-23：冻结回放与停止

- 以冻结身份执行 `study.py --phase all`，没有在查看结果后修改特征、模型、分段、搜索预算、评分或门槛。
- 开发期全局选择为 `QuantileRegressor alpha=0.05` 与 `GradientBoostingRegressor max_depth=1`；五个预注册超参数变体均保留在 `evidence/development-variant-selection.csv`。
- 主要候选 `M3_EQUAL_ENSEMBLE` 的开发期 equal-cell pooled WIS skill 为 `-0.076453`，low/high 分别为 `-0.059831/-0.093076`；最差 cell 为 high 12m 的 `-0.155468`，覆盖误差为 `0.130460`，block bootstrap `P(skill>0)=0.035`。开发门八项条件全部失败。
- 按结果前规则恰好启封一次 2022+ `automatic_confirmation_of_rejection`：M3 pooled skill 为 `-0.017099`，high 方向为负，最差 cell 与年度剔除检查仍越界，later gate 失败。该时期没有挽救开发结论。
- 结论按预注册映射固定为 `DOES_NOT_SUPPORT`。没有生成 cutoff prospective range，没有运行策略、仓位、成本、buy-and-hold 或 Demo 验证。
- 运行后再次执行 `--validate-only`，checkpoint v3、面板与 `study.py` 哈希一致；另逐项复算 `run-manifest.json` 所列结果文件 SHA-256，全部匹配。
- 独立结果复算与实现审计未发现会改变结论的问题。later 期 block bootstrap 虽给出 `P(skill>0)=0.9148`，但其等长非循环 18 月分块会更频繁抽到中段月份，和等权六 cell 的观测点估计 `-0.017099` 不同；bootstrap 未列入 later gate，且开发门已经失败，因此不以该诊断挽救结论。
- 停止本轮搜索。开发期最小模型族已一致反证，不能追加变量、重新划分样本或挑选 2022+ 表现较好的局部基准来制造支持结论。
