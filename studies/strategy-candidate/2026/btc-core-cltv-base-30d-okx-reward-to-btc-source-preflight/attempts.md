# 尝试记录

## 2026-07-24 — 预注册

- 冻结独立候选 `BTC_CORE_CLTV_BASE_30D_OKX_REWARD_TO_BTC_V1`；
- 保留前一 Binance 路径候选的 `NO_GO`，未修改其规则或结论；
- 当前只允许 G1 的两个 OKX public instrument 请求；
- 历史 reward、price、candles、fees、account 和本地策略结果均未启封；
- 未创建钱包、timelock、claim、transfer、deposit、withdrawal、order 或 Demo。

## 2026-07-24 — G1 current instrument 探针

- `source_probe.py` 的 SHA-256 与 `checkpoint.json` 完全一致；
- 一次请求两个预注册的 OKX public instrument endpoint；
- `CORE-USDT` 与 `BTC-USDT` 均返回 HTTP 200、API `code=0`、唯一 SPOT row 和
  `state=live`；
- 原始响应和 manifest 已保存并哈希；
- 未请求 ticker、book、trade、candles、reward、fee、currency、account 或
  本地策略结果；
- G1 判定：`PASS_TO_G2_OFFICIAL_SCHEMA_REVIEW`；
- 候选增量仍为 0；当前存在交易对不证明历史可交易、成本可复核或策略盈利。

## 2026-07-24 — G2 官方 schema 与成本来源审查

- 仅阅读 OKX 官方 API 文档和官方费率说明，未调用 candle、fee、currency、
  account 或其他新 endpoint；
- history-candles 为匿名 Market Data，官方说明支持 1H、时间戳分页、完成标记和
  quote volume，但只笼统承诺“recent years”；
- 全球与地区官方文档对单页最大条数出现 300/100 差异，因此即使继续也只能冻结
  `limit=100` 后做有界 schema probe；
- 精确 trade fee 由认证的 account endpoint 返回；当前全球普通用户两腿 taker
  均为 10 bp，只能作为当前公开假设，不能回填账户历史；
- CORE 充值网络、`canDep`、到账确认、BTC `canWd` 与固定提现费来自需认证且受
  KYC 实体影响的 funding-account currencies endpoint；
- 未找到官方公开、可分页的历史充值网络状态、到账延迟或提现费来源；
- 固定高提现费只能覆盖金额，不能证明 CORE 在某历史时点能于 168 小时内转入
  OKX；
- G2 判定：`STOP_HISTORICAL_TRANSFER_PATH_NOT_REPLAYABLE`；
- 历史 reward、price 和本地策略 outcome 继续保持未打开。
