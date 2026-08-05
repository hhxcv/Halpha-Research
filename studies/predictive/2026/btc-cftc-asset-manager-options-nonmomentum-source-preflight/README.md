# BTC CFTC 资产管理者期权非动量信号来源预审

状态：`NO_GO_EXACT_FORMULA_UNAVAILABLE_BEFORE_CHECKPOINT`

主要研究类型：`PREDICTIVE`

本预审只回答一个冻结前问题：Shen、Li 与 Luo（2026）关于 CME Bitcoin 期权资产管理者仓位非动量成分的研究，是否已经公开了足以无猜测复刻输入、时间顺序和预测回归的精确方法，值得为 Halpha 创建预测研究 checkpoint。

答案是否定的。论文元数据、摘要和搜索索引片段支持该方向具有进一步调查价值，但公开可访问材料没有闭合仓位归一化、仓位变化、MOM/nonMOM 一阶段分解及预测回归的完整公式。缺少这些定义时，任何本地实现都会把研究者假设冒充作者方法，并可能在 COT 周二持仓与周五发布之间引入前视。

## 目标论文

- Jiayu Shen, Youwei Li and Xingguo Luo, *Option positions, non-momentum trading, and Bitcoin futures returns*。
- *Finance Research Letters*, Volume 106, Article 110300。
- DOI：<https://doi.org/10.1016/j.frl.2026.110300>
- 出版商页面：<https://www.sciencedirect.com/science/article/pii/S1544612326008287>
- Hull 研究库记录：<https://hull-repository.worktribe.com/output/5680567/option-positions-non-momentum-trading-and-bitcoin-futures-returns>

## 已确认内容

下列内容来自论文元数据、摘要或出版商搜索索引；它们只确认研究对象和部分数据边界，不构成可复刻方法：

- 样本覆盖 2020-01-21 至 2025-03-04，使用 CME Bitcoin futures/options 的 CFTC Commitment of Traders 周度数据。
- 价格来自 TradingView 的 nearby Bitcoin futures，收益和仓位按周二频率对齐。
- 论文将 combined futures-and-options report 减去 futures-only report，以取得其所称的 options 数据。
- 摘要主张资产管理者期权仓位对第二周之后的单周 Bitcoin futures return 有选择性预测关系，并把预测内容归于仓位变化的 nonMOM 成分。
- 搜索索引片段显示单周对数收益写作 `R_t = ln(P_t / P_{t-1})`，另列出 `exp(R_{t+2}) - 1` 与 `R_{t+1} + R_{t+2}` 两种替代目标。
- Hull 记录明确列出一份 461 KB、CC-BY 4.0 的 Accepted manuscript，公开日期为 2026-06-11。

搜索索引无法代替正文逐式核验。尤其是索引中的控制变量描述可能是截断、重排或搜索服务生成的片段，因此不据此实现回归。

## 阻断复刻的缺失项

1. **仓位构造与归一化**
   - 使用 long、short、net、gross 或哪一种组合；
   - spreading 是否保留、分摊或排除；
   - combined-minus-futures 的逐列计算规则；
   - 是否除以 open interest、total reportable、gross position 或其他分母；
   - 单位、标准化、winsorization 和缺失值处理。
2. **仓位变化**
   - `Δ` 是一周一阶差分、比例变化还是标准化变化；
   - 差分前后是否先归一化；
   - 报告日期、观察日期和回归索引的精确对应关系。
3. **MOM/nonMOM 一阶段**
   - 因变量和完整解释变量集合；
   - 使用哪些收益跨度与滞后；
   - 截距、固定效应或其他控制；
   - 全样本、滚动或扩展估计，以及窗口长度和最小观测数；
   - MOM 是拟合值还是其他变换，nonMOM 是否为残差及是否再次标准化。
4. **预测回归**
   - benchmark 与 augmented 方程；
   - `h` 的精确定义以及每个预测变量和控制变量的滞后；
   - 各 focal variable 是否逐行单独估计；
   - 估计器、HAC/Newey-West 设置及样本外递推规则。
5. **信息可得与价格时点**
   - 周二 COT observation 与周五公开发布如何进入预测时钟；
   - nearby contract 的选择和换月规则；
   - TradingView 价格字段、周二取值时刻和时区；
   - 缺报、节假日和修订的处理。

## 决策边界

- 未创建或封存 checkpoint。
- 未下载或读取市场数据。
- 未创建代码、测试、模型、仓位、预测或收益结果。
- 未进入 Demo、产品策略、资金、订单或真实账户操作。
- CFTC 官方报告定义只能解释原始字段，不能替代论文作者的转换、归一化、分解和时点公式。
- 只有取得可核验作者稿、代码/data dictionary，或作者对缺失方法作出精确答复后，才重新判断是否值得建立 checkpoint；不得用相邻文献或常见做法补齐。

产品影响：`NONE`。
