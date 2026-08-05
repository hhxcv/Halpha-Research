# 尝试记录

## 2026-07-23：父题结构停止后的独立数据合同

- 父题在任何 feature、target、model input、lock、系数、loss 或收益生成前，因要求
  所有 `1h` 连续并与每条 `1d` 完整聚合对账而停止。
- 已知来源事实只有：2017-08 至 2021-12 共 28 个相邻小时异常，26 个整小时缺口合计
  94 小时，另有 2 个非整点停盘/恢复间隔；尚未检查目标端点是否落入缺口。
- 新题保留父题全部经济与统计语义，只把数据合同缩到实际消费的官方 `1d` 特征和
  `01:00 open` / `23:00 close` 两个目标端点。缺失端点不补数，且事前固定全期和逐年
  99% 覆盖门。
- 复用父实现是为了保持一个拟合和评价来源；薄适配与父脚本 hash 都将由 checkpoint
  绑定。没有引入新三方库、测试文件或产品依赖。
- 截至本记录，没有读取订单流值、目标收益、模型结果或成本后策略结果；checkpoint
  未 seal，唯一允许的运行是语法检查和合成 self-check。

## 2026-07-23：独立预结果复核与合同闭合

- 第一轮只读复核指出：99% 缺失尚未贯穿阶段/pooled 评分，覆盖失败不会持久保存全部
  时间戳，共享缓存 seal 边界过宽，prepare 会在适配最终化前打印父成功状态。
- 修复后，阶段与 pooled 日期都严格等于冻结日历减去 preflight 记录缺失；覆盖失败
  会写入 checkpoint、manifest、adapter、父实现绑定的结构化停止证据；共享缓存只允许
  截至 2021-12 的父 phase-1 ZIP/CHECKSUM；prepare 仅在最终 lock 重读通过后输出成功。
- 第二轮复核补充了 interrupted `.partial` 边界：当前异常清理本次 final/partial，
  进程中断遗留物和 source-preflight-failure partial 都会阻止自动重试。
- 第三轮只读复核结论为 `APPROVE`。`ruff check`、Python 语法检查、父实现 hash、
  draft checkpoint 合同、共享缓存文件名白名单和扩展后的纯合成 self-check 均通过。
- 所有复核与修复均未 seal、fetch、prepare 或运行市场结果；没有读取缓存中的价格、
  订单流、target、系数、loss 或收益。

## 2026-07-24：phase 1 来源结构停止

- checkpoint 以 canonical digest
  `982dac6fda59c7473b95b14e5ea5e745382e76b6a9f2942b910d244ba5b2c80b`
  seal。106 个 phase-1 官方 ZIP 均通过当前相邻 `.CHECKSUM` 核对并作为
  `VERIFIED_REUSE` 绑定；没有替代或新增行情来源。
- prepare 在 model input、target、系数或损失计算前触发冻结的整点小时 close-time
  身份门。只读时间戳诊断从绑定归档重演出 13 个 `open_time` 位于 UTC 整点、但
  `close_time != open_time + 1h - 1ms` 的行；另记录 43 个非整点行。
- 异常不是单一毫秒舍入：持续时间包含 3,600,001ms、3,599,001ms、数秒/数十分钟的
  部分行，且 2020-12-21 14:00 UTC 行的 close-time 甚至早于 open-time。
- 按冻结合同不判断这些行是否“对结果无关”，不改成只校验 01:00/23:00、不换 REST
  或其他场所，也不删除异常行救援。结构化停止证据已写入
  `source_preflight_failure_phase_1_2020_2021.json`，canonical digest 为
  `dcf9d85b02f77c3460b75e94aecab65a2d8bae72543d53fe0c64e37f79e42476`。
- 结论为 `CANNOT_DETERMINE_SOURCE_STRUCTURE_STOP`。phase 2/3 保持未获取；本题没有
  生成预测候选或策略候选。

## 2026-07-24：不建立 consumer-only V3

- 在不计算订单流特征、目标收益、模型或策略结果的条件下，对已绑定 phase-1 归档做了
  一次只使用 `open_time` / `close_time` 的结构诊断。拟议 V3 只会消费次日
  `01:00 UTC` 行的 open 与 `23:00 UTC` 行的 close；任一必需行缺失、非整点或
  `close_time != open_time + 1h - 1ms`，该 origin 即为不完整，不填充或替换来源。
- 1596 个 stage-bounded origin 中 1590 个结构完整，总体覆盖率
  `99.6240601504%`；逐年为 2017 `100%`、2018 `98.6301369863%`、2019
  `100%`、2020 `100%`、2021 `99.7260273973%`。2018 年低于 V2 已冻结的逐年
  `99%` 门，尽管 stage-final origin 完整。
- 六个不完整 origin 为 2018-02-08 至 2018-02-11、2018-07-04 和
  2021-08-13；最后一项的 `01:00 UTC` 行存在但持续时间为 `3,599,001ms`，其余为
  必需端点缺失。
- 把覆盖门改成只检查 2020–2021 评分期，或允许异常 entry 行只贡献 open，会在已知
  来源结果后放宽契约。故不创建 V3 checkpoint，不读取任何候选经济结果，并将该方向
  记为 `NO_GO_CONSUMER_ONLY_SOURCE_COVERAGE_BEFORE_CHECKPOINT`。
