---
name: quant-project-purity
description: 量化项目只放量化产物——临时非量化任务（尽调/法律/报告类）的脚本与资料用后即清，不留项目内
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 3cb66896-4a63-4ad8-953b-79b2cd54d8e2
  modified: 2026-09-14T09:29:47.904Z
---

2026-09-14 财汇查询潞安集团司法调查（[[finchina-mcp]]）产出 Word/Markdown 报告 + 原始 JSON + 生成脚本共 6 个文件后，用户要求全部删除，并连带卸载为此临时安装的 python-docx：「不希望污染了这个项目，毕竟定位还是做量化的」。

**Why:** 项目定位是 ETF 量化系统，output/ 等目录是策略信号/回测产物区；混入一次性非量化产物会污染项目定位与检索。

**How to apply:** 非量化任务（尽调/法律/文书类）的产物默认放项目外或不落盘、只在对话中交付；若已在项目内产出，交付后主动清理（含为此临时安装的依赖，如 python-docx）。财汇积分台账 `data/finchina_usage.json` 属项目基建，不算污染。
