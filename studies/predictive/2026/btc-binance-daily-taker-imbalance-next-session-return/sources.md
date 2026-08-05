# 来源与适用边界

访问日期均为 2026-07-23。本文件只记录选题和未来取数规则；当前没有下载或查看研究期内的市场时序。

## 直接研究

1. Igor Makarov, Antoinette Schoar, “Trading and Arbitrage in Cryptocurrency Markets,” *Journal of Financial Economics* 135(2) (2020), 293–319. DOI: [10.1016/j.jfineco.2019.07.001](https://doi.org/10.1016/j.jfineco.2019.07.001)；[MIT Open Access](https://hdl.handle.net/1721.1/130495)。
   - 解决：用 Kaiko 的 14 个交易所 BTC 数据分解 signed volume 的公共与场所特异部分；样本交易所明确不含 Binance。原始 BTC 公共 signed-volume 因子的日频首滞后为负且显著。
   - 影响本研究：提供负向短期反转/价格压力的直接方向先验，也说明场所间公共流与场所特异流不同。
   - 不可移植：交易所集合不含 Binance；其 signed base-volume 公共因子不是 Binance 单场所 taker buy/sell quote-volume 对数比，只能作为方向先验，不能固定本研究符号。

2. Alexia Anastasopoulos, Nikola Gradojevic, Fred Liu, Alex Maynard, Ilias Tsiakas, “Order flow and cryptocurrency returns,” *Journal of Financial Markets* 79 (2026), 101047. DOI: [10.1016/j.finmar.2026.101047](https://doi.org/10.1016/j.finmar.2026.101047)；[ScienceDirect 页面](https://www.sciencedirect.com/science/article/pii/S1386418126000029)。
   - 解决：以 84 种币、11 种法币构造世界订单流，比较横截面日/周预测和线性、非线性 OOS 模型。
   - 影响本研究：论文区分短期价格压力反转与永久信息效应，说明控制 lagged return 的重要性；广泛跨币种的正交 world order flow 为正；线性 OOS 往往失败，最佳非线性 ML `R²_oos` 约 `0.39%`。
   - 不可移植：论文的订单流跨币种、跨法币、跨场所，且部分结果来自面板或非线性 ML；Binance 单一聚合 taker 字段不是世界订单流。其正向横截面结果不能作为本研究预期收益方向。

3. 同一论文的 2024 年公开会议稿：[EFMA PDF](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2025-Greece/papers/OrderFlowpaper.pdf)。
   - 解决：提供期刊网页摘要之外的模型、控制、OOS 指标和反向/正向证据上下文。
   - 影响本研究：直接支持固定 `r_d` 控制、MSE 与稳健绝对损失双评估，以及把简单线性失败视为有信息的否证。
   - 限制：会议稿早于最终期刊版本；若两者有差异，以最终期刊为准。

4. Jakob Albers et al., “Fragmentation, Price Formation and Cross-Impact in Bitcoin Markets,” DOI: [10.1080/1350486X.2022.2080083](https://doi.org/10.1080/1350486X.2022.2080083)。
   - 高频多场所证据显示 lead-lag 与 fee regime 相关，支持订单流和场所结构可能含信息；它是 sub-second orderbook/trade 研究，不能指定 Binance 日频 quote-flow 的方向。

5. Olivier Scaillet, Adrien Treccani, Christopher Trevisan, [“High-Frequency Jump Analysis of the Bitcoin Market”](https://arxiv.org/abs/1704.08175)。
   - Mt.Gox 泄露 tick 数据显示 order-flow imbalance、激进交易者和 spread 可预测跳跃；对象、时期、频率和事件目标均不同，只支持订单流可能有信息，不支持本研究方向。

## 官方数据和字段

6. Binance, [binance-public-data](https://github.com/binance/binance-public-data)。
   - 解决：官方 Spot 月/日归档结构、kline 12 列字段、相邻 `.CHECKSUM`、档案可能修订，以及 Spot 自 2025-01-01 起归档时间戳改为微秒。
   - 影响本研究：唯一允许的市场文件身份；每个 ZIP 必须通过官方 checksum，且时间单位按归档月份硬校验。
   - 限制：kline 是聚合成交数据，不是订单簿；`taker_buy_quote_volume` 只提供场所内主动买方聚合额，不能识别交易者、跨场所方向或永久/临时冲击。

7. Binance Spot API, [Kline/Candlestick data](https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#klinecandlestick-data)。
   - 解决：kline 由 open time 唯一标识，默认时区为 UTC，列语义与支持 interval。
   - 影响本研究：用于冻结 `1d`/`1h` UTC 边界和 open/close-time 完整性检查。
   - 限制：API 当前行为不替代历史月档身份；本研究不混用 REST 补洞。

## 仍未覆盖

- 没有 Binance 历史订单簿、真实 bid/ask、成交冲击、手续费、跨场所流或交易者分类。
- 官方档案可修订；阶段 manifest 的 checksum 身份只证明本次输入，不证明永久不变。
- 正负先验来自不同对象；没有论文证明 Binance 单场所 taker 聚合比的方向或稳定预测力。因此采用 development 唯一 sign discovery，随后两段锁定复现，而不是预先选正或负。
