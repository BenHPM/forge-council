# Memory Index — Working 工作目录

`D:\ProgramData\Projects\working\` 下包含 4 个并行子项目（BG 为事务性收尾）。

## fiscal-shared-analytics（财务共享分析）

- [项目背景与进度](fiscal-fiscal-shared-analytics-project.md) — 湖北国贸财务共享对接项目，含对接目标、当前进度、关键决策和已确认限制
- [用友凭证API细节](fiscal-yonyou-voucher-api.md) — 凭证查询接口结构、字段映射、科目编码范围、统计模型关联
- [数据仓库设计决策](fiscal-dw-design-decisions.md) — DuckDB+Parquet+dbt 选型、Medallion 分层、DWD/DWS 模型、迁移路径三阶段
- [PRD 5.1 禁改](fiscal-prd-section-5-1-do-not-edit.md) — PRD 5.1 页面结构由用户手动维护，迭代中禁止覆盖

## Low-Code（低代码引用引擎）

- [低代码引用引擎项目](lc-low-code-project-overview.md) — 供应链金融 ref_edges 引擎，概念阶段 7 文档+3 输出+4 分析，开源对标完成
- [简历产品经验分析](lc-resume-product-experience-analysis.md) — 三家B端数据基座能力分析，实际文档在项目 `简历/产品经验分析-数据基座能力.md`

## ABS-Analysis（应收账款分析）

- [ABS应收账款分析项目](abs-analysis-project.md) — 三家子公司AR风险筛查工具，Python+openpyxl，成熟可用，含分析逻辑与扩展方式

## BG（系统交接）

- [系统交接事项](bg-handover.md) — 湖北国贸供应链平台交接，24项验收条目，签收单+整改清单脚本已就绪

## 跨项目

- [CC-Switch 图片路由 FR](cc-switch-vision-routing-feature-request.md) — CC-Switch Feature Request：检测 image_url 自动切换多模态模型
