---
name: scheduled-task-popup-investigation
description: 排查 Windows 定时任务弹窗/闪窗口问题的排查方法论
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 32078c69-8e55-4df0-9d9f-83aa50d09c81
---

# 排查定时任务弹窗的方法论

## 核心原则

弹窗不一定来自脚本内容。当用户报告"某定时任务触发了弹窗"时，排查顺序应该是：

1. **先查启动方式，再查脚本内容**
   - 脚本内容有没有弹窗代码 ← 这是最后一步才看的
   - 启动器是 `powershell.exe` 直接执行还是 `wscript.exe` + VBS 包装 ← 第一步就该查

2. **列出所有同类任务后，必须横向对比**
   - 不要只看单个任务的详情
   - 把同类任务的 Action / Trigger / Settings 放在一起对比
   - 差异点往往就是根因

3. **用户的模糊描述要认真分析**
   - "恢复到最早期的效果" = 之前修过，某个分支没跟上修复
   - "每 X 分钟" = 看 Trigger 的 Repetition.Interval
   - 从 git log 可以追溯到修复是在哪个 commit 加的，谁加的

## 典型场景

### 场景：VBS 静默启动迁移后，新建的任务忘了套 VBS

- 修复 commit `2d12e68` 把所有计划任务改为 VBS 启动
- 后续新增的 `CC-Connect-WatchdogHeartbeat` 任务直接用了 `powershell.exe -File`
- 表现：每 30 分钟闪一个 PowerShell 控制台窗口

### 排查路径

```
1. Get-ScheduledTask | 列出所有任务
2. 对每个任务检查：Action 是 powershell.exe 还是 wscript.exe
3. 发现不一致 → 新建 VBS 包装器 → 更新任务 Action
```

## 额外教训：不要只盯着名字"对"的任务

用户提到"30分钟弹窗"时，我列出了所有定时任务，**WatchdogHeartbeat (PT30M) 就在输出里**，但我只看了名字带 watchdog 的任务详情，忽略了另一个同名但不同任务。

**错误模式**：看到多条结果后，凭直觉选了"看起来最相关"的那条深入查，没把所有候选任务按触发间隔逐一对齐。

**正确做法**：用户给了时间规律（30分钟）→ 列出所有任务 → 按 `Repetition.Interval` 筛选 → PT30M 的只有 WatchdogHeartbeat → 直接查它的 Action 是否静默 → 发现直接调 powershell.exe → 根因确认。

## 检查清单

- [ ] 列出所有相关计划任务
- [ ] **按触发间隔对齐用户的描述**（用户说30分钟 → 找 PT30M）
- [ ] 对候选任务对比：Action（启动器 + 参数）
- [ ] 对比每个任务的 Trigger（频率、边界）
- [ ] 对比每个任务的 Settings（Hidden, RunLevel）
- [ ] 确认哪个任务缺少静默包装
- [ ] 验证修复后等待下一个触发周期确认

## 教训

不要只搜代码里的弹窗关键字。弹窗的根源 90% 是**进程启动方式**，不是脚本逻辑。
