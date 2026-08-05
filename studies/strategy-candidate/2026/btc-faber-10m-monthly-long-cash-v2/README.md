# BTC Faber 10M 月频 long/cash — 完整来源尝试 v2

## 当前状态

这是已经完成固定历史评价的 `STRATEGY_CANDIDATE`，候选 ID 为
`FABER_10M_BTCUSDT_SPOT_LONG_CASH_NEXT_1M_V2`。

- `checkpoint.json` 保留启封前的历史状态 `DRAFT_AWAITING_ROOT_INDEPENDENT_REVIEW_BEFORE_SEAL`，不改写。
- 后续 seal、fetch、preflight、lock、analyze、replay 和 qualify 已完成；当前结论为
  `SUPPORTS_WITHIN_SCOPE`，证据强度为中等，详见 `evidence/result.md`。
- 主路径、独立 replay 和 qualification 的 core digest 一致；406 个来源对象的精确
  URL、相对身份、字节数和 SHA-256 保存在 Git 内 `evidence/source-objects.json`。
- 该结论只支持把候选计入以后可能的前向验证选择，不授权 Demo、产品接入、账户、资金
  或订单操作。
- v1 因一个官方 ZIP 与 CHECKSUM 不一致而停止且保持 `CANNOT_DETERMINE`；独立的
  v2 恢复探针随后用两轮 hash/member/CRC 证明该对象当前已恢复一致，但没有解析
  价格。该恢复结果只授权本目录重新封印和从头获取，不修改规则或 v1 结论。
- 启封前五个语义文件的 digest 仍不包含后续的 `seal.json`、`pre_result_review.json`
  和 `evidence/`；这保证后续证据没有倒签为预注册内容。官方 raw objects 与运行所需
  fetch manifest 仍在显式指定的 Git 外 `data-root`，Git 内清单只负责精确身份和重取。
- 预检目录
  `research/studies/strategy-candidate/2026/btc-predetermined-monthly-trend-long-cash-source-preflight`
  保留为来源选择历史；本目录没有重新选择规则。

## 唯一问题

在 Binance Spot BTCUSDT 上，BTC 诞生前公开的 Faber 10 个完整 UTC 月趋势规则，以
下一月固定 `00:01Z` 开盘执行、1x BTC/零收益 USDT、base `15bp` 与 stress `30bp`
单边成本实现后，能否在固定 full 历史及三个重置 context 中，通过同起止、同成本
1x BTC buy-and-hold 的绝对终值、MDD、稳定性和行动样本门？

该问题属于已经暴露的 BTC 价格趋势 long/cash 家族。即使全部门通过，也只可形成
`SUPPORTS_WITHIN_SCOPE`：允许项目所有者另行考虑是否授权 Demo 或 paper forward
validation；本研究不授权 Demo、产品接入、账户访问、资金使用或订单。

## 固定规则摘要

- 完整 UTC 月 `m` 的最后一个日线 close 为 `C_m`。
- `C_m > mean(C_m,...,C_m-9)` 时下一月目标为 1x BTC，否则为现金；等号归现金。
- 必须先有 10 个连续完整月。
- 只有月线闭合后才能计算；固定在下一月 `00:01:00Z` 的 Binance Spot `1m` open
  执行。不得使用月末同 close、`00:00` 或邻近分钟。
- USDT 收益为 0；无杠杆、做空、借贷或 funding。
- 目标不变不交易；目标变化按变动的全部名义财富支付一次单边成本。
- 每个 full/context 都从 `1 USDT` 和现金状态独立重置；终点固定在
  `2026-07-01T00:01:00Z` 或相应 context 终点，强制卖出 BTC 回到 USDT。

完整合同见 [preregistration.md](preregistration.md)，机器可核对版本见
[checkpoint.json](checkpoint.json)。

## 外置来源合同

唯一官方来源根为 `https://data.binance.vision/data`：

1. `2017-09..2026-06` 的 106 个
   `spot/monthly/klines/BTCUSDT/1d/BTCUSDT-1d-YYYY-MM.zip` 及同路径
   `.CHECKSUM`，用于月末信号、日频 low/close 路径。
2. `2018-07..2026-07` 每月首个 UTC 日的 97 个
   `spot/daily/klines/BTCUSDT/1m/BTCUSDT-1m-YYYY-MM-01.zip` 及同路径
   `.CHECKSUM`。完整 1440 分钟用于结构检查，并固定消费三项：row 0 的 low 作为执行前
   minute-0 风险点、row 1 的 open 作为 `00:01` 执行价、rows 1..1439 的 low 最小值作为
   执行后首日风险点。

合计 203 ZIP + 203 CHECKSUM。每个 key 必须唯一绑定预定对象；毫秒/微秒时间戳会逐行
精确识别。checksum、ZIP member、CRC、12 列 schema、UTC 网格、缺口、重复或 OHLC
逻辑任一失败即停，不插值、不换源。

