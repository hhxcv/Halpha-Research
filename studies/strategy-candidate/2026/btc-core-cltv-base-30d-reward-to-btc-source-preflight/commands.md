# 可重演命令

从当前工作树的仓库根目录执行。

锁定 Python：

```text
research\.venv\Scripts\python.exe
```

有界 current-source 探针：

```powershell
research\.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-reward-to-btc-source-preflight/source_probe.py
```

本地证据分析：

```powershell
research\.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-reward-to-btc-source-preflight/analyze_probe.py
```

验证：

```powershell
research\.venv\Scripts\python.exe -m py_compile `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-reward-to-btc-source-preflight/source_probe.py `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-reward-to-btc-source-preflight/analyze_probe.py

ruff check `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-reward-to-btc-source-preflight/source_probe.py `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-reward-to-btc-source-preflight/analyze_probe.py

git diff --check
```

本文件不提供 wallet、timelock、claim、transfer、deposit、order 或真实资金命令。
