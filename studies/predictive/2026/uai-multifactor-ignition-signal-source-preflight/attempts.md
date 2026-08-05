# 实际尝试与失败

1. 先确认用户所称 `UAI` 的对象身份。结合 UnifAI 官方 tokenomics、BSC 合约地址和场所 symbol，固定为 UnifAI Network，而不是名称相近资产。
2. 初步从 Bitget 检查现货、永续、资金费率、OI 与多空比，因为公开搜索没有立即返回 Binance 官方 listing。随后在 Halpha 自己的 2026-07-21 官方 universe 快照发现 `BINANCE_USD_M / UAIUSDT / TRADING`，纠正了“主要场所不匹配”的初步假设，并把 Binance 设为主证据、Bitget 设为跨场所验证。
3. 查看 2026-07-29 的 5 分钟路径后，选择 05:40 UTC 为候选预警点、06:10 UTC 为候选点火点。由于结果先于 checkpoint 暴露，这两个时间和阈值只用于事后事件重建，不属于预测检验。
4. 尝试使用 BNB Chain 官方公共 RPC 读取历史 Transfer logs，得到 endpoint 限制；官方说明主网公共 endpoint 不支持 `eth_getLogs`。BscScan 网页返回 403，API 又需要 key。本研究停止链上转账重建，没有用残缺结果支持 whale/exchange-flow 结论。
5. 搜索 2026-07-29 附近 UnifAI 官方公告、合作、listing、unlock 与二手事件日历，没有找到可独立核实的临近催化。没有把“未发现”写成“没有事件”。
6. 没有获取历史 order book、清算、社交热度、交易所净流入或准确 token unlock 流水；这些字段只保留为后续来源候选。
7. 没有训练分类器、搜索最优权重、计算策略收益或模拟成交。当前问题在来源与最小事件可行性层已经能得出边界结论，继续拟合会扩大事后选择偏差。
