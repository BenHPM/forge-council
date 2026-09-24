---
name: holdings-source-em-direct
description: ETF持仓采集源重构（2026-08-10）—东财Referer强校验打破AKShare，改自实现东财jjcc直连
metadata: 
  node_type: memory
  type: project
  originSessionId: 6da379fb-69e1-4784-8712-6b4fc40c066c
  modified: 2026-08-10T02:34:06.176Z
---

# ETF 持仓采集源重构（2026-08-10，commit e281888）

**根因**：AKShare `fund_portfolio_hold_em` 内部 `requests.get` 不带 Referer，东财 2026-08 起强制校验 Referer → 返回 1146 字节错误页 → `demjson` 抛 JSONDecodeError，被 `_fetch_holdings_akshare` 的 `except: pass` 静默吞掉 → 38 只海外/商品 ETF 持仓每日全部失败，**主源失效完全不可见**。web 兜底源正则 `<a[^>]*>(\d{6})</a>` 只匹配 A 股 6 位代码，港股(00700)/美股(PDD)漏掉。

**修复**：
- `_fetch_holdings_akshare` 自实现东财 jjcc 请求（带 Referer），`_parse_holdings_em_response` 用 `pd.read_html` 解析（A股6位/港股5位前导0保留/美股字母）
- 东财 `topline>100` 会回退到 10，故每季度取前 100 大持仓（覆盖主要权重，非 AKShare 时代全量 ~1075 只）
- `_fetch_holdings_web` 兜底同步走 read_html；请求失败打 stderr 不再静默
- fetch_data Step2 按报告期分组保存（原无 report_date 保存时多季度被 code 去重互相覆盖）

**实测**：26 只海外 ETF 持仓恢复刷新（2025Q1-2026Q2 多期按报告期入库）；12 只商品/债券/QDII 无股票持仓属预期空。

**遗留数据债务（2026-08-10 清理）**：
- ✅ **池内 report_date='' 归零**：ETF_POOL 292 只重拉 2024-2026（281 ok/11 empty商品债/0 fail），池内 92084 行 **100% 带报告期**（18 期）
- ✅ **zfill 伪码修复**：`metadata.save_holdings` 去 zfill（非 A 股原样保存）；重拉时 DELETE 同报告期旧行自动清旧伪码——513050 腾讯 00700/阿里 09988/拼多多 PDD 真实入库
- ⚠️ **教训**：**6 位 0 开头 ≠ 伪码**——池内 20039 行含韩国 ETF 6 位数字合法代码（DB HiTek/Hanmi）+ A 股深主板 000xxx（模塑科技）；伪码判定必须对照真实行，dry-run 曾误判"1102 行删除"被精查拦下（159273/159315 等实为合法 A 股）
- 📌 **非池 285 只保留现状**（report_date='' 4922 行 + 伪码 1855 行：162411 美股 zfill、513900 港股通全撞码），不在系统使用路径，未来进池时 fetch_holdings_history 自动修复

回归测试：`tests/regressions/test_regression_holdings_em_source.py`（9 用例，mock 零网络）。
