---
name: dw-design-decisions
description: 数据仓库/数据湖架构选型决策、分层设计与迁移路径
metadata:
  type: project
  origin: 2026-06-16 数据湖方案讨论
---

## 架构选型结论

| 维度 | 决策 | 理由 |
|------|------|------|
| 计算引擎 | **DuckDB** | 嵌入式 OLAP，零运维，单机 10GB+，Python 原生 |
| 存储格式 | **Parquet** | 列存压缩（比 Excel 小 5-10x），分区裁剪 |
| 转换层 | **dbt-duckdb** | SQL 模型化，自动生成文档，财务可读 |
| 部署 | **本地部署，不上云** | 月数据量 <1GB，财务数据敏感 |
| 不选 Snowflake/BigQuery | 成本收益比太低 | |
| 不选 Hadoop/Spark | 过重，当前规模不需要 | |

## 分层设计（Medallion 架构）

```
Source → ODS（原样落地）→ DWD（标准化清洗）→ DWS（主题聚合）→ ADS（应用视图）
```

- **ODS**：原始单据 Parquet 按 source/date 分区，保留原始字段，加 `_ingested_at`
- **DWD**：标准化凭证/付款/应收等，类型标准化、主键生成、辅助核算展开为独立列
- **DWS**：项目现金流（按月）、收入成本、应收/应付账龄
- **ADS**：四档应用视图（预警看板 / 损益分析 / 全成本 / 管理驾驶舱）

## 核心 DWD 模型

- `dwd_gl_voucher` — 标准凭证分录（project/dept/counterparty 独立列）
- `dwd_payment` — 标准付款单
- `dwd_receivable` — 标准应收发票
- `dwd_fund_collect` — 标准收款确认
- `dwd_receipt` — 标准收票确认
- `dwd_expense` — 标准费用报账

## 维度表

- `dim_project`（SCD Type 2）
- `dim_account`（层次结构，含 1-4 级展开）
- `dim_counterparty`
- `dim_date`

## 迁移路径（三阶段）

1. **Phase 1（1-2 周）**：现有 Pandas 不变，新增 Parquet 双写，DuckDB 替代聚合
2. **Phase 2（2-4 周）**：引入 dbt-duckdb，settings.py → 维度表，GLProcessor → SQL 模型
3. **Phase 3（4-8 周）**：接入共享 API，数据质量测试，Metabase 仪表盘

## 与现有代码的映射

| 现有代码 | 迁移目标 |
|---------|---------|
| `config/settings.py` ACCOUNT_MAPPING | `dim_account` 维度表 |
| `GLProcessor` 方法 | dbt 模型（SQL） |
| `ProjectWarningAnalyzer` | `ads_tier1_project_warning` 视图 |
| `ReportGenerator` | ADS → Excel/BI 输出 |

## 待讨论

- [ ] 用友 YonBIP API 是推送还是拉取？决定 ODS 摄入架构
- [ ] 财务团队是否熟悉 SQL？决定用 dbt 还是保持 Python
- [ ] 数据源接入频率：实时/T+1/批量？
- [ ] 是否需要 Delta Lake 的 ACID 事务（初期 Parquet 可能够用）
