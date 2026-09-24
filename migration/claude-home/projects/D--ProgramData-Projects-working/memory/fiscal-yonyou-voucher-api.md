---
name: yonyou-voucher-api
description: 用友凭证查询API接口细节、返回结构、字段映射和存储要求
metadata: 
  node_type: memory
  type: reference
  originSessionId: 7c154179-3a30-4cf2-8b5d-05123b6cdebb
---

## 接口信息

- **接口名称**：凭证列表查询
- **请求地址**：`/yonbip/fi/ficloud/openapi/voucher/queryVouchers`
- **请求方式**：POST / Content-Type: application/json
- **API类别**：列表查询（同时返回主表header和明细body）
- **分页上限**：pageSize 最大 1000
- **认证**：access_token（query参数）

## 返回数据结构

```
code / message
data
├── pageIndex / pageSize / recordCount
└── recordList[]
    ├── header（凭证头）
    │   ├── 核心字段：id, billcode, displaybillcode, code, description, period, maketime, ts, voucherstatus
    │   ├── 金额（4维）：totaldebit/org/group/global, totalcredit/org/group/global
    │   ├── 关联对象（id/code/name三元组）：maker, auditor, tallyman, srcsystemid, accbook(含pk_org), vouchertype(含voucherstr1/2/3)
    │   └── 外部来源：externalSourceDataType/Code/Id/SystemName
    └── body[]（凭证分录）
        ├── 核心字段：id, voucherid, recordnumber, description
        ├── 金额（5维）：debit/credit × original/org/organize/group/global
        ├── 数量价格：quantity, debit/credit_quantity, price
        ├── 汇率（4维）：rate_org, organize_rate, rate_group, rate_global
        ├── 票据：billTime, billNo, bankVerifyCode, checkflag
        ├── 辅助核算：auxiliary(记录ID), auxiliaryShow(名称拼接), cashFlowProjectDisplayName
        ├── 嵌套对象：accsubject(含measuredoc), currency(含精度字段), ratetype, settlementMode, secondorg
        ├── clientauxiliary[]（辅助核算项数组）：field, doctype, code, name, datatype, value, data(id/code/name)
        └── cashFlowProjectList[]（现金流量数组）：voucherrecord, cashflowitem, code, name, amountoriginal/org, negative, currencyMap, innerOrgMap
```

## 关键字段映射（统计模型用）

| 统计维度/指标 | API字段 |
|-------------|---------|
| 主体 | `header.accbook.pk_org` |
| 日期 | `header.maketime` |
| 会计期间 | `header.period` |
| 销项蓝票 | body科目∈收入类 + `credit_org>0` |
| 销项红票 | body科目∈收入类 + `debit_org>0` |
| 进项蓝票 | body科目∈成本类 + `debit_org>0` |
| 进项红票 | body科目∈成本类 + `credit_org>0` |
| 收款-现汇 | body科目∈银行存款(1002) + `debit_org>0` |
| 收款-票据 | body科目∈应收票据(1121) + `debit_org>0` |
| 付款-现汇 | body科目∈银行存款(1002) + `credit_org>0` |
| 付款-票据 | body科目∈应付票据(2201) + `credit_org>0` |
| 项目维度 | `body.clientauxiliary[]` 中 doctype=项目标识 |
| 税额 | 应交税费科目(2221)的分录行金额 |
| 跨主体汇总金额 | `_group` 字段（集团本币） |

## 科目编码范围（待确认实际值）

| 业务分类 | 建议编码 | 说明 |
|----------|---------|------|
| 库存现金 | 1001 | Cash |
| 银行存款 | 1002 | Bank，可能有明细科目 |
| 其他货币资金 | 1012 | 信用证保证金等 |
| 应收票据 | 1121 | 银承/商承/供应链票据 |
| 应收账款 | 1122 | |
| 应付票据 | 2201 | |
| 应付账款 | 2202 | |
| 应交税费 | 2221 | 进项税/销项税的明细科目待确认 |
| 主营业务收入 | 6001 | |
| 其他业务收入 | 6051 | |
| 主营业务成本 | 6401 | |
| 其他业务成本 | 6402 | |

## 详细文档位置

- API原始文档：`docs/参考资料/用友iuap开放平台.md`
- API整理文档：`docs/参考资料/用友凭证查询API-整理.md`
- 统计模型：`docs/参考资料/凭证统计模型-字段与计算逻辑.md`
- 存储清单：`docs/参考资料/API字段存储清单.md`
- 需求说明：`docs/原型/凭证管理-需求说明文档.md`
- 原型页面：`prototypes/总账管理/index.html`
- 对接方案：`docs/规划汇报/湖北国贸供应链协同管理平台与财务共享中心系统对接规划方案.xlsx`

[[fiscal-shared-analytics-project]]
