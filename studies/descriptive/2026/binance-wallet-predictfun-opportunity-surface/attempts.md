# 实际尝试

- 2026-07-27：读取当前 Halpha L2/L3 研究语义、L4 当前计划、研究目录契约与方法证据要求。
- 2026-07-27：用 `rg` 扫描 `research/studies/**`；没有发现事件预测市场、Predict.fun、Polymarket 或 Kalshi 的同义 Halpha 研究，只有 Binance 现货、永续、资金费和订单流问题。
- 2026-07-27：公开检索确认 Binance Wallet 只是 Predict.fun 的第三方入口；没有连接 Binance/Predict 账户或钱包。
- 2026-07-27：检查 Predict.fun 官方费用、收益、积分、maker rebate、API、订单簿、结算、技术架构、Chainlink 和条款。发现一般 UMA 结算说明与技术文档的简化/许可化 oracle 描述并不完全一致，因此后续判断降到“逐合约规则优先”。
- 2026-07-27：人工查看 7 个类别页和若干代表性市场规则；这些页面均计为已暴露描述性证据，不主张有未见留出区间。
- 2026-07-27：主网 REST API 要求 API key；本题没有申请或使用 key，也没有测量订单簿深度、可成交点差、成交回放或账户行为。
- 2026-07-27：选择“当前机会表面审计”而不是直接挑一个题下结论。未选择的近邻方向：
  - 直接构建自动下单 agent：缺少授权、历史证据、合规结论和执行语义；
  - 只分析一个当前热门政治题：会把一次主观看法冒充可验证优势；
  - 只做 5/15 分钟币价：本质是延迟、数据源和订单簿问题，不是用户所说的深入事件调查；
  - 用累计成交量给领域排名：积分、返佣、重复换手和跨类别重复会污染比较。
- 2026-07-27：运行公开横截面抓取：

  ```powershell
  .venv/Scripts/python.exe research/studies/descriptive/2026/binance-wallet-predictfun-opportunity-surface/study.py
  ```

  取得 96 个表面条目、95 个唯一市场和 607 个子市场；原始 HTML 归档到 Git 外研究数据根，紧凑证据写入 `evidence/**`。
- 2026-07-27：用固定 `source_manifest.json` 离线重演到 Git 外 replay 目录；`markets.csv` 与 `results.json` 分别和提交证据得到相同 SHA-256：
  - `724b3445bd52de8ccd830a7979f2bdaeba07f834905c023fa03f97226ec8dd03`
  - `5105c88df6cd883107d3b39b2850455f09825505687c695182d80dd749e2926f`
- 2026-07-27：运行 `.venv/Scripts/python.exe -m py_compile ...\study.py`，通过。
- 2026-07-27：完成领域研究优先级、费用门槛、结算风险和后续时间外验证设计。没有创建策略候选，没有使用账户/API key，没有下单或资金效果。
