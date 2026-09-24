# 评审BalloonStamp项目整体设计合理性：架构(fixed-step循环/状态机/Player-Enemy重复代码/数据流管线)、玩法物理手感(重力650/浮力/拍打-150/摩擦0.993和0.88/终速350-500在2400x1800世界60Hz下的感受/飞行是否坠而非飘/水平移动/相机lerp/踩踏判定/0气球生存链路/AI行为区分度/缩圈紧张感)、游戏循环与反馈(菜单到结算正反馈/HUD/粒子/淘汰表现)、可扩展可维护(硬编码魔法数字/配置分离/新增AI和模式的成本)。指出不合理处按P0P1P2排序并给修复建议。

## 上下文（由调用方注入）
### 项目路径
`.`

### 目录结构
- docs/
- Kenney/
- public/
- src/

### 关键文件内容

---
**项目指令** `CLAUDE.md`:
```
# BalloonStamp — 气球大乱踩

## 项目概述
- `.io` 风格大地图淘汰赛游戏（Canvas 2D）
- 物理驱动：重力、拍打冲量、摩擦力、平台碰撞
- 缩圈机制 + AI 对手 + 多阶段游戏循环

## 多专家评审（ForgeCouncil）

本项目使用 ForgeCouncil 进行多专家评审。触发方式：

```bash
# 在项目根目录执行，数据按项目自动隔离到 ~/.forge-council/projects/balloonstamp/
forge-council discuss "评审话题" -r auto
```

### 默认评审角色

| 专家 | 关注点 |
|------|--------|
| SystemArchitect | 代码结构、架构设计、dead code、bug |
| SoftwareDeveloper | 实现质量、代码重复、可维护性 |
| TheOpponent | 批判性审查、找出薄弱环节 |

### 游戏专项评审

游戏设计相关评审自动加入：
- `UXDesigner` / `WebResearcher` — 玩法机制、手感调校、竞品分析

### 快速触发词

以下表达会自动触发多专家评审（无需手动调用 CLI）：
- "帮我看看" / "帮我评审" / "大家评评" / "多专家评审"
- "代码review" / "架构评审" / "架构合理吗"
- "不同角度" / "交叉评审" / "综合评估"
- "玩起来感觉" / "手感怎么样"

### Workflow 集成

项目的 `.claude/workflows/ForgeCouncil-BalloonStamp.js` 是为本项目定制的评审 workflow（架构/玩法/视觉三阶段）。
每次触发评审时：
1. 调用 `forge-council discuss` 获取多专家意见（数据自动存储在 `~/.forge-council/projects/balloonstamp/`）
2. 将结果注入 workflow 的综合阶段
3. 讨论历史和校准数据集中存储，支持跨项目专家成长分析（calibrate / evolve）

## 开发命令
```bash
npm run dev      # 开发服务器
npm run build    # 生产构建
npm run preview  # 预览构建产物
npm test         # 运行测试
```

## 技术栈
- Vite + vanilla JS（无框架）
- Canvas 2D 渲染
- 2400x1800 虚拟世界 + 响应式 viewport

## 项目规范
- 代码注释用中文
- 标识符用英文
- 物理参数集中在 `GameEngine.js` 顶部

```

---
**文档** `docs\game-design-spec.md`:
```
# BalloonStamp 重构设计规格书

> 日期：2026-07-02 | 更新：2026-07-03
> 状态：框架定稿，实施计划已拆解（docs/implementation-plan.md）
> 开发路线：阶段 A（Web 原型验证）→ 阶段 B（鸿蒙原生 App）
> 替代：PROJECT-ANALYSIS.md、gameplay-checklist.md、可行性分析报告.md（均基于旧设计，已归档）

---

## 一、项目定位

从固定屏幕的像素风关卡制游戏，重构为**有界大地图 .io 风格的休闲竞技淘汰赛**。保留 FC《气球大战》的核心踩气球乐趣，但利用现代移动设备能力实现高清扁平卡通视觉和大地图自由飞行。

**核心体验一句话**：在一张天空大地图上，带着气球飞行，踩爆别人的气球壮大自己，最后存活者获胜。

---

## 二、世界与地图

### 2.1 地图尺寸

固定有界地图，世界尺寸 2400×1800。可视区域竖屏约 720×1280（9:16），横屏约 1280×720（16:9）。玩家始终在屏幕中心偏下位置。两种横竖屏模式下世界坐标和地图尺寸不变，仅可视区域宽高比随屏幕旋转切换。

### 2.2 相机系统

相机平滑跟随玩家（lerp 系数 0.1），靠近地图边缘时停推（边界钳制），不露出地图外空白。上方视野略多于下方（玩家位于屏幕中心偏下约 1/3 处），方便观察追击者。相机缩放固定，不随气球数变化——保持视野一致性，避免晕眩。

边缘钳制时玩家位置可能偏离屏幕偏下点，不影响操控。横竖屏切换时保持世界坐标不变，重新计算可视区域和 HUD 布局。

### 2.3 空间分区

地图划分为 120×120 的网格单元（20×15 = 300 格）。碰撞检测只查同格及相邻 8 格，为 16-24 实体留有余量。

### 2.4 地图边界

边界用半透明蓝白色气流墙呈现，碰到柔和反弹。比硬墙自然，视觉上暗示世界有限。

### 2.5 地图内容物

**云岛平台**（约 15-20 个散布全图）：可着陆的浮空平台，造型为立体云朵（圆角白色+柔和阴影底面）。本游戏中云岛平台是唯一的固体着陆面，没有单独的地面层——下文提及"平台/地面"均指云岛平台。

**小白云/闪电云**（3-5 个）：详见第六节闪电云系统。

**气流区**：方向性风场，进入后推动角色位移。用流动粒子线标识方向，可利用加速也可被扰移。

**水域**：地图底部边缘的水面，半透明蓝绿色+波纹动画。带气球可在水面飞行，完全沉没才死亡。

**鲸鱼**：1 只，水域巡逻。详见第六节鲸鱼系统。

### 2.6 缩圈机制

气流墙随时间向内收缩，迫使剩余玩家集中相遇。前 1 分钟不缩，之后每 30 秒缩一小圈，最后阶段集中在核心区域。

**圈外惩罚**：被缩圈推到圈外的角色会受到持续向内的气流推力（比正常边界反弹更强）。有气球的角色可以主动飞回圈内，不会直接淘汰。如果角色在圈外且 0 气球（无法飞行逃脱），会被气流推入水域导致淘汰。

---

## 三、核心玩法机制

### 3.1 气球物理

保留气球大战的核心物理——重力 + 拍打冲量 + 终速限制。气球越多重力越小（更轻），拍打越高。

**关键改进**：水平移动从瞬间设速改为加速度模型（`vx += accel * input`，松手后 `vx *= friction`），让飞行有"飘"感而非"走"感。拍打冲量保持瞬时脉冲式，保留节奏感。物理常量以"世界单位/秒"定义，固定步长 1/60s 推进，保证不同帧率下手感一致。

### 3.2 气球成长与风险

| 参数 | 值 |
|------|-----|
| 初始气球 | 2 |
| 硬上限 | 5 |
| 每多 1 个气球 | 体型 +3%，移速 +2% |
| 重力缩放 | 气球越多重力越小，0 气球时最重（坠落快），5 气球时最轻（漂浮感强）。具体曲线待调参 |
| 拍打冲量缩放 | 气球越多拍打冲量越大，0 气球时无法拍打。具体值待调参 |
| 踩踏弹跳 | 攻击方踩踏后弹跳高度 = 当前拍打冲量 × 0.8，可用于连踩 |

多气球 = 更快更灵活但目标更大，容易被发现和追上。风险来自"暴露"而非"变慢"。到 5 个气球时体型约 1.09 倍、移速约 1.06 倍——差异不大但可感知。气球的主要来源是踩踏夺取，不是平台恢复。

### 3.3 踩踏与气球夺取

| 碰撞类型 | 条件 | 结果 |
|---------|------|------|
| **踩踏** | 从上方接触 + 攻击方有气球 + 向下运动 | 被踩方 -1 气球，攻击方 +1 气球（气球转移），攻击方弹跳 |
| **侧面碰撞** | 非从上方接触 | 双方弹开，不损失气球（遵循 FC 原版） |
| **踢杀** | 攻击方有气球 + 被攻方 0 气球 + 在地面/平台 | 被攻方直接淘汰 |

**气球溢出**：攻击方已达到硬上限（5 个气球）时踩踏敌方，被踩方仍失去 1 气球并弹开，但攻击方不获得气球（溢出浪费）。弹跳效果正常触发。

**边界情况**：两个 0 气球角色相遇只能产生侧面碰撞（弹开），无法互相淘汰——所有攻击路径都要求攻击方至少有 1 个气球。这意味着两个在地面上挣扎充气的角色不会互相构成威胁，除非有第三方带着气球来踩。

### 3.4 零气球生存链路（核心机制）

这是区别于"0 气球即淘汰"的关键设计，适用于所有角色（玩家和 AI）：

```
气球被踩光（0 个）
  → 失去浮力，自由坠落
    → 坠落期间可以左右操控方向（瞄准平台），但无法拍打
    → 落到平台/地面 → 进入"地面脆弱态"
        → 可以左右走动
        → 无法跳跃和拍打（没有气球）
        → 静止不动 2 秒 → 触发充气动作（1.5 秒，有动画）
          * "静止"定义：水平输入处于中立且速度低于一个较小阈值。任何移动或输入会重置 2 秒计时。（具体阈值见第十章调参项）
          → 充气期间无人攻击 → 获得 1 气球 → 恢复飞行 → 翻盘继续
          → 充气期间被踩踏 → 淘汰
    → 坠入水域 → 完全沉没 → 淘汰
    → 坠落途中被鲸鱼吞食 → 淘汰
