---
name: backfill-index-history-20260812
description: 指数历史回填（2026-08-12）：2018截断根因 + 数据源真实能力 + 回填状态 + 踩坑
metadata: 
  node_type: memory
  type: project
  originSessionId: 61896d1e-1c88-4fbb-b7e3-b356f08de4ab
  modified: 2026-08-12T10:47:31.067Z
---

# 指数历史回填（2026-08-12）

## 根因：为何库内指数多数只从 2018 起
`BacktestConfig.start_date='2018-01-01'` 被错误复用为**数据采集起点**（fetch_data Step 7 拉指数用 `start=cfg.start_date`），叠加 `skip_existing=True` 只补后端、前端缺失不在 `find_missing_dates` 检测范围 → **采集永不回填历史**。这是回测配置泄漏到采集层的设计缺陷。

## 数据源真实能力（破除过时认知）
| 源 | 覆盖 | 真实起点 | 可用性 |
|---|---|---|---|
| BaoStock | 000xxx 上证/中证 + 399xxx 深证 | 上证综指 1990 / 沪深300·中证500 2005 / 上证50 2004 / 创业板指 2010 / 深证成指 1995 | ✅ 无限流，每查询 10-13s |
| CSIndex 中证官网 | 930/931/932/933/950xxx 中证行业 | 2005 起（成分回填段会被 cont_start 截断） | ⚠️ 连续 15+ 请求封禁，冷却 12 分钟恢复 |
| 东财 push2his | 理论上全 | 2004 | ❌ 当前网络环境被拒（代理+直连都 RemoteDisconnected） |

CLAUDE.md 原"BaoStock 指数只到 2013"是过时认知——主要宽基 BaoStock 有真实历史起点。

## 回填状态（已完成，2026-08-12）
- **000/399 全量（164 个）走 BaoStock**：回填 41 个到真实起点（沪深300→2005、上证50→2004、399006→2010、000001→1990），78 个真实起点≈库起点跳过，45 个 BaoStock 无
- **930xxx（45 个）走 CSIndex**：老行业指数补到 2005-2015，含 4 个破碎指数 force 修复
- **931/932/933/950xxx（173 个）不批量补**：真实连续起点普遍 2017+（抽查 931008/931009=2017-07），价值门槛自动跳过，避免 2 小时限流成本换≈0 收益；后续缠论研究遇到某指数不足可单独补
- 起点分布：≤2013 从 48→133，被截断 301→172
- 剩余 41 个有 >30 天缺口：多为**成分回填段固有断裂**（930713/931151/000852 等发布前稀疏段），不该补

## 工具
`tools/backfill_index_history.py`：
- `--survey` 调查（CSIndex 限流防护：重试+连续空判定+批间冷却）
- `--apply --source baostock|csindex [--force]` 回填（价值门槛：真实起点比库起点早 >1 年才动库；force 跳过门槛修破碎）
- 用 `cont_start_date`（间隔>30天判断裂）区分真实连续段 vs 成分回填段

## 踩坑（后续回填必看）
1. **CSIndex amount 字段量级与 vol 不匹配**（amount=0.63 vs vol=793万）→ 触发 A1 `amount_tiny_pollution` **整行拒绝** → DELETE 后写入大量破碎数据（930641 只剩 982 根、27 缺口）。修复：回填前 drop amount 列（缠论只用 OHLC）
2. **CSIndex 部分指数只返回 close**（OHLC 全 None，如 930880）→ A1 `price_not_numeric` 全拒 → 崩溃。修复：open/high/low 用 close 填充
3. **save_kline 抛异常会崩整个批量任务** → apply 里 try/except 容错，空 code 幂等可重跑
4. **候选清单逻辑**：只选"库起点 ≥2014"会漏掉库起点 2013 但真实 2004/2005 的（000300/000016）→ 全量扫描 + 价值门槛自动过滤

相关：[[data-code-contract-cleanup-20260805]]（000段撞码）、[[chanlun-signal-research]]（回填为缠论研究服务）
