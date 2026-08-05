# 预注册

## 身份与主张

- `research_type`: `STRATEGY_CANDIDATE`
- `candidate_family_id`: `BTC_COINDESK_BTIS1_BINANCE_SPOT_TRANSFER_2026`
- `baseline_commit`: `60ca3a1a593ae5dd7e3ce4a5b4f18011435e0c92`
- `external_index`: `CoinDesk Bitcoin Trend Indicator Series 1 Index (BTIS1)`
- `external_launch_date`: `2023-10-13`
- `evaluation_first_rebalance`: `2023-10-16`
- `terminal_mark_date`: `2026-06-30`
- `product_effects`: `NONE`

最强主张：BTIS1 的外部固定五档趋势配置迁移到 Binance Spot 后，在现实延迟与双层换手成本下，
以至少 10% 的 stress 终值优势超过同起点 1x BTC B&H、保持绝对盈利、把最大回撤降低至少
10 个百分点，并在两个连续子区间都跑赢 B&H。

## 价格与 BTI

1. 从 Binance Spot BTCUSDT 官方 `1h` UTC kline 取得纽约当地每天 15:00 开始小时的 close，
   作为当日 16:00 ET 参考价。
2. 参考价使用 `round(value, 2)`；若 Binance tick 已为两位，结果不变。
3. 对半衰期 `h in [1,2.5,5,10,20,40]`：
   - `lambda_h = 0.5 ** (1/h)`
   - `NF_h = 1 / (1 - lambda_h ** 180)`
   - `MA_h,t = sum(i=0..179, (1-lambda_h)*lambda_h**i*NF_h*P_(t-i))`
4. 价格日期必须为连续日历日；`i=0` 是当前日，`i=179` 是最旧日。
5. 四个分量分别比较 `1>=5`、`2.5>=10`、`5>=20`、`10>=40`；短均线大于等于长均线时
   为 +1，否则 -1。
6. 原始 BTI 为四个 ±1 的算术平均，只能是 `-1,-0.5,0,0.5,1`。

## 应用状态与再平衡日

- 从首个拥有 180 个连续参考日且为非假日周一至周五的日期起重建 applied indicator。
- 首个 applied indicator 等于当日 raw BTI。
- 后续每个合格日，raw BTI 先转换为有序档位
  `[-1,-0.5,0,0.5,1]` 的索引；相对上次 applied index 最多上移或下移 2，得到新 applied。
- applied 不变时不触发再平衡；变化时目标 BTC 权重为
  `(applied + 1) / 2`，即 0/25/50/75/100%。
- 经济评价只采用 2023-10-16 起的状态和动作；此前只建立因果状态。

### Federal Reserve 标准闭行日

使用下列机械规则，除此以外不增加临时/地方闭行：

- New Year 1/1、Independence 7/4、Veterans 11/11、Christmas 12/25，以及自 2021 年起的
  Juneteenth 6/19：
  落周日则次周一闭行；落周六不把周五列为 Reserve Bank 闭行。
- MLK：1 月第三个周一。
- Washington’s Birthday：2 月第三个周一。
- Memorial：5 月最后一个周一。
- Labor：9 月第一个周一。
- Columbus：10 月第二个周一。
- Thanksgiving：11 月第四个周四。

## 执行与成本

- 合格日 D 的当日 BTI 在约 16:10 ET 后可得；BTIS1 20:00 ET 再平衡。
- base：D 21:00 ET 的 Binance 1h open，成本为交易名义的 0.002。
- stress：D 22:00 ET 的 Binance 1h open，成本为交易名义的 0.005。
- 资本从 1 开始；持有 BTC 数量与零收益 USDT 现金，无杠杆、做空、借贷、收益或返佣。
- 设交易前权益 `E`、当前 BTC 名义 `x`、目标权重 `w`、成本率 `c`。目标 BTC 名义 `y`
  必须满足 `y=w*(E-c*abs(y-x))`：
  - 若 `w*E >= x`，`y=w*(E+c*x)/(1+w*c)`；
  - 否则 `y=w*(E-c*x)/(1-w*c)`。
- 成本为 `c*abs(y-x)`，现金为 `E-y-cost`；非有限、负现金超出 1e-10 或权重误差超过
  1e-12 均失败。
- 2026-06-30 在 base/stress 各自 21:00/22:00 ET 价格盯市，不执行当日新目标、不清仓。

## B&H 与区间

- B&H 在 2023-10-16 对应场景首次执行价投入：
  `btc=1/(price*(1+cost))`，现金为零；期末同场景价格盯市，不卖出。
- 完整评价从首次执行到 2026-06-30 期末盯市。
- `EARLY`：2023-10-16 应用目标；2025-02-21 对应执行价只盯市、不应用边界目标。
- `LATE`：资本重置为 1，在 2025-02-21 应用当日目标；2026-06-30 盯市。

## 指标与门

- `terminal`
- `relative_to_bh = strategy_terminal / bh_terminal - 1`
- `maximum_drawdown`：包含初始 1 和每个日历日在对应场景固定执行时点的成本后盯市权益；
  这是固定日频抽样回撤，不覆盖小时内或分钟内回撤
- `mdd_improvement = strategy_mdd - bh_mdd`
- turnover、平均实际 BTC 权重和再平衡次数只作诊断

当前原始对象身份、公式、假日和从原始对象确定性重算通过后，八项经济门为：

1. `base.strategy_terminal > base.bh_terminal`
2. `stress.strategy_terminal > stress.bh_terminal`
3. `stress.strategy_terminal > 1`
4. `stress.relative_to_bh >= 0.10`
5. `base.mdd_improvement >= 0.10`
6. `stress.mdd_improvement >= 0.10`
7. `EARLY.stress.relative_to_bh > 0`
8. `LATE.stress.relative_to_bh > 0`

全部通过才 `SUPPORTS_WITHIN_SCOPE`；身份/确定性重算失败为 `INSUFFICIENT_EVIDENCE`；经济失败为
`DOES_NOT_SUPPORT`。

## 顺序与封印

1. 完成来源、语义、代码和无市场结果的合成自检；
2. 封印 `README.md`、`sources.md`、`preregistration.md`、`checkpoint.json`、`study.py`；
3. 才取得并校验官方 Binance ZIP/checksum；
4. 数据预检后计算一次，再从当前校验过的原始对象确定性重算；
5. digest 完全相同后才评价经济门。

结果后不得改变公式、日期、日历、执行、成本、门或加入辅助过滤器；技术修复不得改变冻结语义。

## 已知暴露

项目知道 BTC 的广泛历史；CoinDesk 已展示样本内/回填历史及指数 factsheet；本题属于外部规则
约束的发布后历史迁移，不是盲测。封印前不请求或计算本迁移的 BTI 路径、仓位、交易、终值、
回撤或相对 B&H。