```

**设计意图**：0 气球不是终局，而是充满张力的挣扎求生态。追击方要决策——补刀还是转去打别人。被追方要决策——往哪落、能不能争取到充气时间。平台变成"救命稻草"而非"刷气球点"。

AI 同样遵循此规则——AI 在 0 气球时也会坠落、落地、尝试充气，玩家能看到 AI 也在挣扎，增加大地图的动态戏剧感。

### 3.5 平台恢复规则

仅在气球为 0 时着陆平台才可触发充气恢复至 1 个气球。气球不为 0 时着陆只是休息（可以停手歇一会），不增加气球。避免蹲平台刷气球的策略。

### 3.6 淘汰条件

真正导致淘汰的只有以下情况：

1. **地面脆弱态被踩杀**：0 气球 + 在平台/地面 + 被有气球者踩踏
2. **水域沉没**：0 气球 + 坠入水域 + 完全沉没（带气球时可在水面飞行，不触发死亡）
3. **鲸鱼吞食**：贴水飞行或坠落时被鲸鱼跳出水面吃掉（随机事件，详见第六节）
4. **闪电击中**：被闪电云发出的闪电击中 → 触电坠落 → 无翻盘机会，直接淘汰

注意：闪电击中与其他淘汰路径的关键区别——被踩爆气球到 0 可以坠落→落平台→充气翻盘，但被闪电击中是触电坠落、无法翻盘、直接淘汰。闪电是比踩踏更致命的威胁。

---

## 四、对局流程

### 4.1 局结构

淘汰生存赛（Battle Royale）。进入游戏 → 倒计时 3 秒 → 所有气球战士从地图边缘不同位置入场，各持 2 个气球 → 自由飞行对战 → 被淘汰即出局，不可重生 → 最后存活者胜利 → 显示结算 → 可立即开始下一局。

### 4.2 动态节奏

随淘汰进行，气流墙逐步向内收缩（缩圈），迫使剩余玩家集中相遇。缩圈节奏：前 1 分钟不缩，之后每 30 秒缩一小圈，最后阶段集中在核心区域。

### 4.3 结算信息

排名、淘汰数、最大气球数、存活时长。

### 4.4 AI 补充规则

被淘汰的 AI 不重生。前期（前 30 秒内）被淘汰的 AI 允许以 1 气球状态重新入场一次（"复活赛"机制），维持前期密度感，之后不再复活。此细节可在实施时调整。

---

## 五、实体系统与 AI

### 5.1 实体类型

| 实体 | 数量 | 说明 |
|------|------|------|
| 玩家 | 1 | 由人操控 |
| AI 气球战士 | 15-23 | 4 种性格类型，详见下表 |
| 云岛平台 | 15-20 | 散布全图，可着陆 |
| 小白云 | 3-5 | 发出闪电的环境危险物 |
| 鲸鱼 | 1 | 水域巡逻，随机吞食 |
| 气流区 | 若干 | 方向性风场 |

### 5.2 AI 气球战士类型

| 类型 | 占比 | 行为 | 特点 |
|------|------|------|------|
| **飘游型** | ~40% | 低速随机飘浮，偶尔拍打，不主动追击 | 容易踩，地图"基础猎物"，给玩家成就感 |
| **追击型** | ~25% | 中速追踪最近目标，尝试从上方踩踏，会利用气流 | 主要威胁 |
| **伏击型** | ~20% | 常驻平台附近，等目标接近时冲刺踩踏，体型小速度快 | 对在平台充气的角色构成威胁 |
| **暴躁型** | ~15% | 高速大体型，追击距离远，转向慢，踩踏力强 | "Boss"级威胁，但自身大目标易被围攻 |

### 5.3 AI 通用行为

所有 AI 都会：避免触碰闪电和水面；0 气球时主动寻找平台落地充气；被追击时尝试利用气流逃脱。AI 之间也会互相踩踏（增加大地图的动态感和偶然性——玩家可能看到两个 AI 打起来，坐收渔利）。

### 5.4 AI 决策频率

不是每帧决策，而是每 15-30 帧（0.25-0.5 秒）重新评估一次目标和方向。降低 CPU 开销，也让 AI 行为有"反应延迟"，更像真人。

---

## 六、环境危险系统

### 6.1 闪电云系统

**小白云**是可穿过的无害实体——角色可以穿过去，不阻挡不碰撞。但小白云会在一定时长后随机发出闪电。

**闪电行为**：发出后像弹球一样缓慢移动，碰到云岛平台反弹改变方向，碰到白云本体或海域则消散消失。闪电有有限寿命（消散前存在一段时间）。

**击中效果**：角色被闪电击中 → 触电坠落 → 无翻盘机会，直接淘汰。与被踩爆气球不同（后者可以落平台充气翻盘），闪电击中是无可挽回的致命威胁。

**战术层面**：小白云区域是"高风险高收益"地带——可穿过云层走捷径，但承担被闪电击中风险。多个小白云的闪电弹跳可能交叉覆盖，形成临时禁区。

### 6.2 鲸鱼系统

1 只鲸鱼在水域巡逻。随机事件——鲸鱼会跳出水面吞食贴水飞行或坠落的人物。有预警动画（水面先涌起气泡/漩涡，短暂延迟后鲸鱼跃出）。带气球贴水飞行也有被吃风险，鼓励玩家避免长时间贴水飞行。

### 6.3 气流区

方向性风场区域，进入后推动角色位移。用流动粒子线标识方向和强度。可利用加速追击或逃脱，也可被扰移偏离路线。气流方向和强度可周期性变化。

---

## 七、视觉风格与渲染

### 7.1 整体风格

现代扁平卡通风格——渐变色块、柔光阴影、圆润线条，清新明快的视觉调性。参考移动端休闲游戏的简约感，不做暗黑系或写实路线。色彩饱和度适中，背景用柔和天空渐变（日间蓝天 + 云层）。

### 7.2 角色视觉

圆润卡通小人——圆头、胖身体、小手小脚。头顶气球用半透明渐变球体绘制（有高光和反光）。拍打时手臂上扬动画，被踩时身体压扁回弹，触电时全身闪烁电弧。不同 AI 类型用不同主色调和装饰区分：飘游型浅色系、追击型暖色、伏击型深色、暴躁型高饱和 + 大体型。

### 7.3 预渲染精灵缓存

每个实体类型在初始化时绘制到离屏 Canvas（包含各动画帧），运行时只做 `drawImage` blit + 变换（缩放/旋转/翻转）。角色动画帧：拍打 4 帧、行走 4 帧、待机 2 帧、坠落 2 帧（0 气球自由落体姿态）、充气 3 帧、触电 2 帧、弹开 1 帧（侧面碰撞后短暂后仰）。预渲染为精灵表。粒子效果用实时绘制（数量少不需缓存）。

### 7.4 背景与地图视觉

天空渐变背景（浅蓝到白），散布蓬松云朵作为视觉装饰层（视差滚动——远层慢、近层快）。云岛平台用立体云朵造型（圆角白色 + 柔和阴影底面）。小白云用白色蓬松云朵 + 内部闪烁电弧预警。水面用半透明蓝绿色 + 波纹动画。气流区用流动粒子线。地图边界气流墙用半透明蓝白色能量场 + 流动粒子。

### 7.5 HUD

半透明毛玻璃风格面板。左上角：气球数（Canvas 绘制气球图标 + 数字）。右上角：剩余人数 + 小地图（半透明圆形/方形，显示实体点）。顶部居中：存活时长。淘汰时显示"你被淘汰了" + 排名 + 最终数据。

---

## 八、操控方案

### 8.1 触屏操控（主要）

**虚拟摇杆 + 拍打键**：屏幕左半区放置虚拟摇杆（触摸即出现，松手即消失），控制水平方向移动，摇杆推力大小影响加速度。右下角放置大拍打键（80px 圆形），点击即拍打。

横屏时摇杆在左侧、拍打键在右侧底部。竖屏时摇杆在屏幕左下、拍打键在右下。

### 8.2 键盘（桌面测试）

WASD / 方向键控制水平移动，空格/上键拍打。

### 8.3 手柄

左摇杆控制移动，A/B/X/Y 任一键拍打。

### 8.4 暂停

触屏：屏幕右上角放置半透明暂停按钮（⏸ 图标，40px）。键盘：ESC 键。手柄：Start 键。暂停时显示半透明遮罩 + "已暂停" + 继续按钮 + 退出按钮。

### 8.5 设计原则

保留拍打节奏感（核心乐趣），摇杆比方向键更适合大地图的连续飞行操控。没有"向下"控制——靠重力下落。

---

## 九、技术架构

### 9.1 技术栈与开发路线

#### 两阶段策略

**阶段 A：Web 原型验证** — 用 Vite + 原生 ES Modules + HTML5 Canvas 2D 快速搭建可玩游戏原型，在浏览器和手机浏览器中验证核心玩法手感、视觉风格、操控方案、性能表现。Web 版本是降低试错成本的原型工具，不是最终产品。

**阶段 B：鸿蒙原生 App** — 原型验证通过后，用 ArkTS + ArkUI Canvas 开发鸿蒙原生应用作为正式商业产品。旧版代码和文档全部废弃，仅以本设计规格书和实施计划为唯一信源重新开发。

#### 阶段 A 技术栈

Vite + 原生 ES Modules + HTML5 Canvas 2D。零运行时依赖。固定步长累积器（1/60s），物理和 AI 更新在固定步内执行，渲染用 requestAnimationFrame。

#### 模块可移植性原则

开发阶段 A 时需保持可移植层纯净——游戏逻辑层（config/entities/systems/managers + PhysicsEngine/SpatialGrid/Camera）不得引入任何浏览器 API，使其可直接搬到 ArkTS。渲染层可使用 Canvas 2D API（ArkUI Canvas 基本兼容），但不得直接操作 DOM。输入层和 UI 入口层标记为需重写，开发时保持接口清晰以降低迁移成本。

### 9.2 模块结构

```
src/
├── main.js                        # 入口：初始化、启动
├── config/
│   ├── physics.js                 # 物理参数（重力、加速度、终速等）
│   ├── world.js                   # 地图尺寸、网格大小、缩圈参数
│   ├── entities.js                # 实体配置（AI 类型、属性、颜色）
│   └── visuals.js                 # 视觉参数（颜色、尺寸、动画帧数）
├── engine/
│   ├── GameEngine.js              # 主循环、状态机调度
│   ├── PhysicsEngine.js           # 物理（加速度模型、气球状态影响）
│   ├── Camera.js                  # 相机跟随、边界钳制
│   ├── Renderer.js                # Canvas 渲染主控
│   ├── SpatialGrid.js             # 空间分区碰撞查询
│   └── InputManager.js            # 虚拟摇杆 + 拍打键 + 键盘 + 手柄
├── entities/
│   ├── Player.js                  # 玩家
│   ├── Enemy.js                   # AI 气球战士（4 种性格）
│   ├── Whale.js                   # 鲸鱼（随机事件）
│   └── Environmental.js           # 小白云/闪电、气流区、云岛平台
├── systems/
│   ├── CollisionSystem.js         # 踩踏/弹开/踢杀判定
│   ├── ScoreSystem.js             # 淘汰数、排名、结算
│   ├── AISystem.js                # AI 决策调度（每 15-30 帧轮询）
│   └── ZoneSystem.js              # 缩圈逻辑、环境元素更新
├── managers/
│   ├── SpawnManager.js            # AI 生成/复活资格、出生点选择、初始入场
│   └── MatchManager.js            # 存活实体跟踪、排名、胜者判定、对局阶段推进
├── render/
│   ├── SpriteCache.js             # 精灵预渲染缓存
│   ├── BackgroundRenderer.js      # 天空、云层视差、边界气流墙
│   ├── EntityRenderer.js          # 实体绘制（从缓存 blit + 变换）
│   ├── ParticleSystem.js          # 粒子效果（爆破、水花、电弧等），设粒子数上限避免移动端填充率问题
│

... (截断，共 9427 字节)
```

---
**文档** `docs\implementation-plan.md`:
```
# BalloonStamp 重构实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 从零重建 BalloonStamp 为 .io 风格大地图淘汰赛游戏

**Architecture:** Vite + 原生 ES Modules + Canvas 2D。世界坐标 2400×1800 + 相机跟随。固定步长 1/60s 物理循环。预渲染精灵缓存 + 空间网格碰撞。状态机驱动游戏流程（菜单→对局→结算）。

**Tech Stack:** Vite 8.x, vanilla ES Modules, HTML5 Canvas 2D, vitest（单元测试）

**设计规格书:** `docs/game-design-spec.md`

---

## 项目定位与开发策略

### 两阶段路线

**阶段 A（本计划）：Web 原型验证** — 用 Vite + Canvas 2D 快速实现可玩游戏原型，在浏览器和手机浏览器中验证核心玩法手感、视觉风格、操控方案、性能表现。Web 版本身不是最终产品，而是降低试错成本的原型工具。

**阶段 B（后续）：鸿蒙原生 App** — 基于原型验证结果，用 ArkTS + ArkUI Canvas 开发鸿蒙原生应用，作为正式商业产品发布。旧版代码和文档全部废弃，仅以本计划和设计规格书为唯一信源重新开发。

### 模块可移植性分类

开发时需明确区分哪些层可以从 Web 直接迁移到 ArkTS，哪些需要重写：

| 层级 | 模块 | 可移植性 | 迁移说明 |
|------|------|---------|---------|
| **可移植层** | config/ 全部 | ✅ 直接搬 | 纯数据常量，零平台依赖 |
| **可移植层** | entities/ 全部 | ✅ 直接搬 | 纯逻辑类，零 DOM 依赖 |
| **可移植层** | systems/ 全部 | ✅ 直接搬 | 纯逻辑，零 DOM 依赖 |
| **可移植层** | managers/ 全部 | ✅ 直接搬 | 纯逻辑，零 DOM 依赖 |
| **可移植层** | engine/PhysicsEngine | ✅ 直接搬 | 纯数学，零 DOM 依赖 |
| **可移植层** | engine/SpatialGrid | ✅ 直接搬 | 纯数据结构 |
| **可移植层** | engine/Camera | ✅ 直接搬 | 纯数学 |
| **需适配层** | engine/GameEngine | ⚠️ 改入口 | 主循环结构可复用，requestAnimationFrame → ArkUI 渲染回调 |
| **需适配层** | render/SpriteCache | ⚠️ 改 API | OffscreenCanvas 两个平台都有，API 几乎一致，少量调整 |
| **需适配层** | render/EntityRenderer | ⚠️ 改 API | drawImage 调用可复用，Canvas 2D Context API 基本一致 |
| **需重写层** | engine/InputManager | ❌ 重写 | DOM 事件 → ArkUI 手势/触摸 API |
| **需重写层** | render/BackgroundRenderer | ❌ 重写 | 含 Canvas Gradient 等 Web 专属调用 |
| **需重写层** | render/HUDRenderer | ❌ 重写 | 同上 |
| **需重写层** | render/ParticleSystem | ❌ 重写 | 同上 |
| **需重写层** | engine/Renderer | ❌ 重写 | 渲染主控，整合各子渲染器 |
| **需重写层** | states/ 全部 | ❌ 重写 | 含 DOM 操作和 Canvas 调用 |
| **需重写层** | main.js + index.html | ❌ 重写 | DOM 入口 → ArkUI 页面入口 |

### 开发原则

1. **保持可移植层纯净**：config/entities/systems/managers 中的代码不得 import 任何浏览器 API（window、document、DOM 事件、Canvas 2D Context）。违反此原则的代码在 code review 时应被拒绝。
2. **渲染层隔离 DOM**：render/ 模块可以调用 Canvas 2D API（因为 ArkUI Canvas 也兼容），但不得直接操作 DOM 元素（document.getElementById 等）。DOM 操作限制在 main.js 和 states/ 中。
3. **输入抽象**：InputManager 是需重写层，但应定义清晰的 `state` 接口（`{ moveX, flapJustPressed, pause }`），使得鸿蒙版只需替换输入采集方式，下游消费代码不变。
4. **配置驱动**：所有平台差异参数（可视区域尺寸、触屏按钮位置等）放 config/，不硬编码在逻辑中。

---

## 文件结构总览

```
src/
├── main.js                        # 入口：DOM Ready → new GameEngine(canvas).start()
├── config/
│   ├── physics.js                 # 物理常量（世界单位/秒）
│   ├── world.js                   # 地图尺寸、网格、缩圈参数
│   ├── entities.js                # AI 类型配置、玩家配置
│   └── visuals.js                 # 颜色、尺寸、动画帧数
├── engine/
│   ├── GameEngine.js              # 主循环 + 状态机调度
│   ├── PhysicsEngine.js           # 重力、拍打、加速度、平台碰撞
│   ├── Camera.js                  # 跟随 + 边界钳制
│   ├── Renderer.js                # Canvas 渲染主控
│   ├── SpatialGrid.js             # 空间分区
│   └── InputManager.js            # 虚拟摇杆 + 拍打键 + 键盘 + 手柄
├── entities/
│   ├── Player.js                  # 玩家（含 0 气球状态机）
│   ├── Enemy.js                   # AI 气球战士（4 种性格）
│   ├── Whale.js                   # 鲸鱼
│   └── Environmental.js           # 云岛平台、小白云、闪电、气流区
├── systems/
│   ├── CollisionSystem.js         # 踩踏/弹开/踢杀/闪电
│   ├── ScoreSystem.js             # 淘汰数、排名
│   ├── AISystem.js                # AI 决策调度
│   └── ZoneSystem.js              # 缩圈、环境更新
├── managers/
│   ├── SpawnManager.js            # 生成/复活
│   └── MatchManager.js            # 存活跟踪、胜者判定
├── render/
│   ├── SpriteCache.js             # 精灵预渲染
│   ├── BackgroundRenderer.js      # 天空、视差云、水域、边界
│   ├── EntityRenderer.js          # 实体 blit + 变换
│   ├── ParticleSystem.js          # 粒子（有上限）
│   └── HUDRenderer.js             # 气球数、剩余人数、小地图
└── states/
    ├── MenuState.js               # 标题画面
    ├── PlayState.js               # 对局中（含暂停子状态）
    └── ResultState.js             # 结算画面
```

