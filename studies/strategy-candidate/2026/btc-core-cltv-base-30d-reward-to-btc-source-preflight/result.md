bounded_research_conclusion: DOES_NOT_SUPPORT

# Core CLTV 基础层 30 日滚动候选结果

```yaml
status: NO_GO_FIXED_CONVERSION_PATH_DOES_NOT_EXIST
research_conclusion: DOES_NOT_SUPPORT_STOP_BEFORE_OUTCOMES
historical_reward_outcomes_opened: false
historical_price_outcomes_opened: false
strategy_backtest_created: false
demo_action: NONE
wallet_account_timelock_claim_order_action: NONE
candidate_increment: 0
```

## 结论

固定候选 `BTC_CORE_CLTV_BASE_30D_REWARD_TO_BTC_V1` 不成立。它预注册的兑现路径为
Binance `COREUSDT → BTCUSDT`，而 2026-07-24 的官方 symbol metadata 返回：

```json
{"code":-1121,"msg":"Invalid symbol."}
```

同一探针中 `BTCUSDT` 返回 `TRADING` 且允许 spot，因此不是整个 Binance public
API 的不可达问题。冻结路径的第一腿客观不存在，无法按规则把 CORE reward 兑现成
terminal BTC。

本研究明确禁止探针后更换交易场所，故不以其他 CEX、DEX、Convert 或期末理论估值
救援。停止发生在任何历史 CORE reward、CORE price、BTC price 或本地策略结果
启封之前，候选增量为 `0`。

## 保留的来源事实

有界探针仍保存了后续研究可复核的当前来源边界：

- Core chain id 为 `0x45c`，获取时 block `37,184,642`、staking round
  `20,658`；
- 官方 staking API 返回 34 个 validator，其中 aggregate 声明 22 active；
- 当前聚合有 1,773 BTC stakers、`2,462.66547028 BTC` staked；
- validator schema 含 current `estimatedBTCRewardRate`，但不含历史序列，也不
  能据此回填历史选择；
- 当前最高值示例为 `0.0059`，仅是 schema 暴露，不是 expected return、回测或
  选参依据；
- 七个 system contract 的当前 bytecode 已保存并计算 SHA-256，但尚未把每个历史
  upgrade block 绑定到源码；
- reward-rate endpoint、历史 logs、历史 klines 和账户数据均未请求。

具体 code identity、状态分组和响应 hash 见 `results.json` 与
`evidence/source-probe-manifest.json`。

## 首次探针失败与修复

第一次脚本在保存四个 Core current 响应后遇到 Binance HTTP 400 并 fail-fast。
第二版只增加结构化 HTTP error body/status 的保存能力，端点和规则不变；修复
SHA-256 已写回 checkpoint。它完整保存了 400 body 和其余冻结端点，未扩大来源。

## 方向并未被整体否决

本结论只否决“Binance 固定兑现路径”的候选，不等于否决所有 Core CLTV staking。
独立 prior-art 审查在本题停止后识别出 OKX 的 `CORE-USDT → BTC-USDT` 公开市场，
并指出 Core staking 在理论上可由 Bitcoin tx、Core system-contract events 和逐
round reward 公式重演。

这只能支持另开一个新候选，不能修改本题。新候选在看到任何历史收益前必须：

1. 先固定 OKX instrument、两腿执行、手续费、滑点、充提和故障口径；
2. 按 Launch/Fusion/Athena/Theseus/Hermes 分段绑定 Core chain upgrade、
   bytecode 和 source commit；
3. 重建逐 round validator active/jail/commission、reward、BTC denominator 和
   dual grade，不能用 current API 回填；
4. Hermes 后处理 `Channel.sol` 缺事件的 commission 状态，或严格排除
   `channelId != 0`；
5. 在离线/regtest/testnet 验证 P2WSH 构造、redeem-script 备份和到期赎回。

独立协议安全审查已经完成，结论为
`CONDITIONAL_GO_TO_OFFLINE_SOURCE_AND_TESTNET_RECOVERY_PREFLIGHT_ONLY`：
canonical CLTV principal 没有 validator slash 分支，但 Core 合约只校验 script
前缀和 output hash，不验证完整 owner-only 尾部。因此只有在逐字节脚本核验和
Bitcoin-only testnet 恢复通过后，才值得考虑资金型验证。详见
`protocol-review.md`。它不自动获得 Demo 或资金权限。
