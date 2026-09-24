---
name: kline-amount-bug-20260802
description: kline_daily 表 amount 字段曾因 save_kline 列索引 bug 误存为 ETF 代码，2026-08-02 修复
metadata: 
  node_type: memory
  type: project
  originSessionId: 942a1bf1-ddae-4088-a00b-deab14767574
  modified: 2026-08-02T04:02:57.759Z
---

# kline_daily amount 字段列索引 bug（2026-08-02 发现并修复）

## 问题
`etf_quant/db/kline.py` 的 `save_kline` 和 `_save_kline_with_conn` 用硬编码 `row[7]` 取 amount，
但 TDX 源的 df 列顺序是 `[date,open,high,low,close,volume,amount,code,pctChg]`（etf_skill.py line 244-247
先 pd.DataFrame(records) 生成 7 列，再 df['code']=code 插入第 8 列）。导致 `row[7]` 取到的是 code 而非 amount，
**amount 字段 74.3% 存成了 ETF 代码本身**（如 510300.0），25.7% 为 0（腾讯源不提供成交额）。

## 影响
- `loader.py` 流动性过滤用 `volume*close`（少乘100，volume 单位是"手"），500万门槛实际 = 真实成交 5亿门槛
- 这导致 292 只 ETF 只有 18 只通过过滤（历史回测都基于这 18 只高流动性大盘 ETF）
- memory best-config 记录的 V2+P7+30% 回撤 3.23% 是在这 18 只 ETF 上跑出来的

## 修复
1. `etf_quant/db/kline.py`：save_kline / _save_kline_with_conn 改用 `df.columns.get_loc('amount')` 列名定位，弃用 row[7] 硬编码
2. `etf_quant/data/loader.py`：load_etf_kline 流动性过滤优先用 amount 字段（>0 且合理），回退 volume*close*100
3. `tools/fix_kline_amount.py`：存量数据回填脚本，用 volume*close*100 修复了 898,523 行

## 修复后效果
- 500万门槛：ETF 从 18 只 -> 217 只（真实 500万日成交额门槛）
- 5亿门槛（=修复前 500万的实际效果）：约 18 只，但选出的 ETF 集合可能与修复前不同
- 成交额数据现在准确：510300 日均约 20-100亿，符合实际

## 待决策
- memory best-config 的 3.23% 回撤可能不可复现（数据口径已变）
- 策略参数需重新调优：500万门槛纳入 217 只 ETF 后回撤放大（21.76%）
- 需用 [[best-config]] 的配置在新数据上重新跑，确定新的最优门槛和参数

相关：[[best-config]]、[[factor-validity-falsification-20260724]]
