---
name: openharmony-docs-source
description: OpenHarmony 官方设计文档已从 gitee.com/openharmony/docs 克隆到本地，作为 harmonyos-design Skill 的高质量结构化数据源
metadata: 
  node_type: memory
  type: reference
  originSessionId: fecb86d2-499a-4ae9-943e-c4a39c8df82b
---

## OpenHarmony 官方设计文档 — 结构化 Markdown 数据源

**位置**: `.harmony-ohos-docs/zh-cn/design/ux-design/` (项目根目录)

**内容**: 56 个结构化 Markdown 文件，包括：
- `visual-basis.md` / `visual-colors.md` / `visual-fonts.md` — 设计基础 Token
- `animation-attributes.md` — 官方动画曲线 cubic-bezier / springMotion 参数
- `grid-system.md` / `responsive-layout.md` / `adaptive-layout.md` — 布局系统
- `multimodal-*.md` (30+) — 组件规范（UX 设计指导）
- `design-checklist.md` — 设计自检表

**与原 Skill 数据的关系**:
- **CSV 数据** (data/*.csv)：API 参数、ArkTS 代码示例、HDS 新特性（API 23）→ 精确但颗粒度较细
- **Markdown 文档**：组件使用哲学、动画原理、多设备适配策略 → 上下文更丰富

**优势**: Markdown 原始格式（非 HTML 爬虫），表格结构完整，跨文件链接可追踪

**局限**: OpenHarmony 是开源基础版，缺少 HarmonyOS NEXT 商业版独有特性（HDS 材质、沉浸 Tab 等）

**克隆方式**: `git clone --depth 1 --filter=blob:none --sparse -c http.proxy="" -c https.proxy="" https://gitee.com/openharmony/docs.git .harmony-ohos-docs`