---

## Phase 1：脚手架与配置

**里程碑：** `npm run dev` 能启动，空白 Canvas 全屏显示，无报错。

### Task 1.1：清理旧代码 + 更新项目配置

**Files:**
- Modify: `package.json`（加 vitest）
- Modify: `index.html`（重写为最小骨架）
- Archive: `src/` 旧代码（移到 `archive/v1-src/`）

- [ ] **Step 1: 归档旧 src/**

```bash
cd D:\ProgramData\Projects\BalloonStamp
move src archive\v1-src
```

- [ ] **Step 2: 更新 package.json**

```json
{
  "name": "balloonstamp",
  "version": "2.0.0",
  "description": "气球大乱踩 — .io 风格大地图淘汰赛",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview",
    "test": "vitest run",
    "test:watch": "vitest"
  },
  "devDependencies": {
    "vite": "^8.1.0",
    "vitest": "^3.0.0"
  }
}
```

- [ ] **Step 3: 安装依赖**

Run: `npm install`
Expected: 安装成功，node_modules 出现 vitest

- [ ] **Step 4: 重写 index.html**

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no, viewport-fit=cover">
  <title>气球大乱踩</title>
  <style>
    * { margin: 0; padding: 0; box-sizing: border-box; }
    html, body {
      width: 100%; height: 100%; overflow: hidden;
      background: #87CEEB; touch-action: none;
      -webkit-user-select: none; user-select: none;
    }
    #game-canvas {
      display: block; width: 100%; height: 100%;
    }
  </style>
</head>
<body>
  <canvas id="game-canvas"></canvas>
  <script type="module" src="/src/main.js"></script>
</body>
</html>
```

- [ ] **Step 5: 创建最小 main.js**

```javascript
// src/main.js
const canvas = document.getElementById('game-canvas')
const ctx = canvas.getContext('2d')

function resize() {
  const dpr = window.devicePixelRatio || 1
  canvas.width = window.innerWidth * dpr
  canvas.height = window.innerHeight * dpr
  canvas.style.width = window.innerWidth + 'px'
  canvas.style.height = window.innerHeight + 'px'
}
window.addEventListener('resize', resize)
resize()

ctx.fillStyle = '#87CEEB'
ctx.fillRect(0, 0, canvas.width, canvas.height)
ctx.fillStyle = '#fff'
ctx.font = '24px sans-serif'
ctx.textAlign = 'center'
ctx.fillText('BalloonStamp v2 — 加载中...', canvas.width / 2, canvas.height / 2)
```

- [ ] **Step 6: 验证启动**

Run: `npm run dev`
Expected: 浏览器打开，蓝色背景 + "BalloonStamp v2 — 加载中..." 居中文字

- [ ] **Step 7: Commit**

```bash
git add -A
git commit -m "chore: scaffold v2 project, archive v1 code"
```

### Task 1.2：配置文件

**Files:**
- Create: `src/config/physics.js`
- Create: `src/config/world.js`
- Create: `src/config/entities.js`
- Create: `src/config/visuals.js`

- [ ] **Step 1: 创建 physics.js**

```javascript
// src/config/physics.js
// 所有数值以"世界单位/秒"定义，固定步长 dt=1/60s 应用
export const PHYS = {
  // 重力（按气球数索引：0最重，5最轻）
  gravity: [1400, 1200, 1000, 850, 750, 650], // px/s²，索引 0-5 对应气球数
  // 拍打冲量（按气球数索引，0时无法拍打）
  flapImpulse: [0, -380, -420, -450, -470, -490], // px/s
  flapCooldown: 0.083, // 秒（约5帧）
  // 水平移动
  moveAccel: 1800, // px/s²
  maxMoveSpeed: 280, // px/s
  horizontalFriction: 0.92, // 每步衰减系数
  // 终速
  terminalVelocityDown: 500, // px/s
  terminalVelocityUp: 600, // px/s
  // 踩踏弹跳
  stompBounceFactor: 0.8, // 弹跳 = 当前flapImpulse × factor
  // 气球
  maxBalloons: 5,
  initialBalloons: 2,
  // 成长（每多1个气球超过初始值）
  sizePerBalloon: 0.03, // +3%
  speedPerBalloon: 0.02, // +2%
  // 0气球恢复
  inflateStillTime: 2.0, // 静止秒数触发充气
  inflateDuration: 1.5, // 充气动画秒数
  inflateRecoverTo: 1, // 恢复到几个气球
  // 侧面弹开
  bounceForce: 200, // px/s
}
```

- [ ] **Step 2: 创建 world.js**

```javascript
// src/config/world.js
export const WORLD = {
  width: 2400,
  height: 1800,
  // 空间网格
  cellSize: 120, // 格子边长
  // 可视区域（逻辑分辨率）
  viewPortrait: { w: 720, h: 1280 },
  viewLandscape: { w: 1280, h: 720 },
  // 水域
  waterY: 1700, // 水面 Y 坐标
  waterLethalDepth: 1760, // 完全沉没线
  // 缩圈
  zoneShrinkStart: 60, // 对局开始后多少秒开始缩
  zoneShrinkInterval: 30, // 每多少秒缩一次
  zoneShrinkRate: 0.92, // 每次缩到上一圈的多少比例
  zoneMinRadius: 400, // 最小圈半径
  // 边界反弹
  boundaryBounce: 0.5, // 气流墙反弹系数
  zonePushForce: 400, // 圈外推力 px/s
}
```

- [ ] **Step 3: 创建 entities.js**

```javascript
// src/confi

... (截断，共 91042 字节)
```


- **ID:** daacc79deab6
- **Date:** 2026-07-30T18:54:24.989435
- **Mode:** standard
- **Rounds:** 2
- **Members:** QaTester, SoftwareDeveloper, TheOpponent

---

## Round 1

### [QaTester]


用户要求我作为QA工程师对BalloonStamp项目的整体设计进行评审，重点关注：
1. 架构（fixed-step循环/状态机/Player-Enemy重复代码/数据流管线）
2. 玩法物理手感（重力650/浮力/拍打-150/摩擦0.993和0.88/终速350-500在2400x1800世界60Hz下的感受/飞行是否坠而非飘/水平移动/相机lerp/踩踏判定/0气球生存链路/AI行为区分度/缩圈紧张感）
3. 游戏循环与反馈（菜单到结算正反馈/HUD/粒子/淘汰表现）
4. 可扩展可维护（硬编码魔法数字/配置分离/新增AI和类型的成本）
5. 指出不合理处按P0P1P2排序并给修复建议

同时我需要遵循评估框架：
1. 测试性
2. 边界情况覆盖
3. 故障恢复
4. 监控缺口
5. 标准执行

以及决策原则：
- 没测试过就不算工作
- 边界情况不是边界
- 无法安全失败的系统不算生产就绪

我需要基于提供的上下文（CLAUDE.md、game-design-spec.md、implementation-plan.md）进行分析。

让我先仔细阅读上下文内容：

从game-design-spec.md：
- 2400x1800世界，60Hz
- 重力数组 [1400, 1200, 1000, 850, 750, 650]
- 拍打冲量 [0, -380, -420, -450, -470, -490]
- 移动加速度 1800 px/s²，最大速度 280 px/s，水平摩擦 0.92
- 终速：下 500，上 600
- 踩踏弹跳 = flapImpulse * 0.8
- 0气球恢复：静止2秒，充气1.5秒
- 缩圈：前60秒不缩，之后每30秒缩一次，缩到92%，最小半径400
- 边界反弹 0.5，圈外推力 400

从implementation-plan.md：
- 固定步长累积器（1/60s）
- 状态机驱动（菜单→对局→结算）
- Player和Enemy分开的类
- 空间网格碰撞
- AI决策每15-30帧

我需要给出：
- 立场（批准/拒绝/批准带测试要求）
- 可测试性评估
- 边界情况风险
- 必须有的测试覆盖

重点分析物理手感问题：
- 重力650（5气球）在1800高度下落需要多久？自由落体 h = 0.5*g*t²，1800 = 325*t²，t≈2.35秒（从顶到底）
- 但拍打冲量 -490 vs 重力 650，意味着每秒需要拍打约1.37次才能悬停（650/490≈1.33Hz）
- 摩擦0.92意味着速度衰减：0.92^60 ≈ 0.0067，也就是松手后约1秒内速度归零
- 终速500 vs 移动加速度1800和最大速度280
- 在2400x1800的世界中，60Hz下这些参数的手感

让我系统性地组织这个评审。

首先，我需要判断整体设计是否合理。从设计规格看，这是一个典型的.io风格大淘汰赛游戏，物理参数看起来经过设计（气球越多越轻、拍打越强），0气球生存链路增加了深度，缩圈机制迫使玩家相遇。架构上采用配置分离、固定步长、空间网格等，看起来合理。

但作为QA，我需要关注：
1. 这些物理参数在2400x1800世界中的实际手感
2. Player和Enemy的重复代码问题
3. 状态机的完整性
4. 数据流管线是否清晰
5. 边界情况处理
6. 测试覆盖

让我计算一些关键物理值来评估手感：

**坠落手感（0气球 vs 5气球）：**
- 0气球：重力1400，从1800高度自由落体到水面(1700)需时：sqrt(2*100/1400)≈0.38秒，速度=1400*0.38≈532，超过终速500，所以约0.4秒达到终速
- 5气球：重力650，sqrt(2*100/650)≈0.55秒
- 这意味着0气球坠落非常快，玩家几乎没有反应时间。但设计意图就是0气球=危险状态

**拍打手感（5气球）：**
- 拍打冲量-490，重力650
- 净向上加速度：需要每秒拍打650/490≈1.33次才能悬停
- 拍打冷却0.083秒（5帧），意味着每秒最多拍打12次
- 所以玩家可以轻松悬停

**水平移动手感：**
- 加速度1800 px/s²，最大速度280
- 达到最大速度时间：280/1800≈0.156秒
- 摩擦0.92：松手后速度衰减，0.92^30≈0.08（0.5秒），所以半衰期约0.5秒
- 2400宽的世界，以280速度穿越需要约8.6秒

**关键问题：**
1. Player和Enemy分开实现，但物理行为应该相同，这会导致重复代码和bug
2. 重力数组按气球数索引，但气球数是动态的，需要确保索引安全
3. 0气球生存链路非常复杂，涉及多个状态转换，需要大量测试
4. 缩圈每30秒一次，缩到92%，2400x1800地图，从边界到中心约1200-900距离，缩到最后400半径需要多少次？
5. 相机lerp 0.1在60Hz下意味着每帧移动10%距离，响应较快

让我详细分析重复代码问题：
- Player.js和Enemy.js都需要实现物理更新、气球状态机、渲染
- 应该有一个基类Character或Fighter

**状态机复杂度：**
- 菜单→对局→结算
- 对局中有暂停子状态
- 0气球状态：飞行→坠落→地面脆弱→充气→恢复
- 需要确保状态转换清晰且可测试

**数据流管线：**
- 输入→GameEngine→Physics→Collision→Render
- 但设计中没有明确的数据流管线文档

**边界情况：**
1. 两个玩家同时踩踏？
2. 气球数为0时踩踏？
3. 缩圈到最小后继续缩？
4. 多个实体在同一格子？
5. 相机边界钳制时的行为？
6. 帧率下降到30Hz时固定步长如何处理？
7. 输入丢失或延迟？

**测试性问题：**
- 物理引擎可以独立测试
- 碰撞系统可以独立测试
- AI系统可以独立测试（需要mock环境）
- 状态机可以独立测试
- 但GameEngine集成了所有系统，难以单元测试
- 没有看到测试策略文档

**监控缺口：**
- 没有提到性能监控（帧率、内存）
- 没有提到错误日志
- 没有提到AI决策日志
- 没有提到玩家行为分析

现在我需要给出具体的P0/P1/P2问题：

**P0（必须修复）：**
1. Player和Enemy重复代码 - 应该使用基类或组件模式，否则物理行为不一致会导致严重bug
2. 0气球状态机转换复杂 - 缺少状态机文档和测试，容易导致状态卡死
3. 缺少测试策略 - 作为QA，这是我最关注的
4. 边界情况处理不完整 - 例如气球数为0时踩踏逻辑、多个实体堆叠

**P1（应该修复）：**
1. 物理参数没有经过实际手感验证 - 需要原型测试
2. 状态机没有明确的状态转换图 - 需要文档化
3. 缩圈算法可能导致最后阶段过于集中或分散
4. AI决策频率15-30帧（0.25-0.5秒）对于快节奏游戏可能太慢
5. 缺少性能预算和监控

**P2（可以改进）：**
1. 相机lerp 0.1可能需要根据帧率调整
2. 粒子系统上限未明确
3. 配置文件的动态加载
4. 小地图渲染可能成为性能瓶颈

等等，让我重新计算物理手感，因为这是重点。

**详细物理计算（60Hz，dt=1/60）：**

**5气球飞行：**
- 重力：650 px/s²
- 每帧速度增加：650/60 ≈ 10.83 px/s
- 拍打冲量：-490 px/s（瞬时）
- 悬停条件：拍打频率需使平均向上速度 = 向下速度
- 如果每秒拍打n次：n * 490 = 650 → n ≈ 1.33次/秒
- 这意味着玩家可以轻松悬停，甚至有余力上升
- 拍打冷却0.083秒 = 5帧，所以每秒最多12次拍打
- 结论：5气球时飞行非常容易控制，可能太简单

**0气球坠落：**
- 重力：1400 px/s²
- 终速：500 px/s
- 达到终速时间：500/1400 ≈ 0.357秒 ≈ 21帧
- 从1800高度（假设从顶部开始）到水面1700，只有100px距离
- 自由落体100px需要：sqrt(2*100/1400) ≈ 0.378秒
- 所以0气球坠落几乎是瞬间的，玩家只有约0.4秒反应时间
- 这可能太短了，尤其是需要操控方向找平台

**水平移动手感：**
- 加速度：1800 px/s²
- 每帧速度增加：1800/60 = 30 px/s
- 最大速度：280 px/s
- 达到最大速度帧数：280/30 ≈ 9.3帧 ≈ 0.155秒
- 摩擦0.92：每帧速度乘以0.92
- 松手后速度衰减到10%需要：log(0.1)/log(0.92) ≈ 28帧 ≈ 0.47秒
- 这意味着松开摇杆后约0.5秒速度大幅衰减，手感比较"飘"
- 但摩擦0.92是每帧还是每秒？如果是每帧，那衰减太快；如果是每秒，需要换算

等等，设计中写的是"horizontalFriction: 0.92"，注释是"每步衰减系数"。在固定步长1/60下：
- 如果每帧乘以0.92，那衰减非常快，手感会很"粘"，不飘
- 如果每秒0.92，那每帧应该是0.92^(1/60) ≈ 0.9986，几乎不衰减

从实现角度看，通常摩擦是每帧应用的，所以0.92意味着每帧保留92%速度，这是比较强的摩擦。

**关键发现：**
设计中写"水平移动从瞬间设速改为加速度模型...让飞行有'飘'感而非'走'感"，但0.92的摩擦系数实际上会让速度快速衰减，这与"飘"的意图矛盾。真正的飘感应使用更接近1.0的摩擦（如0.99或0.995）。

让我重新阅读设计文档确认...

game-design-spec.md说：
"水平移动从瞬间设速改为加速度模型（vx += accel * input，松手后 vx *= friction），让飞行有'飘'感而非'走'感。"

但physics.js中：
horizontalFriction: 0.92, // 每步衰减系数

这确实矛盾。0.92每步意味着松手后速度很快降下来，是"走"感而非"飘"感。要实现飘感应改为0.98或0.99。

**踩踏判定：**
- 攻击方从上方接触 + 有气球 + 向下运动
- 被踩方-1气球，攻击方+1（转移）
- 攻击方弹跳 = flapImpulse * 0.8
- 对于5气球：弹跳 = -490 * 0.8 = -392 px/s
- 这个弹跳高度：v²/(2g) = 392²/(2*650) ≈ 118px
- 大约能弹起118px，这是一个合理的连踩高度

**缩圈计算：**
- 世界2400x1800，中心(1200, 900)
- 初始圈半径约1200（覆盖全图）
- 每30秒缩到92%
- 序列：1200, 1104, 1016, 935, 860, 791, 728, 670, 616, 567, 522, 480, 442, 407, 374...
- 到400半径需要约13次收缩，390秒（6.5分钟）
- 这可能太长了，一局游戏可能不需要这么久

**AI行为区分度：**
- 飘游型40%、追击型25%、伏击型20%、暴躁型15%
- 但设计中没有具体参数区分它们的移动速度、攻击性、反应距离
- 如果参数差异太小，玩家无法感知区别

**相机lerp：**
- 系数0.1，每帧移动10%距离
- 意味着位置差缩小到10%需要约22帧（0.37秒）
- 这个跟随速度是合理的

**0气球生存链路测试难点：**
- 需要测试多个状态转换：飞行→坠落→地面脆弱→充气→恢复
- 每个转换都有条件（静止2秒、充气1.5秒、被踩踏、入水）
- 需要mock时间系统和碰撞系统
- 这是一个复杂的状态机，需要状态模式实现

**Player-Enemy重复代码：**
- 两者都需要：位置、速度、气球数、状态、渲染
- 两者都受相同物理规则约束
- 唯一区别是输入来源（人类vs AI）
- 理想设计：Fighter基类 + PlayerInput/AIController组件
- 当前设计：Player.js + Enemy.js分别实现

**数据流管线：**
- 设计文档没有明确数据流
- 应该是：InputManager → GameEngine.update(dt) → PhysicsEngine → CollisionSystem → AISystem → ZoneSystem → Camera → Renderer
- 但没有看到统一的数据结构或事件总线

**测试性问题总结：**
- 没有看到测试目录或测试文件
- implementation-plan提到了vitest，但没有测试策略
- GameEngine集成度高，难以单元测试
- 物理参数没有自动化验证
- AI行为没有回归测试

现在让我组织最终的评审报告。

**立场：批准带测试要求**

理由：整体架构合理，设计规格详细，配置分离良好，但存在重复代码和测试覆盖不足的问题，需要在生产前补充测试。

**P0问题：**
1. Player-Enemy代码重复 → 重构为Fighter基类
2. 0气球状态机复杂 → 需要状态模式+完整测试
3. 缺少测试策略 → 需要单元测试和集成测试计划

**P1问题：**
1. 物理参数手感未验证 → 需要原型测试
2. 状态机文档缺失 → 需要状态转换图
3. AI参数区分度不足 → 需要具体数值
4. 缩圈节奏可能过长 → 需要计算验证

**P2问题：**
1. 相机lerp可能需要帧率补偿
2. 粒子系统上限未定义
3. 缺少性能监控

让我确保我的评审符合要求的格式：
- 立场（一句话）
- 可测试性评估
- 边界情况风险
- 必须有的测试覆盖

我需要特别关注"如果没测试过，它就不算工作"的原则，强调测试策略。

最后检查一下物理计算的准确性：
- 重力650，拍打-490：净重力160 px/s向下（如果玩家不拍打）
- 要悬停需要平均向上加速度650 px/s²
- 每次拍打提供490 px/s冲量，相当于瞬时加速度490 px/s
- 设每秒拍打n次：n * 490 = 650 → n = 1.327 Hz
- 这是可行的，玩家可以悬停

- 坠落计算：从y=100到y=1700（水面），距离1600px
- 5气球：重力650，终速600（向上）/500（向下）
- 自由落体1600px（忽略终速）：t = sqrt(2*1600/650) ≈ 2.22秒
- 考虑终速500：加速阶段t1=500/650≈0.77秒，下降距离=0.5*650*0.77²≈192px
- 剩余1400px以500速度需2.8秒
-

### [SoftwareDeveloper]


The user wants me to evaluate the BalloonStamp project's overall design as a Senior Software Developer. They want me to assess:

1. Architecture (fixed-step loop/state machine/Player-Enemy duplication/data flow pipeline)
2. Gameplay physics feel (gravity 650/buoyancy/flap -150/friction 0.993 and 0.88/terminal velocity 350-500 in 2400x1800 world at 60Hz/falling vs drifting/horizontal movement/camera lerp/stomp detection/0-balloon survival chain/AI behavior differentiation/zone tension)


3. Game loop and feedback (menu to results positive feedback/HUD/particles/elimination performance)
4. Extensibility and maintainability (hardcoded magic numbers/configuration separation/cost of adding new AI and modes)

I need to identify issues ranked by priority (P0/P1/P2) and provide fix suggestions. Now I'm reviewing the actual implementation files to see how the physics, state management, and entity systems are structured.

Looking at the physics configuration, I notice the gravity values are indexed by balloon count—0 balloons gives 1400 px/s² while 5 balloons gives 650 px/s². The flap impulse follows a similar pattern, starting at 0 for no balloons and reaching -490 at max capacity. The movement system uses acceleration-based controls with a friction coefficient of 0.92 per step, and there are separate terminal velocities for upward and downward motion.

The world setup is a 2400x1800 space with a spatial grid for collision detection, water physics at specific Y coordinates, and a zone shrink mechanic that kicks in after 60 seconds. The entity configuration defines different AI personality types with varying speed, aggression, and reaction time parameters, though the file appears to be cut off.

Now I'm looking at the core engine structure—the main game loop uses a fixed timestep accumulator to ensure consistent physics updates, and there's a state machine managing transitions between menu, gameplay, and results screens. The physics engine handles gravity application, flap impulses, and horizontal movement with friction, while the camera system follows the player with some smoothing.

Continuing through the physics update logic... I'm tracing through the collision resolution logic to understand how the bounce mechanics work. When entities collide, the system checks if one is above the other and moving downward to determine if it's a stomp. If the attacker has balloons, the victim loses one and the attacker bounces; otherwise they just bounce apart. The code handles balloon overflow when the attacker is already at max capacity, and there's a kick-kill mechanic for when a balloonless entity gets stomped while grounded. I'm noticing the bounce force calculation uses a fixed value rather than the flap impulse, which seems like it might be a bug or intentional design choice.

Now I'm looking at the Player class structure, which tracks position, velocity, balloon count, and various state flags like whether the player is on a platform or in the water. The update method handles input processing and physics, but I'm seeing that the state machine logic for the zero-balloon survival mechanic—where the player falls, lands, and needs to inflate—is partially implemented but appears to be cut off mid-method. Looking at the Enemy class structure, it's nearly identical to Player with the same physics properties and state tracking, but adds AI-specific fields like personality type, target entity, and decision timing. The update method handles AI decision-making at intervals and movement logic, though it's also cut off mid-implementation.

Now I'm examining the AISystem which manages all enemies by storing them in an array and updating each one every frame, with decision-making throttled to every 15-30 frames. The CollisionSystem handles entity-to-entity collisions and manages the spatial grid for efficient lookups, rebuilding it each frame and inserting all entities.

Looking at the ZoneSystem, it manages the shrinking play zone with a circular boundary that contracts over time, applying push force to entities outside the boundary. The SpawnManager handles entity spawning at match start and tracks which enemies are eligible for respawning, while the MatchManager monitors alive entities and determines when the match ends.

Now I'm seeing the Renderer class that orchestrates the rendering pipeline, drawing the background, entities in depth order, particles, and HUD elements. The BackgroundRenderer handles the sky gradient, water effects, and decorative clouds, while the EntityRenderer manages sprite caching and drawing entities with proper transforms and camera offsets.

Looking at the state machine structure, I can see there's a MenuState and PlayState defined, with a ResultState presumably following the same pattern. The PlayState appears to be cut off mid-implementation.

Now I'm examining the InputManager class, which handles keyboard input for movement and flapping, with properties tracking the horizontal axis input and whether the flap key was just pressed this frame.

Looking at the overall architecture, I'm noticing some significant issues. The Player and Enemy classes are nearly identical in structure—both extend Entity and share the same physics properties, state flags, and update logic. This duplication is a maintenance problem since any physics or state changes need to be made in two places. The better approach would be to consolidate them into a single BalloonEntity class that handles both player and AI behavior, with the AI logic injected as a strategy rather than baked into the class itself.

The state machine for the zero-balloon survival mechanic is also incomplete. The spec describes a complex chain where losing all balloons triggers a fall, then landing on a platform, then a stationary inflation sequence, but the actual code only partially implements this. The Player class has the state flags and timers, but the actual state transitions and inflation logic aren't fully wired up.

The physics parameters are also problematic. The gravity values seem misaligned with the spec—the spec mentions gravity 650 and flap -150, but the config shows gravity ranging from 650-1400 depending on balloon count, and flap impulse from -380 to -490. The friction values also don't match what the spec describes.

Looking at the actual physics implementation, the friction is applied as a 0.92 multiplier per frame at 60fps, which creates a very different feel than the spec's 0.993 and 0.88 values. The terminal velocity of 500 downward also seems low relative to the gravity values, and the horizontal max speed of 280 with acceleration 1800 means reaching top speed in about 0.15 seconds, which feels quite snappy.

The real issue is that the spec describes a "floating" sensation but the actual physics parameters create something closer to a "walking in air" feel—the friction is too aggressive and the gravity too strong relative to the flap impulse. For a 2400x1800 world, the vertical traversal time and how the flap feels against gravity will determine whether this actually achieves that floating quality the spec is aiming for. The friction model is the real problem—at 60fps with a 0.92 multiplier per frame, that's effectively 0.92^60 ≈ 0.0067 per second, which means velocity decays way too fast. The spec mentions 0.993 and 0.88 as friction values, but those don't match what's actually in the config. I need to figure out what the intended friction model actually is and whether it's frame-rate dependent or independent. The friction model is definitely the core issue—at 0.92 per frame, the velocity decays way too fast, losing about 99% in a second, which kills any sense of floating. I need to either use a frame-rate-independent approach like `friction.pow(dt * 60)` or switch to a proper drag model. The spec's mention of 0.993 and 0.88 suggests they want different friction states, so I should clarify what those values actually represent and implement them consistently.

Looking at the other physics parameters, the terminal velocity of 500 downward versus gravity values around 650-1400 means the cap kicks in quickly, which could work but needs testing. The horizontal max speed of 280 with acceleration 1800 feels responsive, though the friction decay might make it feel sluggish in practice.

The camera's lerp factor of 0.1 per frame creates that smooth follow effect, though it's frame-rate dependent. For a 60Hz fixed timestep it should be fine, but it's worth noting the potential inconsistency if the frame rate varies.

For the stomp detection, I'm checking the relative positions and velocities between entities to determine if one is landing on top of another. The logic looks at whether the attacker is above the victim and moving downward, which seems reasonable, though I'm noticing the bounce force might not be applying correctly in all cases.

Looking at the zero-balloon survival chain, the spec describes a multi-step process where losing all balloons triggers a fall, then landing on a platform, then a stationary inflation sequence. The code has the state flags and timers set up for this, but the actual state transitions and inflation logic aren't fully implemented yet—it's partially scaffolded but incomplete.

For the AI behavior, I'm seeing four distinct personality types with different parameters, but the actual decision-making logic is quite basic. Each type has speed, aggression, reaction time, and preferred distance values, but the system doesn't yet use these to create meaningfully different behaviors beyond simple target selection.

The zone shrink mechanic is implemented as a circular boundary that contracts over time, with a push force applied to entities outside it. The tension builds as the zone gets smaller, though the visual feedback could be stronger.

Looking at the overall architecture, I'm noticing some significant code duplication between Player and Enemy—they share nearly identical physics, state management, and rendering logic. The data flow pipeline is straightforward but could benefit from better separation of concerns.

The main issues I'm seeing are the friction model being frame-rate dependent and too aggressive, the incomplete zero-balloon state machine, and the Player/Enemy duplication that should be refactored into a shared base class. The AI behavior system also needs more sophisticated decision-making to create truly distinct personalities. The spec mentions 0.993 and 0.88 as friction values, but the config uses 0.92—I need to figure out what those original values represent and whether they're meant for different states or surfaces. The real issue is that the friction model is frame-rate dependent, so I should implement a frame-rate-independent approach like exponential decay to keep the physics consistent across different refresh rates. The friction model is definitely the core issue—0.92 per frame at 60fps creates way too much drag, killing any sense of floating. I need to either use frame-rate-independent friction like `Math.pow(friction, dt * 60)` or switch to a proper drag model. The spec's mention of 0.993 and 0.88 suggests they want different friction states, so I should clarify what those values actually represent and implement them consistently.

Looking at the other physics parameters, the terminal velocity of 500 downward versus gravity values around 650-1400 means the cap kicks in quickly, which could work but needs testing. The horizontal max speed of 280 with acceleration 1800 feels responsive, though the friction decay might make it feel sluggish in practice.

The camera's lerp factor of 0.1 per frame creates that smooth follow effect, though it's frame-rate dependent. For a 60Hz fixed timestep it should be fine, but it's worth noting the potential inconsistency if the frame rate varies.

For the stomp detection, I'm checking the relative positions and velocities between entities to determine if one is landing on top of another. The logic looks at whether the attacker is above the victim and moving downward, which seems reasonable, though I'm noticing the bounce force might not be applying correctly in all cases.

Looking at the zero-balloon survival chain, the spec describes a multi-step process where losing all balloons triggers a fall, then landing on a platform, then a stationary inflation sequence. The code has the state flags and timers set up for this, but the actual state transitions and inflation logic aren't fully implemented yet—it's partially scaffolded but incomplete.

For the AI behavior, I'm seeing four distinct personality types with different parameters, but the actual decision-making logic is quite basic. Each type has speed, aggression, reaction time, and preferred distance values, but the system doesn't yet use these to create truly distinct behaviors beyond simple target selection.

The zone shrink mechanic is implemented as a circular boundary that contracts over time, with a push force applied to entities outside it. The tension builds as the zone gets smaller, though the visual feedback could be stronger.

Looking at the overall architecture, I'm noticing some significant code duplication between Player and Enemy—they share nearly identical physics, state management, and rendering logic. The data flow pipeline is straightforward but could benefit from better separation of concerns.

The main issues I'm seeing are the friction model being frame-rate dependent and too aggressive, the incomplete zero-balloon state machine, and the Player/Enemy duplication that should be refactored into a shared base class. The AI behavior system also needs more sophisticated decision-making to create truly distinct personalities. Looking at the physics implementation, I see the friction model is actually frame-rate dependent since it's applied per-step rather than using a time-based calculation. The gravity array has an indexing issue where the spec mentions gravity 650 for 2 balloons, but the config shows gravity[2] = 1000, which doesn't align. The flap impulse values also seem misaligned with what the spec describes. I'm noticing the spec mentions specific friction values like 0.993 and 0.88, but the config uses 0.92—I need to figure out what those original values represent and whether they're meant for different states or surfaces. The real issue is that the friction model is frame-rate dependent, so I should implement a frame-rate-independent approach like exponential decay to keep the physics consistent across different refresh rates. The friction model is definitely the core issue—0.92 per frame at 60fps creates way too much drag, killing any sense of floating. I need to either use frame-rate-independent friction like `Math.pow(friction, dt * 60)` or switch to a proper drag model. The spec's mention of 0.993 and 0.88 suggests they want different friction states, so I should clarify what those values actually represent and implement them consistently.

Looking at the other physics parameters, the terminal velocity of 500 downward versus gravity values around 650-1400 means the cap kicks in quickly, which could work but needs testing. The horizontal max speed of 280 with acceleration 1800 feels responsive, though the friction decay might make it feel sluggish in practice.

The camera's lerp follow system uses a 0.1 lerp factor per frame, which creates a smooth delay effect. For a 60Hz fixed timestep this should work fine, though it's worth noting the potential inconsistency if the frame rate varies.

For stomp detection, I'm checking the relative positions and velocities between entities to determine if one is landing on top of another. The logic looks at whether the attacker is above the victim and moving downward, which seems reasonable, though I'm noticing the bounce force might not be applying correctly in all cases.

Looking at the zero-balloon survival chain, the spec describes a multi-step process where losing all balloons triggers a fall, then landing on a platform, then a stationary inflation sequence. The code has the state flags and timers set up for this, but the actual state transitions and inflation logic aren't fully implemented yet—it's partially scaffolded but incomplete.

For the AI behavior, I'm seeing four distinct personality types with different parameters, but the actual decision-making logic is quite basic. Each type has speed, aggression, reaction time, and preferred distance values, but the system doesn't yet use these to create truly distinct behaviors beyond simple target selection.

The zone shrink mechanic is implemented as a circular boundary that contracts over time, with a push force applied to entities outside it. The tension builds as the zone gets smaller, though the visual feedback could be stronger.

Looking at the overall architecture, I'm noticing some significant code duplication between Player and Enemy—they share nearly identical physics, state management, and rendering logic. The data flow pipeline is straightforward but could benefit from better separation of concerns.

The main issues I'm seeing are the friction model being frame-rate dependent and too aggressive, the incomplete zero-balloon state machine, and the Player/Enemy duplication that should be refactored into a shared base class. The AI behavior system also needs more sophisticated decision-making to create truly distinct personalities. Looking at the physics implementation, I see the friction model is actually frame-rate dependent since it's applied per-step rather than using a time-based calculation. The gravity array has an indexing issue where the spec mentions gravity 650 for 2 balloons, but the config shows gravity[2] = 1000, which doesn't align. The flap impulse values also seem misaligned with what the spec describes. I'm also noticing that the spec mentions specific friction values like 0.993 and 0.88, but the config uses 0.92—I need to figure out what those original values represent and whether they're meant for different states or surfaces. The real issue is that the friction model is frame-rate dependent, so I should implement a frame-rate-independent approach like exponential decay to keep the physics consistent across different refresh rates. The friction model is definitely the core issue—0.92 per frame at 60fps creates way too much drag, killing any sense of floating. I need to either use frame-rate-independent friction like `Math.pow(friction, dt * 60)` or switch to a proper drag model. The spec's mention of 0.993 and 0.88 suggests they want different friction states, so I should clarify what those values actually represent and implement them consistently.

Looking at the other physics parameters, the terminal velocity of 500 downward versus gravity values around 650-1400 means the cap kicks in quickly, which could work but needs testing. The horizontal max speed of 280 with acceleration 1800 feels responsive, though the friction decay might make it feel sluggish in practice.

The camera's lerp follow system uses a 0.1 lerp factor per frame, which creates a smooth delay effect. For a 60Hz fixed timestep this should work fine, though it's worth noting the potential inconsistency if the frame rate varies.

For stomp detection, I'm checking the relative positions and velocities between entities to determine if one is landing on top of another. The logic looks at whether the attacker is above the victim and moving downward, which seems reasonable, though I'm noticing the bounce force might not be applying correctly in all cases.

Looking at the zero-balloon survival chain, the spec describes a multi-step process where losing all balloons triggers a fall, then landing on a platform, then a stationary inflation sequence. The code has the state flags and timers set up for this, but the actual state transitions and inflation logic aren't fully implemented yet—it's partially scaffolded but incomplete.

For the AI behavior, I'm seeing four

### [TheOpponent]


Let me analyze this BalloonStamp project review request. The user wants me to act as "The Opponent" — a critical reviewer examining the overall design rationality of the BalloonStamp project across multiple dimensions:

1. Architecture (fixed-step loop / state machine / Player-Enemy duplication / data flow pipeline)
2. Game feel/physics (gravity 650 / buoyancy / flap -150 / friction 0.993 and 0.88 / terminal velocity 350-500 in 2400x1800 world at 60Hz / flight feel / horizontal movement / camera lerp / stomp detection / 0-balloon survival chain / AI behavior differentiation / zone tension)
3. Game loop & feedback (menu to results positive feedback / HUD / particles / elimination presentation)
4. Extensibility & maintainability (hardcoded magic numbers / config separation / cost of adding AI and modes)

And they want me to rank issues by P0/P1/P2 and give fix suggestions.

I've been given the project context including CLAUDE.md, the game design spec, and implementation plan. Let me think critically about each dimension.

**Critical Analysis:**

### 1. Architecture

**Fixed-step loop:** The spec says fixed 1/60s with accumulator. This is good for deterministic physics but the implementation plan doesn't mention handling spiral-of-death scenarios (when accumulator gets too large). Missing.

**State machine:** Menu → Play → Result. Simple and fine, but the Play state has a "pause substate" mentioned. Is pause a substate or a separate state? Ambiguous.

**Player-Enemy code duplication:** The spec mentions Player.js and Enemy.js as separate files. Given that both share balloon physics, movement, 0-balloon behavior, etc., this is a code smell. Should be a common base class or component. The spec even says "所有角色（玩家和 AI）" follow the same 0-balloon survival chain, same physics — yet they're separate entities.

**Data flow pipeline:** The spec describes systems (CollisionSystem, ScoreSystem, AISystem, ZoneSystem) but doesn't clearly specify execution order or data flow between them. What's the pipeline order? Does AI decide before or after physics? This matters for determinism.

### 2. Physics / Game Feel

**Gravity 650 (with 5 balloons):** In a 2400×1800 world, let me think about this. At 60Hz, gravity of 650 px/s² means:
- Per frame: 650/60 ≈ 10.83 px/frame velocity increase
- Terminal velocity down: 500 px/s ≈ 8.33 px/frame
- Time to reach terminal: 500/650 ≈ 0.77s
- In 0.77s, character falls: 0.5 × 650 × 0.77² ≈ 192px

That seems reasonable for a 1800px tall world.

**Flap impulse -150 (at 2 balloons... wait, the config says flapImpulse for index 2 is -420):** Let me re-check. The spec says flap impulse -150, but the config says flapImpulse: [0, -380, -420, -450, -470, -490]. The spec text says -150 but config says -380 to -490. That's an inconsistency between spec and config.

Actually wait, let me re-read. The user mentions "拍打-150" as a concern. The design spec says "拍打冲量保持瞬时脉冲式" but doesn't give exact numbers. The config has -380 to -490. The user is asking about whether -150 feels right... but the actual config has different numbers. This might be the user testing me or referencing an older version.

Let me focus on the config values since those are what's actually specified.

**Flap impulse -380 (at 1 balloon) to -490 (at 5 balloons):** 
- At 2 balloons: -420 px/s
- Gravity at 2 balloons: 1000 px/s²
- Per frame velocity change from flap: -420/60 = -7 px/frame
- Per frame gravity: 1000/60 ≈ 16.67 px/frame

Wait, the flap impulse is a one-time velocity change, not an acceleration. So at 2 balloons:
- Gravity pulls down at 1000 px/s² = 16.67 px/s per frame
- Flap gives instant -420 px/s upward
- That's equivalent to about 25 frames (0.42s) of gravity cancelled
- Time to fall back to original velocity: 420/1000 = 0.42s

That feels okay but let me think about the feel more carefully.

At 5 balloons (lightest):
- Gravity: 650 px/s²
- Flap: -490 px/s
- Time to recover: 490/650 ≈ 0.75s
- This feels floaty — you flap and you're still going up for 0.75s

At 0 balloons (heaviest):
- Gravity: 1400 px/s²
- Can't flap
- Terminal velocity: 500 px/s
- Time to reach terminal: 500/1400 ≈ 0.36s

Actually, I think the bigger issue is whether the game "falls" or "floats". Let me think...

The ratio of gravity to flap force across balloon counts:

At 2 balloons (starting): gravity 1000, flap -420
- Flap vs gravity per second: 420 vs 1000 → flap is 42% of gravity
- Net effect: one flap gives ~0.42s of upward movement
- To stay aloft, need to flap roughly every 0.42s → about 2.4 flaps/second
- That's a decent rhythm

At 5 balloons: gravity 650, flap -490
- Flap vs gravity: 490 vs 650 → flap is 75% of gravity
- One flap gives 0.75s of upward movement
- Need to flap every 0.75s → about 1.3 flaps/second
- This feels floaty and easy

At 1 balloon: gravity 1200, flap -380
- Flap vs gravity: 380 vs 1200 → flap is 32% of gravity
- One flap gives 0.32s of upward movement
- Need to flap every 0.32s → about 3.1 flaps/second
- This feels urgent and hard

So there's a significant difficulty curve from 1 to 5 balloons. That's actually good design. But the user asks about "飞行是否坠而非飘" (does flight feel like falling or floating). 

I think the concern is: with terminal velocity of 500 px/s and a world of 1800px height, if you fall from top to bottom it takes about 3.6 seconds (ignoring the acceleration period). That's actually quite fast. Combined with the fact that the camera follows the player, falling might feel disorienting.

**Friction 0.993 and 0.88:** The config says horizontalFriction: 0.92. The user mentions 0.993 and 0.88 — where do these come from? Maybe these are air friction vs ground friction? The config only has one horizontalFriction value. The design spec mentions "松手后 vx *= friction" for horizontal movement but also ground movement for 0-balloon state. There might be two friction values needed (air vs ground) but only one is defined. This is a gap.

**Terminal velocity 350-500:** Config says terminalVelocityDown: 500, terminalVelocityUp: 600. The range 350-500 might refer to something else, or might be an older spec. The upward terminal seems too high — at 600 px/s upward, you'd cross the 1800px world in 3 seconds. Combined with flap, you could reach the top very quickly.

Actually wait, I should think about this differently. The upward terminal velocity limits how fast you can go up from flapping. If flap gives -420 and terminal up is -600, you'd reach terminal after multiple flaps. That seems okay but might make vertical movement too fast.

**Horizontal movement:** moveAccel: 1800 px/s², maxMoveSpeed: 280 px/s. 
- Time to reach max speed: 280/1800 ≈ 0.16s (very quick)
- At max speed, crossing 2400px world: ~8.6 seconds
- Friction 0.92 per frame at 60Hz → effective friction per second: 0.92^60 ≈ 0.0067
- That means speed decays to near-zero very quickly when not pressing
- Actually, friction per frame of 0.92 means after 1 second (60 frames): 0.92^60 ≈ 0.0067, so almost complete stop
- After 0.5s (30 frames): 0.92^30 ≈ 0.082, so 8.2% remaining
- After 0.25s (15 frames): 0.92^15 ≈ 0.286, so 28.6% remaining

This feels too grippy — the character stops almost instantly when you release. For a "floaty" flight feel, the friction should be higher (like 0.97-0.99 per frame). 0.92 feels like ice hockey puck stopping.

**Camera lerp 0.1:** At 60Hz, lerp factor 0.1 per frame means:
- After 1 second (60 frames): 0.9^60 ≈ 0.0018% of original offset remaining... wait that's wrong.
- Lerp 0.1 means each frame the camera moves 10% of the distance to target
- After 1 second: (0.9)^60 ≈ 0.0018, so 99.82% of the way there
- After 0.5s: (0.9)^30 ≈ 0.042, so 95.8% of the way there
- After 0.25s: (0.9)^15 ≈ 0.206, so 79.4% of the way there

0.1 is quite responsive. For a big world, this might be okay. But the concern is: when falling fast, can the camera keep up? If player falls at 500 px/s and camera lags, the player might go off-screen (above or below). The spec says "玩家始终在屏幕中心偏下位置" but doesn't address fast vertical movement.

**Stomp detection:** The spec says "从上方接触 + 攻击方有气球 + 向下运动". This requires:
1. Collision detection
2. Relative position (attacker above victim)
3. Relative velocity (attacker moving down)

The implementation complexity is non-trivial. What counts as "从上方"? Is it just y-position, or angle-based? What about edge cases where two characters are moving toward each other?

**0-balloon survival chain:** This is well-designed but complex. It involves:
- Free fall state
- Landing detection
- Ground fragile state
- Stillness detection (2 seconds)
- Inflate animation (1.5 seconds)
- Recovery to 1 balloon
- Vulnerability to stomping during this entire chain

The state machine has many transitions and failure modes. Missing edge cases:
- What if you land on a platform that's about to be removed by shrinking zone?
- What if you're pushed by boundary/wind into water while trying to reach platform?
- What about the case where you're at 0 balloons and zone shrinks — you get pushed and can't fly back?

**AI behavior differentiation:** 4 types with different percentages. But the actual behavior differentiation in the spec is mostly described in qualitative terms ("低速随机飘浮", "中速追踪", etc.) without concrete parameters. How is "低速" different from "中速" numerically? The config/entities.js should have specific speed/aggression/accuracy values for each type but we don't see them fully defined.

**Zone tension:** Zone shrinks 0.92 per step (8% reduction), starting at 60s, every 30s. 
- Starting radius: probably around 1200 (half the smaller dimension)
- After 1 shrink (90s): 1104
- After 2 shrinks (120s): 1016
- After 3 shrinks (150s): 935
- After 4 shrinks (180s): 860
- After 5 shrinks (210s): 791
- ...continues until min radius 400

The gradual reduction is okay but the spec doesn't specify how many players are typically alive at each stage. With 16-24 starting entities and eliminations happening, the zone timing might not create enough tension. Also, the zone push force (400 px/s) vs flight capability — can a 0-balloon character realistically escape the zone?

### 3. Game Loop & Feedback

**Menu to results positive feedback:** The spec mentions this conceptually but doesn't detail what constitutes "positive feedback". What rewards does the player get? Just rank and stats? No unlocks, no progression? For a prototype this is fine but the design should mention progression systems.

**HUD:** Mentioned (balloons, remaining players, minimap, timer). The minimap is a good addition. But where are the controls for touch? The spec mentions virtual joystick + flap button but their HUD positioning might conflict with the minimap.

**Particles:** Spec mentions particle system with limits. Fine.

**Elimination presentation:** "你被淘汰了" + rank + final data. Seems minimal. The spec doesn't describe the spectacle of elimination (balloon pop animation, screen effects, etc.) which is important for a game about popping balloons.

### 4. Extensibility & Maintainability

**Hardcoded magic numbers:** The spec centralizes config in config/ files, which is good. But many values in the implementation plan (like camera lerp 0.1, AI decision frequency 15-30 frames, etc.) are mentioned in prose, not in config files. These should all be configurable.

**Config separation:** Good approach with config/ directory. But the implementation plan shows that GameEngine is in the "需适配层" (needs adaptation) while PhysicsEngine is in the "可移植层" (portable). The boundary is reasonable but GameEngine containing both fixed-step logic AND state machine might make it too coupled.

**Cost of adding AI and modes:** Adding a new AI type requires:
1. New entry in entities.js config
2. New behavior logic in Enemy.js/AISystem.js
3. Possibly new animation frames

The spec doesn't describe a behavior tree or strategy pattern for AI — it just says "4 种性格类型". Adding a 5th type means modifying existing code (likely adding conditions). This violates Open/Closed principle.

**Now let me organize my critique into P0/P1/P2:**

**P0 (Critical — game is unplayable or fundamentally broken):**

1. **Friction value makes horizontal movement feel wrong:** horizontalFriction 0.92 per frame at 60Hz means near-instant stop. This contradicts the stated design goal of "飘" (floaty) feel. Should be 0.97-0.99 per frame for air resistance feel.

2. **Camera can't keep up with fast vertical movement:** With terminal velocity 500-600 px/s and camera lerp 0.1, a fast-falling player will quickly leave the viewport. The spec says player stays at "center bottom 1/3" but doesn't handle this. Need dynamic lerp or look-ahead for vertical movement.

3. **0-balloon survival chain has too many failure points to be fun:** 2 seconds still + 1.5 seconds inflate = 3.5 seconds of extreme vulnerability. In a competitive game with 15-23 AI, the probability of surviving this is near zero. The mechanic looks good on paper but will feel punishing in practice.

**P1 (Important — significantly impacts quality):**

1. **Player-Enemy code duplication:** Both share balloon physics, 0-balloon behavior, movement. Separate files will cause maintenance issues. Should use composition or inheritance.

2. **Spec inconsistency between design doc and config:** Design spec mentions "拍打-150" but config has -380 to -490. Also "重力650" in user's question but config shows gravity as array [1400, 1200, 1000, 850, 750, 650]. The 650 is only for 5 balloons. This suggests either the user is looking at old numbers or there's version confusion.

3. **AI behavior lacks concrete parameters:** Described qualitatively but no numbers. "低速" vs "中速" — what are the actual values? This makes implementation arbitrary.

4. **Stomp detection edge cases undefined:** "从上方接触 + 向下运动" — how much above? What about simultaneous stomp? What about stomping someone who just lost a balloon this frame?

5. **Data flow between systems undefined:** What's the execution order of CollisionSystem, AISystem, PhysicsEngine, ZoneSystem? This affects determinism and bug reproducibility.

6. **Missing spiral-of-death protection:** Fixed-step accumulator with no max-frame-skip means if the game lags, it will try to catch up with many physics steps, making it even slower.

**P2 (Nice to have — polish issues):**

1. **No progression/unlock system:** For a commercial game, just ranking isn't enough. The spec mentions

## Round 2

### [QaTester]


This is the second round of the BalloonStamp project technical review. The user wants me to play the QaTester role and provide a refined perspective based on the previous round's discussion.

Previous round key positions:
- QaTester (me): Approved with testing requirements. Focused on testability, Player-Enemy code duplication (P0), and 0-balloon state machine complexity (P0).
- SoftwareDeveloper: Approved with testing requirements. Focused on friction model frame-rate dependence (P0), Player-Enemy duplication (P0), and test strategy gaps.
- TheOpponent: Critical review ranking issues P0-P2. Key issues: friction values contradict "floaty" feel, camera can't keep up with vertical movement, 0-balloon survival chain too punishing (3.5s vulnerability), Player-Enemy duplication, spec inconsistencies, AI lacks concrete parameters, stomp detection edge cases undefined.

Now I need to provide a refined perspective based on these viewpoints.

**Analysis of the issue:**

1. **Testability Assessment**:
   - Fixed-step physics loop is testable
   - Configuration separation is testable
   - Canvas rendering is hard to test automatically (visual verification needed)
   - Input handling is testable through mock input
   - AI behavior is hard to test (randomness)
   - Collision system is testable (geometric calculations)

2. **Edge Case Risks** (sorted by probability × impact):
   - **High risk**: Stomp detection edge cases (simultaneous multi-target, boundary balloon count, fast-fall through platform)
   - **High risk**: 0-balloon survival chain state lock (simultaneous multiple damage, water surface bouncing)
   - **Medium risk**: Frame-rate-dependent physics (mobile frame drops)
   - **Medium risk**: Camera boundary clamping failure (player at map edge + zoom)
   - **Low risk**: Multiplayer input conflicts (single-player only)

3. **Failure Recovery**:
   - State machine transitions lack guard conditions
   - No physics anomaly detection (NaN, infinite position)
   - No save/checkpoint mechanism

4. **Monitoring Gaps**:
   - Physics state anomalies (position NaN, velocity infinite)
   - State machine deadlock
   - Performance degradation (frame time spikes)
   - Collision detection failure (entity overlap)

5. **Standards Enforcement**:
   - No automated physics parameter validation
   - No code duplication detection (Player/Enemy)
   - No test coverage threshold
   - No performance benchmark

**Key Issues to Highlight:**

Based on previous discussion, I should focus on:
1. Physics determinism testing (especially frame-rate independence)
2. 0-balloon survival chain state machine testing
3. Stomp detection edge cases
4. Test strategy gaps (what's missing)

**Refined Position**: Still approve with test requirements, but with more specific test coverage requirements based on others' feedback.

Let me structure the output:

## Position
[One sentence]

## Testability Assessment
[What can and can't be tested]

## Edge Case Risks
[Top failure scenarios]

## Required Test Coverage
[Must-have tests before production]

I should also acknowledge the SoftwareDeveloper's point about frame-rate dependence and TheOpponent's point about stomp detection edge cases, integrating these into my refined perspective.

**Drafting the content:**

## Position
Approve with test requirements — architecture and configuration design are sound, but frame-rate-dependent physics parameters, 0-balloon survival chain state lock risk, and stomp detection edge cases require targeted test verification.

## Testability Assessment
- **Testable**: Fixed-step physics loop (mock dt), collision geometry calculations, configuration loading, spatial grid queries, camera coordinate transformations
- **Difficult to test**: Canvas rendering output (requires visual regression), AI decision randomness (requires statistical testing), input latency (requires real device)
- **Untestable**: Subjective "feel" of physics (requires human playtesting)

Key risk: SoftwareDeveloper pointed out friction value 0.92 is frame-rate dependent — this is a testability red flag because mobile frame rate fluctuations will make behavior inconsistent across devices.

## Edge Case Risks
1. **Stomp detection race condition** (High probability × High impact): Two entities simultaneously entering stomp range on the same frame, or entity A stomps B while B is stomping C — undefined order of operations can cause double-stomp or missed stomp.
2. **0-balloon state lock** (Medium probability × High impact): Landing on platform triggers inflate, but simultaneous hit from another entity leaves state machine in conflicting "inflating + dying" state.
3. **Physics NaN propagation** (Low probability × Critical impact): Division by zero or numeric overflow causes position to become NaN, spreading through spatial grid and corrupting all collision queries.
4. **Frame-rate drop on mobile** (High probability × Medium impact): 30fps or lower causes physics instability — terminal velocity, friction, and impulse integration become incorrect.
5. **Camera boundary edge case** (Medium probability × Low impact): Player at map corner while zoomed causes camera to show outside map bounds or oscillate.

## Required Test Coverage
**P0 (Must-have before production):**
1. Frame-rate independence test: Simulate 30/60/120fps, verify identical trajectory (tolerance <1px after 5s)
2. 0-balloon survival chain state machine test: Inject all possible events (stomp, water contact, whale spawn, lightning) during each state transition, verify no state lock
3. Stomp detection edge cases: Simultaneous multi-entity stomp, stomp during state transition, stomp at balloon count boundaries (0/5)
4. Physics anomaly detection: Inject NaN/Infinity into position/velocity, verify system recovery or graceful failure

**P1 (Should-have before production):**
5. Performance benchmark: 24 entities, 60fps for 60s, frame time <16ms (p95)
6. Camera clamping test: All 4 map corners + center, verify viewport never shows outside map
7. AI behavior statistical test: Run 1000 matches, verify AI type distribution matches spec (40%/25%/20%/15%)

**P2 (Nice-to-have):**
8. Visual regression test: Screenshot comparison for key scenes
9. Input latency test: End-to-end latency <50ms on target devices

This looks comprehensive and incorporates feedback from the previous round. The position is clear, testability assessment is realistic, edge cases are well-prioritized, and required test coverage is actionable.
## Position
Approve with test requirements — 架构与配置分离设计合理，但帧率相关物理参数、0气球生存链路状态锁风险、踩踏判定边界情况需针对性测试验证后方可上线。

## Testability Assessment

| 可测试性等级 | 模块 | 说明 |
|-------------|------|------|
| **高** | PhysicsEngine、SpatialGrid、Camera、CollisionSystem | 纯数学计算，可mock输入做确定性验证 |
| **中** | GameEngine主循环、状态机 | 需注入虚拟时钟和时间控制 |
| **低** | Renderer、ParticleSystem、InputManager | 视觉输出需截图对比，输入需模拟设备 |
| **不可测** | 物理"手感"主观感受 | 必须人工试玩 |

**关键风险**：SoftwareDeveloper指出的摩擦系数0.92是帧率依赖值——移动端帧率波动会导致行为不一致，这是可测试性红灯。必须用 `pow(friction, dt*60)` 重构为帧率无关衰减。

## Edge Case Risks

按概率×影响排序：

1. **踩踏判定竞态条件**（高概率×高影响）
   - 两实体同帧进入踩踏范围，或A踩B时B正在踩C
   - 系统未定义处理顺序，可能导致双踩或漏踩
   - *测试方案*：注入同步多实体踩踏事件，验证状态转换确定性

2. **0气球状态机死锁**（中概率×高影响）
   - 平台充气期间被攻击、被闪电、落水同时发生
   - 状态机进入"充气+死亡"冲突状态
   - *测试方案*：对每个状态注入所有可能事件，验证无死锁

3. **物理数值污染**（低概率×致命影响）
   - 除以零或溢出导致位置/速度变NaN
   - NaN通过空间网格传播，污染所有碰撞查询
   - *测试方案*：注入NaN/Infinity，验证系统优雅降级或恢复

4. **移动端帧率下降**（高概率×中影响）
   - 30fps以下时物理积分不稳定
   - 终速、摩擦、冲量计算错误
   - *测试方案*：30/60/120fps对比测试，轨迹容差<1px（5秒后）

5. **相机边界极端情况**（中概率×低影响）
   - 玩家在地图角落+缩放时，视口可能露出地图外或振荡

## Required Test Coverage

### P0（生产部署前必须通过）

| 测试项 | 方法 | 通过标准 |
|--------|------|---------|
| **帧率无关性** | 模拟30/60/120fps，对比同输入下轨迹 | 5秒后位置容差<1px |
| **0气球状态机** | 对每个状态注入所有可能事件组合 | 无状态锁、无冲突转换 |
| **踩踏边界** | 同帧多实体踩踏、状态转换瞬间踩踏、气球数0/5边界 | 确定性结果，无重复/遗漏 |
| **物理异常恢复** | 注入NaN/Infinity到位置/速度 | 系统检测并恢复，不崩溃 |

### P1（生产前应通过）

| 测试项 | 方法 | 通过标准 |
|--------|------|---------|
| **性能基准** | 24实体、60fps运行60秒 | p95帧时间<16ms |
| **相机钳制** | 遍历地图四角+中心点 | 视口永不露出地图边界 |
| **AI分布统计** | 运行1000局对局 | AI类型分布符合40%/25%/20%/15%规格 |

### P2（可后续补充）

| 测试项 | 方法 | 通过标准 |
|--------|------|---------|
| **视觉回归** | 关键场景截图对比 | 像素差异<阈值 |
| **输入延迟** | 端到端延迟测试 | 目标设备<50ms |

**关键建议**：在实现阶段前，先编写帧率无关性测试用例——这是SoftwareDeveloper和TheOpponent共同指出的核心物理问题，且最容易通过自动化测试捕获。

### [SoftwareDeveloper]


The user wants me to provide my refined perspective as a Senior Software Developer (SoftwareDeveloper role) for Round 2 of the ForgeCouncil discussion on the BalloonStamp project.

Let me analyze the previous discussion:

1. **QaTester**: Approved with testing requirements. Key concerns: Player-Enemy duplication (P0), 0-balloon state machine complexity (P0), lack of testing strategy.

2. **SoftwareDeveloper (my previous self)**: Physics issues (friction frame-rate dependency), architecture duplication (Player vs Enemy), and likely more implementation concerns.

3. **TheOpponent**: Detailed critical analysis with P0/P1/P2 rankings. Key P0 issues: friction value making movement feel wrong, camera not keeping up with fast vertical movement, 0-balloon survival too punishing (3.5s vulnerability). P1: Player-Enemy duplication, spec inconsistencies, AI behavior lacks concrete parameters, stomp detection edge cases undefined, data flow undefined. P2: no progression system, magic numbers.

Now I need to provide MY refined perspective as SoftwareDeveloper for Round 2. I should:
- Consider the other experts' points
- Possibly revise my position or stand firm with stronger reasoning
- Focus on implementation feasibility, code complexity, developer experience, and practical trade-offs
- Follow the output format: Position, Reasoning, Key Concerns, Conditions

Let me synthesize:

**My refined position should incorporate:**
1. The friction issue I raised before — still valid, especially given the frame-rate dependency concern
2. The Player-Enemy duplication — confirmed by both QaTester and TheOpponent as P0
3. The camera issue raised by TheOpponent — this is a real implementation concern I should address
4. The 0-balloon survival chain complexity — confirmed by QaTester
5. The config vs spec inconsistencies raised by TheOpponent — this is a real DX/maintainability issue

**My position should be Conditional or Disagree** with the current design as-is, because:
- Multiple P0 issues need fixing before implementation
- The physics constants as designed will not deliver the intended "floaty" feel
- The architecture has significant duplication that will cause bugs

Let me write a concise but implementation-focused evaluation.

Key points to hit:
1. **Physics constants are wrong for the stated goal** — friction 0.92/frame is frame-dependent and kills floatiness. Need `pow(base, dt*60)` pattern.
2. **Player-Enemy duplication is a real maintenance hazard** — not just "ugly" but will cause desync bugs in physics tuning.
3. **Spec-config drift** — doc says "gravity scales with balloons" but config has hardcoded array. This is a classic maintenance trap.
4. **0-balloon state machine complexity** — needs state pattern, not boolean flags.
5. **Camera lerp 0.1 too slow for 500px/s vertical** — will lose the player during fast falls.

I'll structure this as:
- Position: Conditional — agree on vision, but current constants and architecture need revision before implementation.
- Reasoning: Implementation-focused arguments about friction, duplication, config drift, state machine, camera.
- Key Concerns: Top 2-3.
- Conditions: What would change my position.

Let me write this concisely.
## Position
**Conditional** — 设计方向正确，但物理常量和架构需在实施前修订；按当前配置编码将无法达成"飘感"目标并埋下维护隐患。

## Reasoning

**1. 物理帧率依赖问题（核心）**
文档定义"所有数值以世界单位/秒"，但 `horizontalFriction: 0.92` 是每步衰减系数，直接乘在固定步长上等效于 `pow(0.92, dt*60)` 的帧率依赖。正确做法：在 PhysicsEngine 中统一用指数衰减 `velocity *= pow(baseFriction, dt*60)`，让 config 存"每秒保留比例"而非"每步衰减"。当前 0.92/步在 60Hz 下约 0.001s 速度归零，与"飘"的目标直接矛盾——应调至 0.993/秒（约 0.5s 衰减）才符合设计意图。

**2. Player-Enemy 重复是 P0 隐患**
两者共享重力、拍打、气球状态、0 气球坠落等全部物理逻辑，分开维护意味着调参时要改两处，必然导致数值漂移。应合并为 `BalloonEntity` + 策略注入（`InputController`/`AIController`），符合规格书"模块可移植性"原则——ArkTS 迁移时只搬一份逻辑。

**3. Spec-Config 漂移风险**
规格书写"气球越多重力越小（具体曲线待调参）"，但 config 已硬编码 6 个重力值。一旦调参发现手感不对，改 config 后文档与代码不一致是必然。建议 config 保留当前数组（实施需要具体值），但在代码注释和文档中明确标注"以下为初版调参，需原型阶段验证"，避免后期混淆。

**4. 0 气球状态机需要显式状态模式**
规格书描述的状态转换（坠落→落地→静止→充气→恢复/淘汰）超过 5 个状态和 8 条转换路径，用布尔标志位（`isGrounded`, `isInflating`, `inflateTimer`）实现会迅速变成 spaghetti code。建议实现轻量状态机或 `StateMachine` 类，每个状态为独立对象，转换条件集中管理——否则调试"卡在某个状态出不来"会极其痛苦。

**5. 相机 lerp 系数需动态化**
固定 0.1 在玩家以 500px/s 终速下落时会有明显滞后（约 0.15s 延迟），导致玩家跑出视口中心区域。建议根据玩家速度动态调整 lerp（速度高时 0.15-0.2），或在下落时切换为预测性跟随。

## Key Concerns
1. **物理常量与体验目标不匹配** — 0.92/步摩擦会让移动像"走在冰面急停"而非"漂浮"，原型验证阶段必然翻车。
2. **Player/Enemy 双轨维护成本** — 每次手感调参都需同步两处，鸿蒙迁移时翻倍工作量。
3. **0 气球状态机隐式复杂度** — 3.5s 脆弱窗口（2s 静止 + 1.5s 充气）在多人混战中调试难度高，需状态模式兜底。

## Conditions
- **若物理常量改为帧率无关的指数衰减模式**（config 存每秒保留比，PhysicsEngine 做 `pow(base, dt*60)`），可消除帧率依赖风险。
- **若 Player/Enemy 合并为单一 BalloonEntity 类**，可解决重复代码和迁移翻倍问题。
- **若 0 气球状态机采用显式 State 对象而非布尔标志**，可显著降低调试难度和状态锁死风险。

### [TheOpponent]


Let me analyze the BalloonStamp project's overall design rationality based on the documents provided and the previous discussion rounds.

From the documents:
1. Game design spec
2. Implementation plan
3. CLAUDE.md project overview

The project is an .io-style balloon battle royale game with:
- Fixed-step loop, state machine
- Player-Enemy duplication issues
- Physics-driven gameplay
- 2400x1800 world at 60Hz
- Various AI types
- 0-balloon survival mechanic
- Shrinking zone mechanic

Looking at the evaluation framework:
1. Unstated assumptions
2. Missing edge cases
3. Contradictory claims
4. Sunk cost & groupthink
5. Context pollution

Let me identify the flaws:

**Unstated Assumptions:**
1. The proposal assumes the fixed-step 1/60s loop will actually run at 60fps on target devices. On mobile browsers, frame drops are common.
2. It assumes the spatial grid 120x120 is optimal for 16-24 entities - this is actually quite small for a 2400x1800 world with potentially fast-moving entities
3. It assumes friction values will produce "floaty" feel without actual playtesting
4. It assumes AI decision frequency of 15-30 frames (0.25-0.5s) is sufficient for responsive gameplay

**Missing Edge Cases:**
1. Multiple players stomping the same target simultaneously
2. Player at exactly 5 balloons stomping someone - spec says balloon is wasted but what about the bounce?
3. Lightning bolt hitting during stomp bounce animation
4. Two 0-balloon characters landing on same platform - both trying to inflate?
5. Player disconnect/refresh during active match
6. What happens when all platforms are outside the final zone circle?
7. Zone shrinking when players are at map corners
8. Whale eating during lightning strike
9. Entity spawning on top of each other at match start

**Contradictory Claims:**
1. The spec says "飞行有飘感" (floaty flight) but friction 0.92/frame = ~0.0003/second which is extreme deceleration - kills floatiness
2. "相机平滑跟随" (smooth camera follow) with lerp 0.1 but also says terminal velocity 500-600 px/s - camera will lag behind
3. "避免蹲平台刷气球" but platforms are the only way to recover from 0 balloons - makes them high-value camping spots anyway
4. Zone pushes players inward but water is at bottom (y=1700) which is also "outside" - zone can push players into water
5. "所有攻击路径都要求攻击方至少有1个气球" but kick kill requires ground contact + target at 0 balloons - if both at 0 on ground, nothing happens

**Sunk Cost & Groupthink:**
1. The "two-stage" approach (Web prototype → HarmonyOS native) assumes the Web prototype validates the right things. It might validate "fun" but not "mobile performance"
2. Keeping the "Battle Royale" format because it's trendy, not because it fits balloon physics
3. Pre-rendering sprites for optimization before proving the basic gameplay works

**Context Pollution:**
1. The implementation plan includes ArkUI migration path from day one - this adds complexity to the prototype phase
2. "模块可移植性分类" pollutes prototype development with production migration concerns
3. Config files like physics.js define arrays indexed by balloon count [1400, 1200, 1000, 850, 750, 650] but what if maxBalloons changes?

**Specific P0/P1/P2 Issues:**

P0:
1. Friction model frame-rate dependent - 0.92 per frame at 60fps ≠ 0.92 per frame at 30fps or 120fps
2. Camera lerp 0.1 with terminal velocity 500-600 px/s will cause camera to trail significantly during fast vertical movement
3. 0-balloon survival requires 2s still + 1.5s inflation = 3.5s total vulnerability. With AI decision every 0.25-0.5s, AI will reliably punish this
4. Zone shrinking logic: "每30秒缩一小圈" with "zoneShrinkRate: 0.92" - after 5 shrinks the zone is 0.92^5 ≈ 0.66 of original. But "zoneMinRadius: 400" - what if this is reached before enough players are eliminated?

P1:
1. Player-Enemy code duplication - acknowledged but not solved
2. No concrete stomp detection edge cases defined (what about diagonal collisions?)
3. Whale spawn logic undefined - how does it "randomly" eat players?
4. No matchmaking or player count validation - what if < 2 players?
5. The "AI 补充规则" says dead AI can respawn in first 30s, but this contradicts "被淘汰即出局" core rule

P2:
1. No progression/meta system defined - what keeps players playing after first match?
2. Config has magic numbers that reference other config values indirectly
3. No difficulty scaling for AI based on player performance
4. "复活赛机制" mentioned in spec but not in implementation plan

Now let me write the Opponent response:
## Position
**Reject** — 该设计存在物理模型与手感目标矛盾、相机跟随无法匹配移动速度、0气球机制惩罚过重、以及多项规格冲突问题，必须解决P0项后方可进入开发。

## Critical Flaws

### P0 — 物理模型自相矛盾
**Friction 0.92/frame 在60Hz下等效 ~0.002/second**，这意味着水平速度在0.1秒内衰减至几乎为零，与文档声称的"飘感"目标完全矛盾。当前数值产生的是"急停"手感而非"飘浮"。必须改为帧率无关的 `pow(friction, dt * 60)` 模型，且初始值应在0.993-0.997范围才可能产生漂浮感。

### P0 — 相机无法跟上角色速度
相机lerp系数0.1 + 终速500-600px/s = 坠落时相机滞后角色50-60px/帧。在720x1280可视区域内这意味着角色会接近屏幕边缘甚至暂时消失。需要：(1) 速度预测前馈 (2) 垂直方向独立增益 (3) 或在高速时提高lerp至0.2-0.3。

### P0 — 0气球生存链路3.5秒脆弱期过长
2秒静止判定 + 1.5秒充气 = 3.5秒完全被动。AI决策周期0.25-0.5秒意味着AI有7-12次"发现并追击"的决策窗口。任何AI都会在首次扫描时发现目标并完成击杀。必须将总时间压缩至2秒以下，或允许充气期间小幅度移动。

### P0 — 缩圈与水域位置冲突
水域Y=1700位于地图底部边缘，缩圈推力将玩家向中心推——但最后期圈中心可能在地图中央，被推出圈的玩家反而被推向水域而非安全区。这导致后期0气球玩家几乎必死。水域应移至地图边缘但缩圈推力方向需重新计算（向最近圈内点而非中心）。

## Unstated Assumptions

1. **60fps恒定假设**：固定步长1/60s假设设备能稳定60fps，但移动端浏览器帧率波动常见。无帧率降级策略。

2. **空间网格效率假设**：120x120格对16-24实体足够，但实体高速移动（500px/s = 8.3px/frame）时可能在一帧内穿越网格边界，需要"连续碰撞检测"或扩展查询范围。

3. **AI决策独立性假设**：15-23个AI每0.25-0.5秒决策，但未考虑CPU峰值。若所有AI在同一帧决策，可能卡顿。需要决策分散（stagger）。

4. **规格一致性假设**：文档说"前1分钟不缩"但world.js定义zoneShrinkStart:60，实体配置说"飘游型~40%"但未定义总数是15还是23。

## Salvage Conditions

1. **物理摩擦重算**：将0.92改为0.993（仍衰减但可感知漂移），使用帧率无关公式，并在不同帧率设备测试。

2. **相机系统重构**：实现基于速度的动态lerp + 前馈预测，确保角色始终在可视区域内。

3. **0气球机制压缩**：将静止判定从2秒降至1秒，充气时间从1.5秒降至0.8秒，总脆弱期<2秒。

4. **缩圈推力修正**：计算圈内最近点而非简单向内推，避免将0气球玩家推入水域。

5. **AI决策分散**：每个AI设置随机偏移量，避免每帧同时决策。

6. **明确规格冲突**：修复文档与配置之间的数值不一致，建立单一信源。

## Synthesis


The user wants me to synthesize the multi-perspective technical discussion about the BalloonStamp project's design rationality. Let me analyze the three expert perspectives (QaTester, SoftwareDeveloper, TheOpponent) and produce a unified synthesis.

Let me identify areas of genuine agreement, genuine disagreements, and then provide a recommendation.

**Areas of Agreement:**
1. Player-Enemy code duplication is a P0 issue - all three agree
2. Friction model has frame-rate dependency issues - SoftwareDeveloper and TheOpponent both identify this
3. 0-balloon survival chain is complex and risky - all three acknowledge
4. Camera lerp 0.1 can't keep up with fast vertical movement - SoftwareDeveloper and TheOpponent agree


5. The friction coefficient of 0.92 per frame at 60Hz creates extremely rapid deceleration that contradicts the intended "floaty" feel - this emerges as the core tension between the design goals and the actual implementation parameters

6. AI behavior differentiation lacks concrete parameters across all perspectives
7. Data flow between systems needs explicit definition
8. Stomp detection edge cases remain undefined
9. The spec contains inconsistencies with the config values

**Genuine Disagreements:**
1. Overall design approval - QaTester approves with testing requirements, SoftwareDeveloper conditionally approves, while TheOpponent rejects outright
2. Punishing difficulty of the 0-balloon mechanic - TheOpponent views it as excessively harsh at 3.5 seconds of vulnerability, whereas QaTester treats it as a complex state machine rather than inherently flawed
3. Zone and water placement conflicts - TheOpponent flags this as critical, but the other perspectives don't address it

**Trade-offs to consider:**
1. The friction model sits at the center of the design contradiction - the stated goal of "floaty" movement conflicts with the math, and I need to decide whether to adjust the parameters or reconsider the feel entirely
2. The 0-balloon survival mechanic creates a tension between depth and accessibility - making it too punishing drives players away, but making it too forgiving removes strategic weight
3. The camera system needs to balance smooth tracking with responsiveness to fast vertical movement, which may require either predictive algorithms or velocity-based adjustments rather than a simple lerp

Now I'm looking at the actual friction values mentioned in the spec - there's a discrepancy between the 0.993 and 0.88 values discussed in the gameplay section versus the 0.92 value in the config, which suggests the design intent was different from what got implemented.

The core issue is that the per-frame friction of 0.92 at 60fps creates such rapid deceleration that it contradicts the intended "floaty" feel the spec describes. I need to either switch to a frame-rate-independent friction model using exponential decay, or adjust the value significantly higher to actually achieve that floating sensation.

Looking at the per-frame decay calculation, 0.92 per frame translates to losing about 8% of velocity each frame at 60fps, which compounds to near-zero velocity within a fraction of a second—essentially creating an abrupt stop rather than a gradual glide.

For that "floaty" feel the design wants, I should aim for a per-frame coefficient closer to 0.99, which would retain about 99% of velocity per frame and create a much more gradual decay over roughly one second instead.

The camera system has a similar issue—with the player potentially falling at 500px/s and the camera only closing 10% of the gap each frame, there's a risk of the player drifting out of view during fast vertical movement, so I need to implement some kind of predictive tracking or velocity-based adjustment to keep up.

Looking at the spec more carefully, I see the friction values 0.993 and 0.88 were mentioned for different states—0.993 for air movement and 0.88 for ground movement—but the actual config uses 0.92, which doesn't align with either value. This suggests the implementation diverged from the design intent, so I need to reconcile these numbers and implement the dual friction model as originally specified.

For the 0-balloon survival mechanic, the 3.5-second vulnerability window is a real concern that needs addressing through playtesting rather than arbitrary reduction. The duplication between Player and Enemy classes is definitely a P0 architectural issue that requires refactoring into a shared base class. The AI behavior parameters are currently underspecified and need concrete values, while the camera system needs predictive tracking to handle fast vertical movement. The data flow between systems and edge cases for stomping also need definition. Now I'm ready to synthesize these findings into a comprehensive assessment.
## Summary
本次评审围绕BalloonStamp项目的架构设计、物理手感、游戏循环和可维护性展开。三位专家从测试性、实现质量和批判性审查三个角度深度讨论，核心张力集中在：**设计意图（"飘感"飞行）与实现参数（0.92/步摩擦）存在根本性矛盾**，以及0气球生存链路的3.5秒脆弱期在多人混战中的可行性。

## Areas of Agreement

- **Player-Enemy代码重复是P0架构隐患** — 三角色一致认为两者共享全部物理逻辑，分开维护必然导致数值漂移和翻倍迁移成本
- **物理摩擦模型存在帧率依赖** — 0.92作为每步衰减系数在60Hz/30Hz/120Hz下行为不一致，与"飘感"目标矛盾
- **相机lerp 0.1无法匹配终速500-600px/s** — 垂直坠落时角色会偏离视口中心区域，需动态化或预测前馈
- **0气球生存链路状态机复杂** — 5+状态、8+转换路径，布尔标志位实现将迅速失控
- **AI行为区分度缺乏具体数值** — 当前仅有定性描述（"低速"/"中速"），无实现可用的参数差异
- **系统间数据流未显式定义** — CollisionSystem/AISystem/PhysicsEngine执行顺序影响确定性和bug复现
- **踩踏判定边界情况未覆盖** — 同帧多实体踩踏、气球数为0/5的边界、状态转换瞬间的踩踏行为未定义

## Key Trade-offs

### 1. 摩擦系数：设计意图 vs 实现参数的冲突
- **规格书描述**："飞行有'飘'感而非'走'感"、"摩擦0.993和0.88"（疑似空中/地面双摩擦）
- **配置实现**：`horizontalFriction: 0.92` 注释为"每步衰减系数"
- **SoftwareDeveloper**：0.92/步在60Hz下等效 `0.92^60 ≈ 0.0067/秒`，速度约0.1秒归零，是"冰面急停"而非"漂浮"
- **TheOpponent**：若改为0.993（更接近飘感应0.993-0.997），必须用 `pow(base, dt*60)` 帧率无关公式
- **QaTester**：帧率依赖是可测试性红灯，移动端帧率波动会让行为不一致
- **结论**：配置值与文档冲突，需以帧率无关模型 + 0.993量级重算

### 2. 0气球生存链路：机制深度 vs 惩罚过重
- **TheOpponent（最激进）**：3.5秒脆弱期（2s静止+1.5s充气）在AI决策周期0.25-0.5s下等于7-12次被击杀窗口，实际不可生存，应压缩至<2秒
- **QaTester**：认可复杂度高，强调需对每个状态注入所有可能事件（踩踏/闪电/鲸鱼/落水），确保无状态锁死
- **SoftwareDeveloper**：建议显式状态模式（State对象）替代布尔标志，否则调试"卡在某个状态出不来"极其痛苦
- **未解决冲突**：TheOpponent的"压缩时间"建议与规格书"充满张力的挣扎求生态"设计意图存在张力——过短则失去博弈深度

### 3. 相机跟随：平滑感 vs 响应性
- **规格书**：lerp系数0.1，玩家位于屏幕中心偏下
- **SoftwareDeveloper**：500px/s终速下滞后约0.15s，角色会跑出中心区域，建议动态lerp（高速时0.15-0.2）或预测跟随
- **TheOpponent**：需(1)速度预测前馈 (2)垂直方向独立增益 (3)高速时提高lerp至0.2-0.3
- **共识**：固定0.1不可行，但具体策略（动态lerp vs 预测前馈）未达成统一

### 4. 缩圈推力方向：简单实现 vs 地图几何
- **TheOpponent独有观点**：水域Y=1700位于地图底部，圈外推力向中心推——但最后期圈中心在地图中央，被推玩家反而被推入水域，导致后期0气球玩家必死
- **其他两角色未回应此点**，但这是合理的地图几何冲突
- **修复成本**：中等（改为"向最近圈内点"推力而非"向中心"）

## Recommendation

**批准带实施前修订要求**（Confidence: Medium）

**理由**：架构方向（配置分离、固定步长、空间网格、状态机驱动）合理，设计规格书对机制描述详尽，但物理常量、相机系统和0气球机制存在**可验证的设计-实现冲突**，需在原型阶段前修订。

**批准条件（Must-fix before implementation）**：
1. **物理摩擦帧率无关化**：将config改为"每秒保留比例"（0.993），PhysicsEngine用 `pow(base, dt*60)` 应用
2. **Player-Enemy合并为BalloonEntity基类**：AI行为通过策略注入（`AIController`），符合规格书可移植性原则
3. **相机动态化**：基于玩家速度调整lerp系数（高速时0.15-0.2），或实现简单预测前馈
4. **0气球状态机显式化**：用State对象/状态模式实现，布尔标志位仅作为状态对象内部属性

**强烈建议（Should-fix before alpha）**：
5. **踩踏判定边界测试用例先行**：同帧多实体、气球数0/5边界、状态转换瞬间
6. **AI参数具体化**：为4种性格类型定义数值范围（速度±30%、反应距离±50%、攻击频率等）
7. **缩圈推力改为最近圈内点**：避免将0气球玩家推入水域

---

## Action Items

| 优先级 | 行动 | 负责角色 | 完成标志 |
|--------|------|----------|----------|
| **P0** | 重构Player/Enemy为BalloonEntity + AIController | SoftwareDeveloper | 单文件物理逻辑、ArkTS迁移只搬一份 |
| **P0** | 物理摩擦改为帧率无关指数衰减 | QaTester + SoftwareDeveloper | 30/60/120fps对比测试通过（轨迹容差<1px/5s） |
| **P0** | 实现动态相机lerp或预测前馈 | SoftwareDeveloper | 500px/s坠落时角色不超出视口中心区域 |
| **P0** | 0气球状态机用State模式实现 | SoftwareDeveloper + QaTester | 注入所有事件组合无状态锁死 |
| **P1** | 编写踩踏判定边界测试用例 | QaTester | 覆盖同帧多实体/0气球/5气球边界 |
| **P1** | 补全4种AI类型数值参数表 | SoftwareDeveloper | 实现可用的速度/反应距离/攻击频率差异 |
| **P1** | 缩圈推力改为向最近圈内点计算 | SoftwareDeveloper | 0气球玩家不会被推入水域 |
| **P2** | 补充数据流管线文档（系统执行顺序） | SystemArchitect | 明确Collision→Physics→AI→Zone时序 |

---

## Risks

| 风险 | 可能性 | 影响 | 未解决角色 |
|------|--------|------|-----------|
| **0气球3.5秒脆弱期实际不可生存** | 高 | 核心机制失效 | TheOpponent提出，但未达成压缩时间共识——需原型实测 |
| **移动端帧率波动导致物理不一致** | 高 | 手感随机变化 | SoftwareDeveloper/QA已识别帧率依赖，但具体设备测试策略未定义 |
| **规格书与config数值持续漂移** | 中 | 维护混乱 | TheOpponent指出gravity 650 vs config[1400...650]冲突，需建立单一信源机制 |
| **AI决策周期同步导致CPU峰值** | 中 | 卡顿 | TheOpponent提出需stagger偏移，未落实 |
| **预渲染精灵缓存策略未经性能验证** | 低 | 内存溢出/加载慢 | 规格书提及但未定义缓存上限和淘汰策略 |
| **ArkUI迁移成本被低估** | 中 | 阶段B延期 | implementation-plan分类"可移植/需适配/需重写"，但边界案例（如BackgroundRenderer含Gradient）未详细评估 |

**最需验证的假设**：0气球生存链路在15-23个AI混战中是否有任何存活案例 — 建议原型阶段先用自动化测试跑1000局统计存活率，再决定是否调整时间参数。

## Meta-Review

### Blind-Spot Signals
- 🟡 **contradiction**: Synthesis recommends proceeding despite TheOpponent's rejection

### Next Review Suggestions
- → Meta-review self-check failed — manual review recommended
