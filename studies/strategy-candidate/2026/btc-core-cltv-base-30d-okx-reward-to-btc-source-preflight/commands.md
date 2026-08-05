# 可重演命令

从当前工作树的仓库根目录执行。

锁定 Python：

```text
research\.venv\Scripts\python.exe
```

G1 有界 current-instrument 探针：

```powershell
research\.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-okx-reward-to-btc-source-preflight/source_probe.py
```

静态验证：

```powershell
research\.venv\Scripts\python.exe -m py_compile `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-okx-reward-to-btc-source-preflight/source_probe.py

ruff check `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-okx-reward-to-btc-source-preflight/source_probe.py `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-okx-reward-to-btc-source-preflight/analyze_probe.py
```

G1 本地证据分析：

```powershell
research\.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-core-cltv-base-30d-okx-reward-to-btc-source-preflight/analyze_probe.py
```

本文件不提供 wallet、timelock、claim、transfer、deposit、withdrawal、order 或真实
资金命令。
