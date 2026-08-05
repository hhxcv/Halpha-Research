# 来源与设计影响

## 1. Alternative.me 官方指数说明与 API

- 指数与方法说明：
  <https://alternative.me/crypto/fear-and-greed-index/>
- API 文档与示例：
  <https://alternative.me/crypto/fear-and-greed-index/#api>
- 历史值接口：
  <https://api.alternative.me/fng/?limit=0>

官方页面直接影响本次预检的事实：

- 指数每日更新，当前版本只针对 Bitcoin。
- 公开权重为波动 25%、市场动量/成交量 25%、社交媒体 15%、调查 15%（当前暂停）、
  dominance 10%、Google Trends 10%。
- 波动项比较当前波动和最大回撤与 30/90 日均值；动量/成交量项也比较 30/90 日状态。
- 页面没有给出组成项的数据供应方、精确标准化公式、暂停调查后权重处理或历史方法版本。
- API 的描述是取得 latest data；`limit=0` 可返回所有当前可用历史行，但文档只定义值、
  分类和日期，没有逐行 `first_public_time`、revision id 或历史版本。
- `time_until_update` 只随最新一行返回，不能恢复过去每天何时首次可用。
- 固定日期图片能证明当前服务器对某日期返回的图像，但页面没有承诺图片不可变，也没有校验和
  或修订记录。

官方页面列出的权重在调查暂停时仍合计 100%，但实际参与项的公开非暂停权重只合计 85%；
页面没有说明重分配或替代规则。这进一步阻止精确独立重建。

## 2. 同行评审研究动机

- Mengxi He, Lihua Shen, Yaojie Zhang, Yi Zhang,
  “Predicting cryptocurrency returns for real-world investments: A daily updated and accessible
  predictor,” *Finance Research Letters* 58 (2023), 104406.
  DOI: <https://doi.org/10.1016/j.frl.2023.104406>
- 出版商摘要与方法片段：
  <https://www.sciencedirect.com/science/article/abs/pii/S154461232300778X>
- OpenAlex 书目记录：
  <https://api.openalex.org/works/https://doi.org/10.1016/j.frl.2023.104406>
- Semantic Scholar 书目记录：
  <https://api.semanticscholar.org/graph/v1/paper/DOI:10.1016/j.frl.2023.104406>

出版商页面公开的信息：

- 使用简单单变量回归
  `r_(t+1:t+h) = alpha + beta * FG_t + epsilon_(t+1:t+h)`；
- 研究 1 日至 1 周预测期限；
- 报告 BTC、ETH 与一个市场指数的样本内外预测力和投资经济价值。

开放书目记录均把论文标为 closed access，且没有开放 PDF；本次检索没有找到作者公开代码、
数据快照或可核对的逐日输入版本。出版物主张是继续研究的依据，不是对当前历史 API 的 PIT
认证。

## 3. 可推导但必须另行检验的机制

FG 不是与 BTC 价格独立的纯情绪测量。供应方公开说明至少 50% 名义权重直接使用 BTC
波动/回撤、动量/成交量，dominance 也含 BTC 市值。任何预测研究必须先与同可用时点、同窗口的
纯价格/量基线比较；否则只能证明一个不透明的技术指标与未来收益有关，不能证明社交、搜索或情绪
提供增量信息。

