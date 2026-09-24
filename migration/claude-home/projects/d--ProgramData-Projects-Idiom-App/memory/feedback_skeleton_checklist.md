---
name: feedback_skeleton_checklist
description: 骨架阶段验收标准：必须产出可交互的最小闭环，素材数据全部就绪
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 5fac2e02-97cc-4815-a3c2-6bc3de57c0c7
---

骨架阶段结束时必须通过以下验收标准，不能只搭框架不验功能。

**Why:** 首次开发时所有页面都搭了框架但点击无效、滑动失效、游戏缺倒计时、选项缺失。打磨量远超预期，因为骨架阶段的"粗"超出健康范围。

**How to apply:**
1. 骨架搭建前必须阅读 `main_pages.json` 和 `PagePath.ets`
2. 每个页面搭建后，必须走完核心用户路径（点击按钮 → 页面跳转 → 返回）
3. 组件必须 `export`，Index.ets 必须 `import` 使用，禁止占位符组件
4. 设计素材必须在骨架阶段接入，不用 emoji 占位
5. 数据文件必须在骨架阶段同步到 rawfile，应用能加载真实数据
6. 验收清单：Tab 可切换、按钮可点击、列表可滚动、数据可展示
