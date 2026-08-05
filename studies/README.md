# 研究问题目录契约

一个叶目录对应一个可证伪问题：

```text
studies/<research-kind>/<opening-year>/<question-slug>/
```

`research-kind` 取 `descriptive`、`comparative-or-mechanism`、`predictive` 或 `strategy-candidate`。`legacy` 仅保存迁移前已经完成、当时未按该类型契约组织的问题。

新问题只保留实际需要的材料，不强制空模板。通常包括：

- `README.md`：问题、数据边界、复现命令和当前结论；
- `study.py` 或等价代码：实际计算；
- `result.md` / 紧凑 JSON：结果、反证、限制和适用范围；
- `sources.md`、`attempts.md`、checkpoint：仅在它们确有决策价值时保留。

可重取 raw、逐 bar panel、逐笔交易、大型参数矩阵和缓存不进入 Git。普通研究不建立统一登记表、状态目录或逐文件哈希体系；只有精确字节无法可靠重建且会改变结论时，才保存必要的小型身份信息。

结论使用 `SUPPORTS_WITHIN_SCOPE`、`DOES_NOT_SUPPORT`、`INSUFFICIENT_EVIDENCE`，或在研究尚未完成时明确说明未形成结论。目录位置不表达进度或结论，已有结果也不能通过移动目录伪装为未暴露验证。

历史材料中的 `research/...` 命令记录的是迁移前执行事实。当前运行时从仓库根去掉该前缀；迁移时只把本机绝对路径改为仓库相对路径或环境变量占位，不改写历史结果、时间戳或当时的数据暴露说明。
