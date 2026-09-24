---
name: balloon-stamp-rebuild-plan
description: V2 重构实施计划与当前进度（8 Phase，逐步推进）
metadata: 
  node_type: memory
  type: project
  originSessionId: 245a71f8-519e-49c1-b4db-9955fe333dca
---

# BalloonStamp V2 重构 — 实施计划与进度

## 设计规格书
`docs/game-design-spec.md` — 唯一信源，已定稿

## 实施计划
`docs/implementation-plan.md` — 8 Phase 逐步推进，每步有代码示例

## 当前进度
- **Phase 1**: ✅ 完成 — 脚手架与配置 (commit 329482d, 387b6be)
- **Phase 2**: ✅ 完成 — 引擎核心 (commit ddd56d0, 88b6c7d, fb8da5e, e4db6b4)
- **Phase 3**: ✅ 完成 — 物理与玩家 (commit d6dec32, 9526063, f96ea68)
- **Phase 4**: ✅ 完成 — 渲染层 (commit eac5e40, b87a444)
- **Phase 5**: ✅ 完成 — 战斗与碰撞 (commit 56949fb, e10f2a7)
- **Phase 6**: ✅ 完成 — 环境危险 (commit 90f5632)
- **Phase 7**: ✅ 完成 — 对局流程 (commit 0e0f03f, 52dccb5)
- **Phase 8**: ✅ 完成 — 集成与调优 (commit e642341, c71a6d2)

## 测试状态
15/15 单元测试全部通过 (SpatialGrid 3, Camera 3, PhysicsEngine 5, CollisionSystem 4)

## 技术栈
Vite 8.x + 原生 ES Modules + Canvas 2D + vitest 3.x

## 模块可移植性（阶段B鸿蒙迁移参考）
- ✅ 直接搬: config/ entities/ systems/ managers/ + PhysicsEngine/SpatialGrid/Camera
- ⚠️ 需适配: GameEngine(改入口) SpriteCache/EntityRenderer(改API)
- ❌ 需重写: InputManager BackgroundRenderer HUDRenderer ParticleSystem Renderer states/ main.js

## 开发原则
1. 可移植层不得 import 浏览器 API
2. 渲染层可用 Canvas 2D API 但不得操作 DOM
3. InputManager 定义清晰的 state 接口
4. 配置驱动，不硬编码

## 下一步：调参与迭代
完成 8 Phase 后，以下参数需要在真机试玩中逐步调整：
- 物理参数精确值（重力数组、拍打冲量数组、加速度、终速）
- 0 气球静止判定阈值
- AI 各类型精确属性
- 缩圈节奏
- 闪电频率和寿命
- 鲸鱼概率和预警时长
- 气流区分布
- 地图布局
- 音效方案
- 道具系统
- 多人模式预研

## 关联
- [[balloon-stamp-v2-game-design]] V2大地图淘汰赛设计规格要点
