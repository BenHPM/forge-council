---
name: global-office-skills
description: 2026-09-14 已装 anthropics/skills 官方四件套 docx/pdf/pptx/xlsx 到全局，旧精简版 xlsx 备份在 ~/.claude/skills_backup/
metadata: 
  node_type: memory
  type: reference
  originSessionId: 3cb66896-4a63-4ad8-953b-79b2cd54d8e2
  modified: 2026-09-14T09:33:44.161Z
---

2026-09-14 从 anthropics/skills 仓库 main 分支浅克隆安装官方四件套到 `~/.claude/skills/`：**docx（61 文件）/ pdf（12）/ pptx（56）/ xlsx（53）**，替换了原 2 文件精简版 xlsx（备份：`~/.claude/skills_backup/xlsx-light-20260914/`）。

运行时依赖**未预装**（尊重 [[quant-project-purity]]）：xlsx 核心 openpyxl/pandas 项目 venv 已有；docx/pptx 的高级功能（修订接受、缩略图、转 PDF）依赖 LibreOffice（soffice），pdf 表单 OCR 依赖 pytesseract/pdf2image——按 skill 指引「import 失败再装」。更新方式：重新浅克隆仓库覆盖同名目录。
