# 来源

访问日期：2026-07-23。

1. The Investor's Podcast Network,
   [The Bitcoin Mayer Multiple](https://www.theinvestorspodcast.com/bitcoin-mayer-multiple/)。
   当前页面定义 `价格 / 200DMA`，并明确描述每日新增 100 美元的阈值模拟：
   `MM < x` 时买入当天新增资金，`MM >= x` 时只积累当天法币。页面同时说明等待回到
   1.5 的增强规则未展示。该页面在 2018 年更新、2023 年修改，不能当作不可变首发快照。
2. CoindicatorBot,
   [Bitcoin Mayer Multiple, 2017-12-13](https://rstudio-pubs-static.s3.amazonaws.com/339183_e90b91d6c791456b9f84ab9af896c6ad.html)。
   同期独立复现明确使用 200 日简单移动平均线，并报告 2.4 水平；其数据为
   Blockchain.info 且自行处理非逐日观测，所以只能核对公式公开时点，不能替代原始
   回测数据合同。
3. Glassnode,
   [Is a Bitcoin Bottom in?, 2022-02-07](https://research.glassnode.com/the-week-onchain-week-06-2022/)。
   在当期 MM 已跌破 0.8 时，将 0.8 与 2015、2018、2020 的严重回撤/投降事件关联；
   内容是历史估值解释，不是完整交易规则。
4. Glassnode,
   [The Week On-chain 18, 2022-05-02](https://research.glassnode.com/the-week-onchain-week-18-2022/)。
   后续把 0.8 描述为历史低分位区域，仍未给出与 2.4 配对的可执行仓位转换规则。
5. Stephan Livera Podcast,
   [SLP109 — Preston Pysh, 2019](https://stephanlivera.com/episode/109/)。
   创作者讨论主动择时难以稳定超过持有、税务影响及自身退出/重入中的运气，不能作为
   可复制超额收益证明。

没有找到足以支持“2014/2015 首发”的同期一手材料，也没有找到经同行评审、计入现实
成本、使用发布后数据并证明 `0.8 买 / 2.4 卖` long/cash 规则绝对超过 B&H 的研究。

