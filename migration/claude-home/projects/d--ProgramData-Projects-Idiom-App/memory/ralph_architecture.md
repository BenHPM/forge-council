# HOS-Ralph 阶段管理架构设计

> **设计目标**: 混合自动化与人工确认的阶段流转机制
> **创建日期**: 2026-05-23

---

## 一、当前架构分析

### 1.1 现有问题

```
问题 1: 阶段标记写死在 build_plan.md，需要手动更新
问题 2: bug-fix 完成后没有自动流转逻辑
问题 3: 缺少人工确认机制，关键里程碑无法把控
问题 4: 阶段流转只检查"任务是否勾完"，不检查"任务是否做对"
       → 骨架阶段勾完了但数据未同步，到 polish 才发现分类乱码、练习无题
       → 每个阶段缺少 entry_checks / exit_checks 验证门禁
```

### 1.2 现有代码结构

```
ralph.ps1 (507 行)
├── 参数定义 (27-34)
├── 配置区域 (37-55)
├── 辅助函数
│   ├── Write-Log (59-65)
│   ├── Get-Phase (67-98)      ← 阶段检测，问题根源
│   ├── Test-AllTasksComplete (100-102)
│   ├── Get-TaskSummary (104-127)
│   └── Build-ErrorList (129-210)
├── 核心函数
│   ├── Invoke-AutoCommit (212-243)
│   ├── Get-BuildPrompt (246-322)
│   ├── Save-State (324-327)
│   └── Get-SavedIteration (329-...)
└── 主循环 (357-507)
```

---

## 二、新架构设计

### 2.1 阶段配置文件 (phases.json)

```json
{
  "version": "1.1",
  "checklist_source": "CLAUDE.md",
  "phases": [
    {
      "id": "skeleton",
      "name": "骨架搭建",
      "auto_next": "compile",
      "max_iterations": 50,
      "prompt_template": "PROMPT-skeleton.md",
      "exit_checks": [
        "资源文件已从 docs/assets/ 同步到 resources/base/media/",
        "数据文件已从 docs/data/ 同步到 rawfile/",
        "所有 Tab 可切换、按钮可点击、列表可滚动",
        "组件 export 并在 Index 中 import，无占位符"
      ]
    },
    {
      "id": "compile",
      "name": "编译修复",
      "auto_next": "bugfix",
      "max_iterations": 50,
      "prompt_template": "PROMPT-compile.md",
      "exit_checks": [
        "hvigorw assembleHap 零错误通过",
        "无 any/unknown 类型残留",
        "无 standalone this 残留"
      ]
    },
    {
      "id": "bugfix",
      "name": "Bug 修复",
      "auto_next": null,
      "confirm_required": true,
      "confirm_prompt": "bug-fix 阶段完成，是否进入功能开发阶段？",
      "max_iterations": 3,
      "prompt_template": "PROMPT-bugfix.md",
      "entry_checks": [
        "数据库正常加载，分类列表正常展示",
        "题目正常渲染，游戏核心路径可走通"
      ]
    },
    {
      "id": "feature",
      "name": "功能开发",
      "auto_next": null,
      "confirm_required": true,
      "confirm_prompt": "功能开发完成，是否进入测试阶段？",
      "max_iterations": 50,
      "prompt_template": "PROMPT-feature.md"
    },
    {
      "id": "test",
      "name": "测试验证",
      "auto_next": "polish",
      "max_iterations": 20,
      "prompt_template": "PROMPT-test.md",
      "exit_checks": [
        "深色/浅色模式切换正常",
        "长文本/极端数据不崩溃",
        "不同屏幕尺寸布局正常"
      ]
    },
    {
      "id": "polish",
      "name": "细节打磨",
      "auto_next": null,
      "confirm_required": true,
      "confirm_prompt": "打磨完成，是否发布 v1.0？",
      "max_iterations": 30,
      "prompt_template": "PROMPT-polish.md",
      "entry_checks": [
        "首页数据正常展示（学习统计、互动成就数值正确）",
        "所有 $r() 资源引用均有效（无资源未找到错误）",
        "所有页面无硬编码 hex/rgba 颜色值"
      ]
    }
  ]
}
```

### 2.2 阶段状态文件 (phase_state.json)

```json
{
  "current_phase": "bugfix",
  "phase_history": [
    {"phase": "skeleton", "completed_at": "2026-05-22T10:00:00", "iterations": 5},
    {"phase": "compile", "completed_at": "2026-05-22T15:00:00", "iterations": 3},
    {"phase": "bugfix", "started_at": "2026-05-22T20:00:00", "iterations": 3}
  ],
  "pending_confirmation": null
}
```

### 2.3 核心函数重构

