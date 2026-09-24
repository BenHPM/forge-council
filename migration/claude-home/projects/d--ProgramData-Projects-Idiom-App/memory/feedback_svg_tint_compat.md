---
name: feedback_svg_tint_compat
description: SVG 图标必须用 fill-based 路径才能被框架 tint 着色，stroke-only 图标无法动态变色
metadata: 
  node_type: memory
  type: feedback
  originSessionId: fc4f38e3-d17f-4573-a0c8-df78fc46acd6
---

SVG 图标如果用 `stroke` 绘制（`fill="none"`），HarmonyOS 框架的 `.iconStyle({ selectedColor, unselectedColor })` 着色机制无法改变 stroke 颜色，只能改变 fill。

**Why:** 原始 tab 图标是 stroke-based 线框图，框架 tint 后线框色不变（橙色），只有填充色变化（蓝色/灰色），导致选中态"橙色线框+蓝色填充"而非全橙色。

**How to apply:**
1. 设计图标时统一用 `fill`-based 路径（填充形状），不用 `stroke`-based（描边线条）
2. SVG 设为 `fill="white"` 作为基色，让框架 tint 控制最终颜色
3. 如果设计师给了 stroke-based SVG，开发前先转换为 fill-based
4. 验证方式：检查 SVG 根元素是否有 `fill="none"` + `stroke`，如果有就需要转换
