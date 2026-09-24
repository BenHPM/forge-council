---
name: emoji-to-symbolglyph-migration
description: 全项目 emoji → SymbolGlyph 迁移完成（2026-06-14），涉及 11 个文件
metadata: 
  node_type: memory
  type: project
  originSessionId: dd7377c9-88e8-432e-9d6f-672c14cb9468
---

2026-06-14 完成全项目 emoji → SymbolGlyph 迁移 + 视觉问题修复。

**修改文件（11 个）：**
- `Constants/GameConfig.ets` — icon 字段从 emoji 改为 sys.symbol 资源键
- `Constants/CategoryConfig.ets` — 同上
- `Constants/AchievementConfig.ets` — 同上
- `components/DailyCard.ets` — 🔄 换一个 → SymbolGlyph + Text，触控区域 ≥ 48vp
- `components/StatsCard.ets` — 第三列改为 Column 竖排，零值灰色
- `components/PracticeCard.ets` — Button 增加 margin left
- `components/QuoteCard.ets` — 斜体 → 正常 + Medium 字重
- `pages/HomePage.ets` — 🎯 → SymbolGlyph，cardsReady 移到 finally，底部留白 80→64
- `pages/InteractivePage.ets` — 游戏/成就 emoji → SymbolGlyph，统计零值灰色
- `pages/CategoryPage.ets` — 维度图标 Text → SymbolGlyph
- `pages/DifficultyPage.ets` — hero 图标 + 玩法说明 + 难度图标全改 SymbolGlyph

**验证结果：**
- check-engine: 0 ERROR 0 WARN（51 文件）
- hvigorw: BUILD SUCCESSFUL
- 视觉审查 4 页评分：首页 90 / 互动 95 / 分类 88 / 个人中心 92

**已知 SymbolGlyph 映射：**
- 成语接龙 → sys.symbol.link（链环图标）
- 拼字消除 → sys.symbol.square_grid_2x2
- 成语竞答 → sys.symbol.bolt_fill
- 成语猜谜 → sys.symbol.questionmark_circle
- 成语填空 → sys.symbol.puzzlepiece

**Why:** HarmonyOS 模拟器上 emoji 渲染为豆腐块（空白方块），SymbolGlyph 是系统原生矢量图标方案。
**How to apply:** 新增 UI 组件时，所有图标统一用 `SymbolGlyph($r('sys.symbol.xxx'))`，禁止使用 emoji 文本字符。参考 [[hos-ralph-toolchain]] 验证流程。
