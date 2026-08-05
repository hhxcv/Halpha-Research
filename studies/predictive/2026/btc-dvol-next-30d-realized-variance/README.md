# BTC DVOL 对未来 30 日实现方差的增量预测

状态：`FROZEN_DESIGN`。当前执行阶段以 `checkpoint.json`、`source_manifest.json`、`preflight.json`、`pre_result_lock.json` 和结果产物是否存在为准；README 不充当可变进度看板。

本研究只回答一个预测问题：每周一 `00:05 UTC`，在固定 HAR-RV 历史波动基线中加入当时保守可得的 Deribit BTC DVOL，能否稳定改善从次日开始的未来 30 个完整 UTC 日的 BTC 实现方差预测。

它不研究 BTC 涨跌方向、价值区间、牛熊顶底或交易收益。即使通过全部门槛，也只允许把 DVOL 视作一个待后续独立策略研究的风险预测候选层；不授权 Demo、实盘、仓位、资金或订单动作。

## 执行状态

- `checkpoint.json` 的 `canonical_digest` 为 `PENDING` 时，禁止下载研究样本；封存后才可进入 fetch。每个外部 raw 的 acquisition sidecar 必须绑定封存后的 exact checkpoint SHA 与 canonical digest，不能复用冻结前样本。
- `pre_result_lock.json` 不存在时，禁止计算小时收益、实现方差、未来目标、预测或损失。
- `development.json`、`development_replay.json`、`development_gate.json` 和 `result.md` 是锁后产物；锁命令发现任一产物预先存在即失败。
- 产品影响始终为 `NONE`。

## 固定执行顺序

```powershell
python study.py self-check
python study.py seal-checkpoint
python study.py fetch
python study.py preflight
python study.py lock
python study.py analyze
python study.py replay
python study.py qualify
```

`preflight` 只能校验来源身份、时间网格、字段、正值和事前可推导的 origin 结构；`lock` 完成前，代码禁止计算任何小时收益、实现方差、目标、预测或损失。原始 HTTP 字节保存在 Git 外，仓库只保存请求与哈希 manifest、预检、锁、结果和解释。

## 结果解释边界

- 通过：`SUPPORTS_WITHIN_SCOPE_FOR_NEXT_30D_VARIANCE_PREDICTION`。
- 任一预测门失败：`DOES_NOT_SUPPORT_STOP`，本固定规则永久停止，不以日频 DVOL、15 分钟价格、不同窗口、非线性、GARCH 或其他变换救援。
- 覆盖或结构不足：`INSUFFICIENT_EVIDENCE_STOP`。
