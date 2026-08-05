# 来源登记

## 固定实现

- JoinMarket legacy 仓库  
  <https://github.com/JoinMarket-Org/joinmarket-clientserver>
  - 2026-04-27 后为 archived；
  - 仅用于解释历史实现，不作为可部署组件。
- legacy 最终版 `v0.9.12`  
  <https://github.com/JoinMarket-Org/joinmarket-clientserver/releases/tag/v0.9.12>
  - tag dereference commit:
    `77a426c504cbf6fa56ba0316dfd8da63a76d2bbf`
- legacy 最终发布说明  
  <https://github.com/JoinMarket-Org/joinmarket-clientserver/blob/master/docs/release-notes/release-notes-0.9.12.md>
- 当前维护实现 JoinMarket NG  
  <https://github.com/joinmarket-ng/joinmarket-ng>
- 本预检固定版本 `0.34.2`  
  <https://github.com/joinmarket-ng/joinmarket-ng/releases/tag/0.34.2>
  - tag commit:
    `2bf118134e07661d479181fea2d13e9778c82e2d`
- JoinMarket NG maker 文档  
  <https://joinmarket-ng.github.io/joinmarket-ng/README-maker/>
- JoinMarket NG 安全说明  
  <https://joinmarket-ng.github.io/joinmarket-ng/technical/security/>
- JoinMarket NG 隐私说明  
  <https://joinmarket-ng.github.io/joinmarket-ng/technical/privacy/>

## 协议与选择机制

- legacy fidelity bond 设计说明  
  <https://joinmarket-org.github.io/joinmarket-clientserver/fidelity-bonds.html>
  - 用于核查 bond 的定期锁定、公开性和加权选择语义；
  - 不把旧文档中的默认配置外推到 NG。
- JoinMarket NG 主网分析与 maker clustering  
  <https://joinmarket-ng.github.io/coinjoin-simulator/mainnet-deanon.html>
  - 数据窗口：2025-05-01 至 2026-05-01；
  - 提供 CoinJoin、maker slot、聚合 maker fee 和 watcher 局限；
  - 属外部既有研究，不是本研究的策略回测结果。
- 对应数据与分析源码  
  <https://github.com/joinmarket-ng/coinjoin-simulator>
  - 正式重开前必须再固定数据与源码 commit，并保存原始文件哈希；
  - 本轮未运行其主网结果计算。

## 学术先验

- Malte Möser, Rainer Böhme,
  “The price of anonymity: empirical evidence from a market for Bitcoin
  anonymization,” *Journal of Cybersecurity* 3(2), 2017.  
  <https://doi.org/10.1093/cybsec/tyx007>
  - 研究 2015–2016 年早期 JoinMarket 订单簿和链上成交；
  - 观察供给过剩和费率竞争；
  - 早于 fidelity bond，不能直接外推 2026 年收益。

## 来源边界

- 公开 maker offer feed 没有单一权威历史视图；
- 链上交易只能证明已发生的结果，不含全部未成交报价、在线状态、拒绝和选择随机性；
- 外部聚合研究不能替代新 maker 的逐时点可成交性；
- 当前安全说明不能替代完成并公开的外部审计报告；
- 未来前瞻 watcher 可改进订单可见性，但不自动产生主网成交概率或净收益证据。

本轮未访问钱包、节点、凭证、账户或订单接口，也未付费获取数据。
