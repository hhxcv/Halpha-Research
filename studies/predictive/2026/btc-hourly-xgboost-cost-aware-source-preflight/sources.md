# 来源与筛选依据

访问日期：2026-07-23。

1. Bysik, A. and Ślepaczuk, R. (2026), *Machine Learning-Based Bitcoin Trading Under Transaction Costs: Evidence From Walk-Forward Forecasting*：
   - [arXiv 摘要](https://arxiv.org/abs/2606.00060)
   - [arXiv HTML 正文](https://arxiv.org/html/2606.00060)
   - 正文声明数据为 Binance BTC/USDT USD-M 期货 OHLCV，原始样本为 2017-12-01 至 2026-01-01；采用 12 个月训练、3 个月验证、3 个月测试的 27 折滚动前推。
   - 论文报告的成本门槛为 `abs(forecast) > lambda * cost * turnover`，主规格 `cost=0.001`、`lambda=2.0`。
   - 论文表 8 明确报告：成本门槛策略相对买入持有的 Sharpe 差异经 Holm 校正后均不显著。
   - 论文成本敏感性表中，长仓 `lambda=2.0` 是所列 `0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0` 网格的最高年化收益点；正文没有提供该主值在观察测试结果之前冻结的证明。
2. [Binance 官方公共数据说明](https://github.com/binance/binance-public-data)：
   - 区分 `spot` 与 `futures/um` 路径，并说明 USD-M Kline 文件来自 `/fapi/v1/klines`。
3. Binance 官方归档可达性 HEAD 核查：
   - `data/futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2018-01.zip`：HTTP 404。
   - `data/spot/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2018-01.zip`：HTTP 200。
   - `data/futures/um/monthly/klines/BTCUSDT/1h/BTCUSDT-1h-2020-01.zip`：HTTP 200。

这些检查只确认公开归档身份与方法披露是否足以进入研究；没有下载 Kline 内容，也没有计算任何候选结果。