`fetch` 使用全新临时目录全量获取并在完成后原子切换；任何失败都会清理本次临时目录，
不复用局部碎片。官方 GET 最多尝试五次，明确覆盖
`ConnectionError`、`http.client.IncompleteRead`、远端断链、连接重置、timeout、
`URLError` 和可重试 HTTP 状态；4xx（429 除外）直接失败。每次 GET 前固定节流 0.5 秒。

## 预定命令序列

根代理独立审查前只允许运行无网络的静态检查、compile 和 `self-check`/`identity`。
可靠顺序固定为：

1. draft 只有五个语义文件；
2. 独立审查者静态审查并以消息向 root 报告，不先写 review 文件；
3. root 执行 `seal`，在 study 内生成 `seal.json`；
4. 同一独立审查者重新验证当前 seal，再执行 `record-review` 写入与该 seal 绑定的
   study 内 `pre_result_review.json`；
5. fetch 必须先验证该 review 凭证。

之后选择一个全新的 Git 外 raw data root：

```powershell
python study.py seal --sealed-by root
python study.py record-review --reviewed-by <same-independent-reviewer>
python study.py fetch --data-root <external-data-root>
python study.py preflight --data-root <external-data-root>
python study.py lock --data-root <external-data-root>
python study.py analyze --data-root <external-data-root>
python study.py replay --data-root <external-data-root>
python study.py qualify --data-root <external-data-root>
```

顺序不可跳过：

- `seal`：把本目录五个语义文件的 SHA-256、checkpoint digest 和固定来源对象合同写入
  study 内 `seal.json`；不修改 checkpoint，也不要求 review 文件预先存在。
- `record-review`：只允许同一独立审查者在 seal 后运行；重新验证当前五文件与 seal，
  再写入 study 内、绑定当前 seal SHA/digest 的 `pre_result_review.json`。
- `fetch`：原子获取并校验 406 个官方对象，生成外部 canonical fetch manifest。
- `preflight`：只做来源、时间、schema、完整性和 consumed-key 绑定；不计算方向或收益。
- `lock`：把 seal、来源 identity、preflight 和所有规则/门摘要锁定在结果前。
- `analyze`：先建立目标行动账本。full 少于 4 次切换或任一 context 少于 1 次时，
  直接 `INSUFFICIENT_EVIDENCE`，不计算经济指标；样本足够才打开经济结果。
- `replay`：从当前官方字节重新解析，并用独立的财富比率算法重算，与主路径的
  18 位小数规范结果逐项比对。replay 有独立的 raw ZIP/CSV、epoch、Decimal、schema、
  UTC grid 解析器、monthly-close/SMA/action-ledger、期间/行动/执行价/首日风险访问、
  MDD、权益路径 digest、scenario 汇总、经济门和完整 core 结论路径；不得调用 primary
  的 parser、source scan、signal ledger、风险/路径计算、scenario、gate 或 core。
  两路只共享 canonical JSON/Decimal 格式、冻结常量与 dataclass，以及 seal/manifest
  身份验证；内嵌 synthetic 自检同时用 `co_names` 与 AST 审计该调用边界。
- `qualify`：再次校验当前字节、seal、lock、analysis 与 replay，再按固定门给出一个
  有界结论。

raw objects 与运行所需 fetch manifest 只存在于 `<external-data-root>`；其 406 个对象的
精确来源和字节身份另保存在 Git 内 `evidence/source-objects.json`。preflight、lock、
analysis、replay、qualification 等小型 evidence 已写入 study 内 `evidence/` 并保留。

## 当前允许的验证

```powershell
ruff check --no-cache research/studies/strategy-candidate/2026/btc-faber-10m-monthly-long-cash-v2/study.py
python -B -c "from pathlib import Path; source=Path(r'research/studies/strategy-candidate/2026/btc-faber-10m-monthly-long-cash-v2/study.py').read_text(encoding='utf-8'); compile(source, 'study.py', 'exec'); print('MEMORY_COMPILE_OK')"
python research/studies/strategy-candidate/2026/btc-faber-10m-monthly-long-cash-v2/study.py self-check
python research/studies/strategy-candidate/2026/btc-faber-10m-monthly-long-cash-v2/study.py identity
```

`self-check` 只生成内存 synthetic bars，不访问网络、不读真实数据、不写文件。

## 停止与结论

- 来源或 replay 身份不一致：`CANNOT_DETERMINE`。
- 行动样本不足：`INSUFFICIENT_EVIDENCE`，且不开放经济门。
- 样本足够但任一经济门失败：`DOES_NOT_SUPPORT`，不得开启 200d、MOP、3–12M、
  阈值、缓冲或费用近邻。
- 全部门通过：`SUPPORTS_WITHIN_SCOPE`，只限暴露历史中的这一个趋势同族候选进入
  另行授权的 Demo/paper forward validation 考虑。
