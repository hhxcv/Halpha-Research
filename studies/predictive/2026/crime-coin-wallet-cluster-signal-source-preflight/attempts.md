# 实际尝试、失败与暴露记录

1. 先固定 MYX 与 COAI 的 BSC 合约、主要 DEX 池、原始调查帖和东八区事件时点，避免使用同名代币或当前快照替代历史身份。
2. 从 MYX 原始分析帖取得六个完整地址。二手文章给出的所谓完整 Bitget 地址与原帖缩写不匹配；本研究没有采用该猜测，而是从六地址实际成功交易的 MYX Transfer 收件人恢复为 `0x0303e4fe3d5a3d4f225e7690f038786648657b2b`。
3. BNB Chain 官方公共 RPC 的 `eth_getLogs` 返回限制错误。随后发现 `eth_newFilter` + `eth_getFilterLogs` 可以按不超过 50,000 区块读取该历史窗口，并用 transaction/receipt 批量重放。官方没有把这一兼容路径承诺为历史 SLA，因此只用于研究复核。
4. PublicNode 可以读取历史 block header，但目标历史日志和历史状态要求个人 token；未绕过认证。
5. Subsquid 文档描述 EVM 数据可公共查询，但实际 worker 请求返回 `CREDENTIALS_INVALID`，需要 API key。没有把文档中的旧免费语义当成当前可用事实。
6. Routescan 当前 chain list 与 API 路由没有提供 BSC 56 的可用历史端点；请求返回 400。
7. Etherscan V2 免费 API 对 chain 56 返回需要升级套餐；BscScan 网页历史分页又被 100 页上限和当前高频交易淹没，不能用作完整回放。
8. Dune、Bitquery、BscScan 付费层和其他索引服务在结构上能提供目标数据，但本任务没有用户凭据，也没有创建账户或购买服务。
9. 第一次批量读取因公共 RPC 仍在后台完成而过早汇总，得到不完整的 2,017 笔、5,919,229.796851108 MYX；该不完整值已作废。等待同一固定窗口的全部 transaction/receipt 返回后，最终得到 2,239 笔、6,764,952.432609381426829824 MYX，与原帖 2,240 笔、超过 672 万 MYX 近乎完全一致。在线重放约耗时 3 分 14 秒，进一步说明公共兼容路径不适合作生产 SLA。
10. COAI 原帖、Bubblemaps 博客、LinkedIn 线程、报道与截图均未披露 60 个完整地址；Intel Desk 短链接也没有暴露可查询种子。该案例停止在来源级核验，没有臆造地址或从当前盈利榜倒推。
11. MYX、COAI 的价格结果和调查结论在 checkpoint 前已完全暴露。没有运行分类器、阈值优化、策略收益或自动交易模拟。

`pre_checkpoint_target_result_exposure = FULL_CASE_OUTCOMES_EXPOSED`