```powershell
# 新的阶段检测函数
function Get-CurrentPhase {
    $stateFile = Join-Path $ProjectPath "phase_state.json"
    if (Test-Path $stateFile) {
        $state = Get-Content $stateFile | ConvertFrom-Json
        return $state.current_phase
    }
    return "skeleton"
}

# 阶段完成检查
function Test-PhaseComplete {
    param([string]$Phase)
    # 检查该阶段的所有任务是否完成
    $plan = Get-Content $FixPlanFile -Raw
    $tasks = [regex]::Matches($plan, "### Task[\s\S]*?(?=### Task|\z)")
    return ($tasks | Where-Object { $_ -match "- \[ \]" }).Count -eq 0
}

# 阶段流转
function Move-ToNextPhase {
    param([string]$CurrentPhase)
    $phases = Get-Content "phases.json" | ConvertFrom-Json
    $current = $phases.phases | Where-Object { $_.id -eq $CurrentPhase }

    if ($current.auto_next) {
        # 自动流转
        Update-PhaseState -NewPhase $current.auto_next
        Write-Host "[AUTO] 自动切换到 $($current.auto_next) 阶段" -ForegroundColor Green
    }
    elseif ($current.confirm_required) {
        # 需要人工确认
        $response = Read-Host $current.confirm_prompt
        if ($response -eq "y" -or $response -eq "yes") {
            # 等待用户指定下一阶段
            $nextPhase = Read-Host "请输入下一阶段 ID (可选: $($phases.phases.id -join ', '))"
            Update-PhaseState -NewPhase $nextPhase
        }
    }
}

# 更新阶段状态
function Update-PhaseState {
    param([string]$NewPhase)
    $stateFile = Join-Path $ProjectPath "phase_state.json"
    $state = if (Test-Path $stateFile) {
        Get-Content $stateFile | ConvertFrom-Json
    } else {
        @{ current_phase = "skeleton"; phase_history = @() }
    }

    # 记录历史
    $state.phase_history += @{
        phase = $state.current_phase
        completed_at = (Get-Date).ToString("o")
    }

    # 更新当前阶段
    $state.current_phase = $NewPhase
    $state | ConvertTo-Json -Depth 10 | Set-Content $stateFile
}
```

### 2.4 主循环改造

```powershell
# 主循环伪代码
for ($iteration = 1; $iteration -le $MaxIterations; $iteration++) {
    $phase = Get-CurrentPhase
    $phaseConfig = Get-PhaseConfig -Phase $phase

    # 检查是否需要人工确认
    if ($phaseConfig.confirm_required -and (Test-PhaseComplete -Phase $phase)) {
        Write-Host "[MILESTONE] $($phaseConfig.name) 阶段完成!" -ForegroundColor Yellow
        $confirmed = Request-PhaseConfirmation -Phase $phase
        if (-not $confirmed) {
            Write-Host "[STOP] 等待人工确认..." -ForegroundColor Red
            break
        }
    }

    # 执行迭代
    Invoke-Iteration -Phase $phase -Iteration $iteration

    # 检查阶段完成
    if (Test-PhaseComplete -Phase $phase) {
        Move-ToNextPhase -CurrentPhase $phase
    }
}
```

---

## 三、文件结构

```
HOS-Ralph/
├── harness/
│   ├── ralph.ps1              ← 主脚本（重构）
│   └── phases.json            ← 阶段配置
├── prompts/
│   ├── PROMPT-skeleton.md
│   ├── PROMPT-compile.md
│   ├── PROMPT-bugfix.md
│   ├── PROMPT-feature.md
│   ├── PROMPT-test.md
│   └── PROMPT-polish.md
├── verification/
│   └── verify-all.ps1
└── docs/
    └── architecture.md        ← 本文档
```

---

## 四、迁移计划

### 4.1 向后兼容

- 保留 `build_plan.md` 的 `**当前阶段**` 标记作为备用
- 新增 `phase_state.json` 作为主要状态源
- 如果 `phase_state.json` 不存在，回退到读取 `build_plan.md`

### 4.2 实施步骤

1. **创建 phases.json** — 定义所有阶段
2. **重构 Get-Phase 函数** — 优先读取 phase_state.json
3. **添加人工确认逻辑** — 在关键里程碑暂停
4. **测试阶段流转** — 验证自动/手动切换
5. **更新文档** — 说明新架构用法

---

## 五、优势总结

| 特性 | 旧架构 | 新架构 |
|------|--------|--------|
| 阶段定义 | 写死在代码 | 配置文件，可扩展 |
| 自动流转 | 仅骨架→编译 | 所有非关键阶段 |
| 人工确认 | 无 | 关键里程碑强制确认 |
| 状态持久化 | 依赖 build_plan.md | 独立 phase_state.json |
| 可追溯性 | 无历史记录 | 完整的阶段历史 |
| 质量门禁 | 无（只看任务是否勾完） | entry_checks + exit_checks |
| 规范同步 | 检查项散落在 memory 中 | checklist_source 指向 CLAUDE.md |

## 六、CLAUDE.md 与 phases.json 的分工

```
CLAUDE.md                    phases.json
─────────                    ────────────
"怎么做"的操作手册           "走到哪了"的流程编排
每次会话自动加载             阶段流转时读取
写具体的检查项              只写检查项的 ID 引用
例: "所有颜色用 $r()"       例: { "id": "check_color_refs" }
更新频率: 每踩一次坑          更新频率: 新项目/改流程
```

**原则**：CLAUDE.md 是"驾照考试手册"（每次上路前必读），phases.json 是"导航 GPS"（告诉你现在到哪了、下一个检查站在哪）。两者通过 `checklist_source: "CLAUDE.md"` 关联，不重复写规则。
