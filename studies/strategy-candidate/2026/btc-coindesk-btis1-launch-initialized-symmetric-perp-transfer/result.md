bounded_research_conclusion: INSUFFICIENT_EVIDENCE

# 结果：INSUFFICIENT_EVIDENCE

## 结论

CoinDesk BTIS1 `0.5–1.5x` 对称永续迁移在真实 `fetch` 阶段按冻结来源契约停止，没有计算 BTI
路径、仓位、收益、回撤或八项经济门。

缺失的两个冻结对象为：

- `raw/funding/daily/BTCUSDT-fundingRate-2026-07-01.zip`
- `raw/funding/daily/BTCUSDT-fundingRate-2026-07-01.zip.CHECKSUM`

对应官方 URL 均返回 `404 Not Found`。其余 282/284 个对象已到达 Git 外部分缓存，但完整
fetch manifest 未生成，因此没有合格 source identity，不能进入 preflight、analyze、replay 或
qualify。

## 为什么不能修复

该版本在来源访问前已经声明为 BTIS1 家族第二个且最后一个配置变体，并冻结了终点、funding、
对象路径和替代来源禁令。现在改用月档、REST API、提前终点或忽略最后一次 funding，都会在看到
来源失败后改变试验，不再是原预注册问题。

所以准确结论是 `INSUFFICIENT_EVIDENCE`，不是经济上的 `DOES_NOT_SUPPORT`。八项经济门均为
`NOT_EVALUATED`，也不能根据 sibling Spot 版的失败推断本版本收益。

## 可复核证据

- semantic digest：
  `29e091e34443b5319dae97058f2d9a707eb3d3fa4b881b9861e9099caee6d553`
- expected-key digest：
  `79ef2df471ad8c28c32f36382594d56efd8a5d0e64bd510f0bd9c1851c953dcd`
- 独立预结果审查：`PASS_AFTER_BLOCKING_FIX`
- 运行环境：Python `3.13.14`、tzdata `2026.3`
- 未生成 `source_manifest.json`、`preflight.json`、`analysis.json`、`replay.json` 或
  `qualification.json`。

不新增第三映射，不修改已封印语义，不进入 Demo、产品、账户、资金或订单。
