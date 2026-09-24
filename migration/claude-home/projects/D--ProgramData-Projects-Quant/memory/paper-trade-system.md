---
name: paper-trade-system
description: 模拟盘跟踪系统 — 实盘信号验证，1万本金手动跟单
metadata: 
  node_type: memory
  type: project
  originSessionId: 88a03b20-41ee-4aae-8736-7f6305bb5f4e
---

## 模拟盘跟踪系统（2026-07-04 上线）

### 核心目标
用1万本金手动跟单，验证回测假设在真实市场中的偏差：
- 信号价 vs 成交价的滑点
- VWAP成交假设 vs 实际成交的偏差
- 模型信号的实际收益率

### 使用方式
```bash
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade init --capital 10000  # 初始化
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade signal               # 盘后生成信号（Walk-Forward）
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade fill --code XXX --price X.XX --shares N  # 记录成交
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade status               # 持仓+收益+滑点
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade summary              # 每日盘后总结
PYTHONIOENCODING=utf-8 python -m etf_quant.paper_trade reset                # 重置
```

### 数据存储
`etf_quant/db/paper_trade.json` — 一个文件存全部状态（账户/持仓/信号/成交/快照/交易）

### 已知问题
- Windows GBK编码需设置 PYTHONIOENCODING=utf-8
- 模型 pred_prob 标准差仅0.01（结论35），置信度总是low
- 持仓金额可能超初始资金（无资金校验），需要手动控制

### 自动化
- cron任务每日15:30（周一至周五）自动运行 signal + summary
- cron job id: 20fe4a1d

### 关联
- [[backtest-results-uncorrected]] — 回测基线对比
- [[model-discrimination-fix]] — 模型区分力问题
- [[three-priorities-2026q3]] — 实盘验证方向
