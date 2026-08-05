# Result

结论：`INSUFFICIENT_EVIDENCE`。

本题在 predictor-only preflight 即停止，没有计算或查看任何事件日期、事件后收益、基线
收益或 bootstrap 结果。固定的公开前回放至少要求 12 个 HashRate 事件、6 个独立重叠簇，
并要求每个固定时代至少有 2 个候选簇和 2 个价格对照簇。实际只有 11 个 HashRate 事件、
5 个候选簇；第一时代只有 1 个候选簇。80 个价格 10/20 均线交叉因 180 日标签连续重叠，
形成 1 个连通簇，也无法提供按时代独立的强对照。

这不是“哈希恢复后收益为负”的结论，而是可用历史无法以本题固定的 180 日标签支持
独立推断。它不否定完整 Hash Ribbons；本题从未测试“哈希恢复后再等价格动量确认”的
组合规则。缩短期限、切断连通簇、放宽时代门槛或加入价格确认都会改变问题，因此没有
用于救援。

数据质量本身通过：固定 Coin Metrics current-vintage 快照共 5,848 个连续有效日，原始
SHA-256 为 `a3db438f73d903d22a4260be36b85da784e2d3a5f5122b62ea21199b870f874d`。
证据身份如下：

- checkpoint SHA-256：`915fb9b18730da3ef67948005aca0d39a435762076ae24649d477d8e319f858c`；
- source manifest SHA-256：`9fba18608e85331e03ad64af76e647f9e0a1ba440320a9345f77db2259c39a00`；
- preflight SHA-256：`59ecdc75ea33c46a98052b1fb73c9cc4edcc8f536cc783401cd02af0c7f55119`，
  content digest `9de7cc6f8de7ffc2b90e20fa17103e3ca75038db789b13a9653a920e11263676`。

`post_publication_replay` 保持未打开；未创建策略、Demo、资金或真实账户动作。未来只有
积累到另行冻结的充分前向事件集，才可能改变“证据不足”，而不是靠重切现有历史。
