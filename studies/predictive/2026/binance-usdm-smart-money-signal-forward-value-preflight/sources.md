# 来源与相邻证据

访问日期：2026-07-26。

## 官方一手来源

- Binance，聪明钱信号页面：<https://www.binance.com/en/smart-money/smart-signal>
- Binance，如何使用合约聪明钱信号：<https://www.binance.com/zh-CN/support/faq/detail/197ed63fbca34124bae53d8e6d4c9d29>
- Binance Developer Documentation：<https://developers.binance.com/en/docs/introduction>

官方 FAQ 给出聪明钱与巨鲸筛选标准、优势流/优势仓位定义、窗口差异，并明确“交易员用户包含了巨鲸用户”。Developer Documentation 明确只有门户中正式记录的接口属于受支持的开发者接口，未文档化行为可能无通知变更，不应作为生产依赖。

## 实际网页请求证据

通过未登录 Binance 网页会话检查网络请求，并用无 API Key 的普通 HTTP GET 复核：

- `/bapi/futures/v1/public/future/smart-money/signal/list`
- `/bapi/futures/v1/public/future/smart-money/signal/overview`
- `/bapi/futures/v1/public/future/smart-money/signal/details/stats`
- `/bapi/futures/v1/public/future/smart-money/signal/details/list`
- `/bapi/futures/v1/friendly/future/smart-money/top-trader/list`

未把公开交易员身份、浏览器设备标识或临时网页请求头写入研究目录。

## Halpha 内部相邻证据

- `research/studies/predictive/2026/btc-cftc-leveraged-money-next-week/`
  - 结果：`DOES_NOT_SUPPORT`
  - 与“专业/杠杆资金仓位变化具有方向价值”机制相邻；开发样本方向均值和命中率为正，但未通过 HAC 显著性，也未可靠超过动量或始终做多。
- `research/studies/predictive/2026/btc-binance-daily-taker-imbalance-next-day-transfer/`
  - Binance 来源契约停止，未形成目标预测结果。
- `research/studies/strategy-candidate/2026/quarter-hour-1m-order-imbalance-12h/`
  - 结果：`DOES_NOT_SUPPORT`
  - 六个 Binance USDⓈ-M 合约的 1 分钟 taker imbalance 代理在计入成本后为负。

这些结果不能替代对本信号的检验，但共同反对“看到优势资金流就直接跟单”的默认假设。

## 相关研究

- Kim & Hansen, *The Quarter-Hour Effect: Periodic Algorithmic Trading and Return Predictability in Cryptocurrency Futures*: <https://arxiv.org/abs/2607.09426>
- Kogan, Makarov, Niessner & Schoar, *Are Cryptos Different? Evidence from Retail Trading*: <https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4289513>

相关研究支持“交易流结构可能含信息”与“加密交易行为具有动量特征”的机制可能性，但没有检验 Binance 这套按近 30 日盈利筛选的聪明钱人群，也没有解决本接口的真实可得时间、动态入选、重叠人群与页面接口稳定性问题。
