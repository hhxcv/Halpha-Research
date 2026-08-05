# 可重演命令

从当前工作树的仓库根目录执行。

锁定解释器：

```text
research\.venv\Scripts\python.exe
```

本轮执行的研究脚本：

```powershell
research\.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-lightning-pool-lcl-2016-ask-source-preflight/source_probe.py

research\.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-lightning-pool-lcl-2016-ask-source-preflight/analyze_probe.py
```

结束前验证：

```powershell
research\.venv\Scripts\python.exe -m py_compile `
  research/studies/strategy-candidate/2026/btc-lightning-pool-lcl-2016-ask-source-preflight/source_probe.py `
  research/studies/strategy-candidate/2026/btc-lightning-pool-lcl-2016-ask-source-preflight/analyze_probe.py

ruff check `
  research/studies/strategy-candidate/2026/btc-lightning-pool-lcl-2016-ask-source-preflight/source_probe.py `
  research/studies/strategy-candidate/2026/btc-lightning-pool-lcl-2016-ask-source-preflight/analyze_probe.py

git diff --check
```

协议源码只读核查使用自行创建的临时 clone，不依赖固定本机路径；其 HEAD 必须为：

```text
2b7f263efc135fd2b7daa50370613ede1f8d1209
```

本文件不提供节点、账户、钱包、订单或资金操作命令。
