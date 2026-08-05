# 可重演命令

```powershell
research\.venv\Scripts\python.exe `
  research/studies/strategy-candidate/2026/btc-faber-10m-binance-2023-09-01-source-recovery-v2/source_probe.py
```

本命令只执行已冻结的两轮单对象完整性探针，不解析 CSV 行，不运行策略，不包含 Demo、
账户、资金或订单操作。
