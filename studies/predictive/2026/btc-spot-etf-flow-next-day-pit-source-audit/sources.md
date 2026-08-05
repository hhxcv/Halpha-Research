# 来源与适用性

访问日期：2026-07-23。

## 直接研究

1. Lim，
   [The Price Impact of Spot Bitcoin ETF Flows](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6592830)。
   2024-01 至 2025-04、313 个交易日版本报告次日 Newey–West 显著性，同时指出收益会驱动
   后续流量，并把长期表面漂移解释为流量持续性；控制未来流量后单次冲击反转。

2. Lim，
   [Liquidity Fragmentation and the Price Impact of ETF Flows](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=6567058)。
   扩展到 2026-04、563 个交易日的版本改变了 OLS/IV 数值，并称冲击直至 250 日不反转。
   两稿不能被当作稳定的独立复现。

3. Lim，
   [公开复现仓库](https://github.com/boonchuan/btc-etf-price-impact)。
   单次 2026 提交，无顺序开发/评价/确认；主回归直接按日期合并 Farside 和 Yahoo 日线，
   `leadR=shift(-1)`，没有证明每日完整流量在目标日线边界前已经可见；无交易成本或 B&H。

4. Mazur 与 Polyzos，
   [Spot ETF Flows and Bitcoin Price](https://papers.ssrn.com/sol3/Delivery.cfm/5452994.pdf?abstractid=5452994&mirid=1&type=2)。
   样本仅覆盖 2024-01-11 至 2024-03-11；累计流量与价格水平的高 R²不是日流量对次日收益
   的样本外预测。

5. Oefele，
   [Bitcoin ETF Flows and Returns](https://doi.org/10.1016/j.econlet.2025.112304)。
   同行评审结果把当日 BTC 价格变化识别为当日净流量的主要驱动，构成反向因果证据。

6. 纽约联储，
   [Do Exchange-Traded Products Improve Bitcoin Trading?](https://libertystreeteconomics.newyorkfed.org/2024/05/do-exchange-traded-products-improve-bitcoin-trading/)。
   讨论流量与上涨的反馈，并指出 ETF 成交量相对永续市场较小；不是收益预测策略研究。

7. 美联储，
   [Crypto ETPs: Liquidity and NAV Premium](https://www.federalreserve.gov/econres/notes/feds-notes/crypto-etps-an-examination-of-liquidity-and-nav-premium-20250328.html)。
   研究流动性和 NAV 偏离；其流量项并未提供可迁移的次日收益规则。

## 数据和制度

8. Farside，
   [Bitcoin ETF Flow — All Data](https://farside.co.uk/bitcoin-etf-flow-all-data/) 与
   [更新说明](https://farside.co.uk/page/2/)。
   页面通常在美国晚间至夜间更新，但没有固定完整时点、版本和修订历史；分项缺失时的
   `Total=0.0` 不能解释为真实零流量。

9. SEC，
   [SEC Permits In-Kind Creations and Redemptions for Crypto ETPs](https://www.sec.gov/newsroom/press-releases/2025-101-sec-permits-kind-creations-redemptions-crypto-etps)。
   2025-07-29 制度变化使份额流和发行人公开市场 BTC 买卖之间的映射不再固定。

10. [CRSP 订阅说明](https://www.crsp.org/subscription-information/) 与
    [Databento 价格](https://databento.com/pricing/)。
    它们说明可用替代数据并非当前免费、官方、全基金且带历史首次可得版本的闭环。

