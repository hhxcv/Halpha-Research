# Halpha Research

稳定的价值取向、独立边界、第三方复用顺序和个人项目复杂度约束见 [项目原则](docs/PROJECT-PRINCIPLES.md)；AI 研究入口见 [AGENTS.md](AGENTS.md)。

Halpha 的独立量化研究仓库。它保存研究问题、方法、代码、紧凑结果和结论，不参与产品运行时，也不拥有交易账户或下单能力。

## 本地隐私门禁

首次克隆后启用仓库自带的提交与推送门禁，并可随时扫描全部受 Git 管理或可能进入 Git 的文件：

```powershell
git config --local core.hooksPath .githooks
python .githooks/check_local_privacy.py --self-test
python .githooks/check_local_privacy.py --all
```

门禁命中时只显示类别与位置，不回显内容；不得使用 `--no-verify` 绕过。研究代码默认只下载明确需要的公开数据，不上传本地输入、研究结果、日志或制品。

本仓由 Halpha 提交 `3acb82d1a4d71e0d46372a38c8f81530afbe86be` 的研究工作区迁出。迁移只保留当前有用内容，不复制单体仓完整历史；同时恢复了四个原工作树中已有完整结论但尚未提交的研究目录。历史结论和提交身份保持不变，本机绝对路径则已替换为仓库相对路径或环境变量占位，不代表当前主机结构。

## 目录

```text
.
├─ market-universe/                    # 公开市场对象研究
├─ studies/
│  ├─ descriptive/
│  ├─ comparative-or-mechanism/
│  ├─ predictive/
│  ├─ strategy-candidate/
│  └─ legacy/
├─ halpha_research_data.py             # Git 外研究数据定位
├─ verify_vectorbt.py                  # 研究框架冒烟验证
└─ requirements.txt
```

每个新问题使用 `studies/<research-kind>/<opening-year>/<question-slug>/`。优先保留：问题与边界、实际方法、可运行代码、紧凑结果、结论、反证和限制。可重新取得的 raw、逐 bar panel、逐笔交易、批量中间结果和大型诊断默认留在 Git 外。

不要求为普通研究建立统一 manifest、逐文件哈希、登记服务或状态机。只有当“精确输入字节”会实质改变结论且数据无法可靠重取时，才保留紧凑身份信息；小型来源清单可以随研究保存，大型清单和缓存不进入 Git。

## 环境

目标解释器为 Python 3.13，核心研究依赖固定为 VectorBT 1.1.0 和 statsmodels 0.14.6：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe verify_vectorbt.py
```

大型研究数据必须由 `HALPHA_RESEARCH_DATA_ROOT` 指向 Git 仓库外的本机目录；仓库不提供绑定某台主机的默认路径。该目录不应包含或提交凭据、账户数据或产品数据库。

## 研究与产品边界

- 研究只读取公开数据或用户明确提供的研究数据，不读取 Halpha 产品密钥和账户业务数据。
- 优先使用成熟统计、回测和数据框架；问题特有代码只负责必要的数据适配、检验和结果导出。
- 回测、相关性或单次结果不自动成为产品策略。
- 只有项目所有者明确选择的候选，才以紧凑交接包进入 Halpha 产品仓；交接本身不授权实盘交易。

具体工作方法见 [research-halpha skill](.agents/skills/research-halpha/SKILL.md) 和 [研究目录契约](studies/README.md)。
