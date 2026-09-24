# Idiom-V6 启动前：评审 HOS-Ralph 与离线成语 App 从需求、AI编排、状态机、构建、验证到恢复的整套协同方式，防止第六次重蹈停滞和重启

## 上下文（由调用方注入）
-

### 项目路径
`D:/ProgramData/Projects/HOS-Ralph`

### 目录结构
- agents/
- cli/
- docs/
- engine/
- harness/
- knowledge-base/
- prompts/
- schemas/
- skills/
- templates/
- test/
- tools/
- verification/
- verification-reports/

### 关键文件内容

---
**项目配置** `.claude\worktrees\agent-a1ca63ddbd0b3295f\package.json`:
```
{
  "name": "hos-ralph",
  "version": "1.0.0",
  "description": "HOS-Ralph — HarmonyOS Loop 工程框架：循环驱动的应用工程化体系",
  "private": true,
  "bin": {
    "ralph": "./cli/index.js"
  },
  "scripts": {
    "check": "node tools/check-engine/index.js",
    "review": "node tools/visual-review/review.js",
    "deploy": "node tools/iterate-deploy/iterate-deploy.js",
    "doctor": "node tools/preflight/index.js",
    "loop": "node engine/loop.js",
    "sync": "node tools/doc-sync/sync-all.js",
    "metrics": "node tools/metrics/index.js",
    "dashboard": "node tools/quality-dashboard.js",
    "preflight": "node tools/preflight/index.js",
    "test": "node tools/check-engine/test.js",
    "test:expert-gate": "node test/expert-gate.test.js",
    "test:failure-ledger": "node test/failure-ledger.test.js",
    "test:consistency-gate": "node test/consistency-gate.test.js",
    "test:symptom-gate": "node test/symptom-gate.test.js",
    "test:advisory-verdict": "node test/advisory-verdict.test.js",
    "test:fault-injection": "node test/fault-injection.test.js",
    "test:fixture-hashes": "node test/fixture-hashes.test.js",
    "test:verify-chains": "node test/verify-chains.test.js",
    "test:rule-manifest": "node test/rule-manifest.test.js",
    "test:failure-baseline": "node test/failure-baseline.test.js",
    "test:ralph-conformance": "node test/ralph-conformance.test.js && node tools/ralph-conformance/index.js",
    "test:behavioral-assert": "node test/behavioral-assert.test.js",
    "test:quality-gate": "node test/quality-gate.test.js",
    "test:quality-dashboard": "node test/quality-dashboard.test.js",
    "test:trace-graph": "node test/trace-graph.test.js",
    "test:config-bom": "node test/config-bom.test.js",
    "test:verification-fixes": "node test/verification-fixes.test.js",
    "test:conformance": "node schemas/conformance-test.js",
    "test:iterate-deploy-converge": "node test/iterate-deploy-converge.test.js",
    "test:all": "node tools/check-engine/test.js && node test/expert-gate.test.js && node test/failure-ledger.test.js && node test/consistency-gate.test.js && node test/symptom-gate.test.js && node test/advisory-verdict.test.js && node test/fault-injection.test.js && node tools/fault-injection/run.js && node test/fixture-hashes.test.js && node test/verify-chains.test.js && node test/rule-manifest.test.js && node test/failure-baseline.test.js && node test/behavioral-assert.test.js && node test/quality-gate.test.js && node test/quality-dashboard.test.js && node test/trace-graph.test.js && node test/config-bom.test.js && node test/verification-fixes.test.js && node schemas/conformance-test.js && node test/iterate-deploy-converge.test.js && node test/ralph-conformance.test.js && node tools/ralph-conformance/index.js",
    "walkthrough": "node tools/operator-walkthrough/walkthrough.js",
    "verify-known-fixes": "node tools/verify-known-fixes.js"
  },
  "workspaces": [
    "tools/check-engine",
    "tools/visual-review",
    "tools/doc-sync"
  ],
  "engines": {
    "node": ">=16.0.0"
  },
  "keywords": [
    "harmonyos",
    "arkts",
    "loop-engineering",
    "code-generation",
    "static-analysis"
  ],
  "license": "MIT"
}

```

---
**项目指令** `.claude\worktrees\agent-a1ca63ddbd0b3295f\CLAUDE.md`:
```
# HOS-Ralph — HarmonyOS Loop 工程框架

## 项目概述
- Loop 工程框架：循环驱动的 HarmonyOS 应用工程化体系
- 核心：代码生成 → 编译 → 验证 → 修复 → 再验证，循环直至质量达标
- 工具链：check-engine (97 条规则) + visual-review + doc-sync + deveco-cli

## 开发命令
```bash
.\init.ps1 -ProjectName "MyApp" -BundleName "com.example.myapp"   # 初始化新项目
node engine/loop.js --project "D:\Projects\MyApp"                # 运行主循环（harness\ralph.ps1 已弃用，委托给 loop.js）
node tools/check-engine/index.js --project .                      # 静态分析
node tools/visual-review/review.js --project . --backend maas    # 视觉审查
```

## ForgeCouncil 多专家评审

HOS-Ralph 本身及由其生成的 HarmonyOS 应用均使用 ForgeCouncil 进行评审。

### 框架级评审（本项目）
- "帮我看看框架代码" / "check-engine 规则合理吗" / "主循环 (loop.js) 有没有问题"
- 推荐角色：SystemArchitect, SoftwareDeveloper, TheOpponent

### 生成的应用级评审
通过 ForgeCouncil 评审由 HOS-Ralph 生成的 HarmonyOS 应用：
- "帮我看看这个 App" / "ArkTS 代码合理吗" / "UI 有没有问题"
- 推荐角色：SystemArchitect, SoftwareDeveloper, SecurityArchitect, TheOpponent

### 触发方式
```bash
FORGE_COUNCIL_PROJECT=hos-ralph forge-council discuss "评审话题" --project . -r auto   # 数据集中存 ~/.forge-council/projects/hos-ralph/，勿用 --data-dir（legacy 反模式）
```

## 运行时状态文件

所有运行时状态文件集中存放在项目根目录的 `.ralph/` 目录下：

| 文件 | 用途 |
|------|------|
| `.ralph/phase_state.json` | 阶段状态机 |
| `.ralph/build_plan.md` | 任务清单 |
| `.ralph/fix_errors.md` | 编译错误列表 |
| `.ralph/state.json` | 迭代号、连续失败计数 |
| `.ralph/context.md` | 上一轮迭代上下文 |
| `.ralph/regression.md` | 回归检测结果 |
| `.ralph/main-log.md` | 迭代日志 |

开发者手动编辑的文件保留在项目根：`PROMPT.md`、`lessons-learned.md`

## 关键约束
- 编译通过 CLI 完成，不需要 DevEco Studio GUI
- ArkTS 严格模式：禁止 any/unknown/standalone this/enum/JSON.parse as
- 质量门禁：check-engine 0 ERROR → hvigorw BUILD SUCCESSFUL → 视觉审查
- 项目特定配置（tabPages、exclusions 等）必须在 `hos-check.config.json` 中声明，框架 defaults.json 不含项目特定数据

```

---
**规格文档** `.claude\worktrees\agent-a1ca63ddbd0b3295f\templates\new-app\docs\SPECS\behavioral-spec.template.md`:
```
# {PageName} 行为规格

## 场景列表

### 场景 1: {场景名称}
- **Given**: 前置条件
- **When**: 用户操作 / 系统事件
- **Then**: 预期结果（UI 状态 + 数据状态）
- **Edge**: 边界条件（空数据、网络错误、权限拒绝）

### 场景 2: ...

## 交互清单
| 元素 | 操作 | 响应 | 动画 |
|------|------|------|------|
| 搜索框 | 输入文字 | 实时过滤列表 | 无 |
| 列表项 | 点击 | 跳转详情页 | 共享元素过渡 |

```

---
**规格文档** `.claude\worktrees\agent-a1ca63ddbd0b3295f\templates\new-app\docs\SPECS\interaction-checklist.template.md`:
```
# {PageName} 交互检查清单

## 基础交互
- [ ] 点击主操作按钮 → 正确响应
- [ ] 返回/取消 → 返回上一页或关闭弹层
- [ ] 下拉刷新 → 数据更新
- [ ] 长按 → 上下文菜单或拖拽

## 输入交互
- [ ] 文本输入 → 实时校验 + 提交可用
- [ ] 搜索 → 延迟过滤 + 空结果提示
- [ ] 选择器 → 选项切换 + 回调触发

## 边界交互
- [ ] 空数据 → 空状态占位
- [ ] 网络错误 → 错误提示 + 重试
- [ ] 加载中 → Loading 指示器
- [ ] 权限拒绝 → 降级提示

## 动效检查
| 交互 | 预期动效 | 实际状态 |
|------|----------|----------|
| 页面进入 | 右滑入 | ✅/❌ |
| Tab 切换 | 渐变 | ✅/❌ |
| 列表滚动 | 惯性 + 回弹 | ✅/❌ |

```

---
**规格文档** `.claude\worktrees\agent-a1ca63ddbd0b3295f\verification\fixtures\assert-proj\docs\SPECS\behavioral-spec.md`:
```
# Index 行为规格（fixture）

## 场景列表

### 场景 1: Tab 栏在底部可见
- **Given**: 应用启动完成、首页 Index 渲染完成
- **When**: 用户停留在首页
- **Then**: 底部 TabBar 可见且包含至少 1 个 Tab 项
- **Edge**: 无 Tab 配置时应跳过本场景（本 fixture 不覆盖）

### 场景 2: 首页有可点击入口
- **Given**: 首页渲染完成
- **When**: 用户查看首页
- **Then**: 页面至少存在 1 个可点击元素
- **Edge**: 空列表时仍应有"加载更多"等入口

### 场景 3: 搜索框存在
- **Given**: 首页渲染完成
- **When**: 用户准备搜索
- **Then**: 页面存在 TextInput 类型的搜索框
- **Edge**: 无搜索需求时本场景不适用

## 交互清单
| 元素 | 操作 | 响应 | 动画 |
|------|------|------|------|
| TabBar | 点击 Tab | 切换页面 | 100ms 淡入 |
| 搜索框 | 输入文字 | 实时过滤列表 | 无 |
| 列表项 | 点击 | 跳转详情页 | 共享元素过渡 |

```


- **ID:** b9fa50a4569b
- **Date:** 2026-08-21T16:05:59.684027
- **Mode:** autonomous
- **Rounds:** 3
- **Members:** SystemArchitect, SoftwareDeveloper, ProductManager, QaTester, TheOpponent

---

## Round 1

### [SystemArchitect]

## Position
**Conditional** — Idiom‑V6 可启动，但必须先把“可恢复状态机 + 独立验收门禁”做成最小闭环；否则现有工具虽多，仍可能第六次陷入 AI 宣称完成、实际链路停滞的重启循环。

## Reasoning

| 评估主题 | 架构判断 | Domain Correctness / Evidence |
|---|---|---|
| 需求契约 | 通用模板不足以表达离线成语 App 的数据、搜索、收藏及重启持久化不变量。应建立版本化 `product-spec`，为每条需求分配 ID，并贯通任务、代码、测试和报告。数据契约应包含语义身份，如成语 ID、释义来源、去重规则、数据版本，而非仅字段类型。 | **领域假设**：离线搜索、详情、收藏是 V6 核心范围；需产品方确认。若需求—验收映射缺失率非零，或同一成语跨版本身份漂移，则假设/契约被证伪。 |
| AI 编排与状态机 | `.ralph/phase_state.json` 应是唯一状态权威；日志、计划和报告只能派生，避免多文件双写。阶段采用 `planned→running→verified/failed`，携带 run ID、输入/输出哈希、重试次数及租约。AI 只能提交候选结果，不能自行置为 `verified`。 | **量化主张**：每项 Done 均有独立机器证据。用故意删除产物、伪造成功文本、跳过阶段的故障注入证伪。 |
| 构建与验证 | 固定顺序：规格门禁→生成→静态检查→hvigor 构建→行为测试→离线/持久化测试→视觉审查。97 条静态规则和视觉审查不能替代真机行为。每步必须产生不可变 manifest。 | 我不具备判断成语内容准确性及 HarmonyOS 真机兼容性的充分证据；需权威词库校验、目标 SDK 构建与设备测试。 |
| 成熟度/成本 | 暂不引入分布式队列或复杂多代理调度；当前优先单进程、可重入、可审计。只有并行负载成为瓶颈后再扩展。 | 以连续三次从干净环境成功复现、恢复时间和人工介入次数验证收益。 |

**反事实：如果测试或 AI 生成结果存在过拟合，上述建议仍成立**，因为其核心是证据独立性、可恢复性和追踪性，而非信号本身可信。

## Key Concerns
1. **严重：伪完成**——AI 输出“完成”但没有可验证产物或真实构建结果。  
2. **高：状态分裂**——多个 `.ralph` 文件不一致，重启后重复或跳过任务。  
3. **高：规格错配**——模板中的网络错误、下拉刷新等在线假设污染离线产品范围。

| 失败场景 | 检测 | 恢复 |
|---|---|---|
| 部分执行/崩溃 | running 租约超时、产物哈希缺失 | 从最后 verified 检查点重放 |
| 重复执行 | run ID、幂等键、输出哈希 | 拒绝重复提交或安全覆盖 |
| 部署失败/回滚 | 安装后冒烟测试失败 | 保留前一签名产物和状态快照，一键回滚 |

反馈闭环应记录需求覆盖率、首次构建成功率、重复失败指纹、恢复耗时，并将确认过的失败模式转成回归测试，而非只写入 lessons。

**校准：**状态权威、幂等、回滚和证据链属于架构敏感；成语内容、交互范围及验收阈值属于领域敏感。

## Conditions
启动前必须通过：规格冻结、单一状态权威、全链路 trace manifest、独立 Done gate、三类故障注入、干净环境三次完整复现及可演练回滚。

### [SoftwareDeveloper]

## Position
**Conditional — 有条件通过启动 Idiom‑V6；在需求基线、状态契约、可复现构建和恢复演练完成前，不允许 AI 进入自主长循环。**

## Mandatory Domain-Risk Scan
代码看似正确但系统可能静默错误的首要方式：

1. “离线”需求与模板中的网络刷新/错误语义冲突，导致错误功能被实现并通过通用门禁。
2. `.ralph/phase_state.json`、`state.json`、`build_plan.md` 对同一任务身份或阶段定义不一致，旧轮次结果被当成当前证据。
3. 静态检查和编译通过，但成语释义、拼音、检索归一化、收藏迁移等领域数据错误。
4. 视觉审查通过截图，却未执行真实点击、持久化、重启恢复和离线冷启动。
5. AI 修改测试或规格以迎合门禁，形成“自证通过”。

## Reasoning
现有目录、97 条规则、行为规格、故障注入及验证链具备良好基础，但脚本数量不等于端到端闭环。建议只增加少量明确抽象：

- 单一 `run-manifest.json`：`runId/specHash/sourceCommit/toolchain/dataVersion`。
- 单一阶段状态机：`SPEC → PLAN → GENERATE → BUILD → VERIFY → ACCEPT/RECOVER`，转换需证据引用且原子写入。
- 结构化 AI 输出按 schema 校验；命令幂等、超时、预算和最大重试固定。
- 验证分层：数据契约 → 静态检查 → 编译 → 行为测试 → 真机离线/重启验收。
- 恢复只能从已验证 checkpoint 继续；检测到数据或引擎缺陷时修复生成器、契约或规则，禁止仅补生成代码。

预计 **3–5 个开发日**完成启动门禁，**1–2 周**完成真机行为与恢复闭环。主要风险是 DevEco/HarmonyOS 工具链漂移及当前测试是否真正接入 CI。

简化取舍：首版不建设通用工作流平台，仅支持固定阶段；接受扩展性降低，由框架维护者承担，但不得牺牲证据绑定和恢复正确性。

## Structured Rubric
| 维度 | 权重 | 评分 |
|---|---:|---:|
| 实现可行性 | 30% | 24 |
| 领域/统计正确性 | 25% | 15 |
| 数据完整性/契约 | 25% | 15 |
| 运维可观测性 | 20% | 13 |
| **总分** | **100%** | **67** |

## Key Concerns
1. 状态文件多源写入，身份语义与恢复边界不明确。
2. 通用模板未体现离线成语数据的专属验收标准。
3. `npm test` 不等于 `test:all`，且未见锁定工具链、CI 强制门禁及真机证据。

## Silent Failure Scenario
- **Condition**：恢复时复用旧 `BUILD SUCCESSFUL` 报告。
- **Impact**：V6 未实际构建却被接受。
- **Detection**：校验报告中的 `runId + specHash + commit + artifactHash`。
- **Mitigation**：证据链不可变；哈希不匹配立即失效并从 BUILD 重跑。

## Conditions
1. 冻结 V6 可执行规格及成语数据契约，并建立黄金样本。
2. 统一状态写入者、状态转换规则和证据身份。
3. CI 强制执行完整测试、可复现构建及离线真机验收。
4. 完成中断、损坏状态、旧报告复用三类恢复演练。
5. AI 无权自行降低规格、删除测试或批准最终验收。

## Final Recommendation
- **Verdict**：**有条件通过**
- **Evidence**：已有循环引擎、规则库、行为规格和故障测试基础。
- **Conditions**：上述五项全部满足。
- **Risks**：伪通过、多源状态漂移、领域数据静默错误、不可复现恢复。

### [ProductManager]

## Position
**Build a smaller version — Idiom‑V6 启动前只验证一条可恢复的端到端交付链，不做整套协同体系重构。**

## Value Assessment
HOS‑Ralph 已具备状态文件、循环引擎、静态检查和大量门禁，但现有材料没有说明前五次停滞的根因，也没有离线成语 App 的冻结需求。继续增加编排、规则或文档，很可能提高流程复杂度而非交付概率。

先交付一个最小纵向切片：**本地成语数据 → 首页搜索 → 详情页 → 重启后状态正确**。为每个需求建立唯一链路：

`需求 ID → Given/When/Then → 实现任务 → 自动化验证 → 构建产物`

状态机仅保留 `SPEC_READY / IMPLEMENTING / BUILDING / VERIFYING / DONE / BLOCKED`；每次转换持久化到 `.ralph/`，中断后从最后成功检查点恢复。AI 只能执行 `build_plan.md` 中已验收的任务，不得自行扩展范围。

## Effort Estimate
**Medium。**现有 `loop.js`、preflight、check-engine、构建及验证框架可复用；主要成本是补齐 V6 需求基线、检查点恢复、真实 HarmonyOS 构建与启动验证。不要在启动前扩展通用多 Agent 编排、更多规则或质量仪表盘。

## Success Criteria
启动门禁必须客观且可重复：

1. 明确记录前五次停滞原因及对应防复发措施。
2. 冻结 V6 MVP、非目标和验收场景；需求均可追踪。
3. 全新环境一条命令完成初始化、检查、编译和安装包生成。
4. 搜索与详情纵向切片在离线数据上通过行为验证。
5. 在编译失败、进程终止、验证失败三种注入场景下，重启后不丢任务、不重复已完成步骤。
6. 连续三次从干净工作区运行成功；失败时产生明确 `BLOCKED` 原因及下一步，而非无限循环。
7. 单次恢复无需人工重建上下文，且恢复时间可记录。

任一项未通过，不进入全面开发。

## Opportunity Cost
这会暂缓完整题库、收藏、学习统计、视觉精修及通用编排平台建设；但这些功能若建立在不可恢复的交付链上，只会制造第六次重启成本。

### [QaTester]

## Position
**拒绝直接启动；批准“带测试要求的分阶段启动”**：当前材料证明了框架入口和规范模板存在，但未证明 HOS-Ralph 能在真实离线 App 上端到端收敛、恢复并持续运行。

## Testability Assessment
- **可测试**：`check/test/test:all`、规则清单、fixture、行为规格和 `.ralph` 状态文件提供了可自动化基础；质量门禁链路目标明确。  
- **不可充分测试**：AI 编排、`loop.js` 状态转换、hvigor/DevEco CLI、视觉审查后端、断点恢复缺少明确接口、协议、mock 和可重复样例。  
- **严重性：P0；范围：全局；根因：架构契约缺失。** 目前“测试通过”最多证明脚本通过，不能证明需求已实现。

## Edge Case Risks
1. **P0 / 全局 / 状态机根因**：编译失败、AI 超时、进程中断、重复重启后的状态是否幂等、可恢复、不会无限循环，未定义终止条件。  
2. **P0 / 全局 / 需求根因**：离线 App 却沿用“网络错误/重试”模板；空数据、重复成语、搜索无结果、数据损坏、版本迁移的行为未形成可执行规格。  
3. **P1 / 局部 / 工具链根因**：Node 版本、Windows 路径、hvigorw、视觉后端和权限差异可能使门禁在目标环境不可运行。  
4. **P1 / 全局 / 编排根因**：AI 输出非确定、上下文膨胀、成本/次数无预算，可能导致第六次停滞而非收敛。

## Systemic Architecture and Interaction Risks
需求→生成→构建→验证→修复→恢复没有统一 trace ID、事件模型、状态转移表和责任边界；`.ralph` 多文件可能出现部分写入或相互矛盾。AI 修复可能修改测试或规格，形成“自证通过”。视觉、静态、行为门禁之间也未定义冲突裁决。以上均为 **P0 / 全局 / 系统架构根因**。

## Required Test Coverage
上线前必须具备：
- 状态机模型测试：每个状态、非法转换、超时、重启、重复执行、损坏状态恢复；
- Mock LLM fixture：固定输出、超时、空响应、恶意代码、限额耗尽；
- 端到端离线样例：安装、启动、浏览、搜索、详情、空数据、数据升级；
- 故障注入：编译失败、CLI 缺失、磁盘满、网络禁用、进程中断；
- 并发/长跑测试：至少 8–12 小时无人值守，验证无死循环、泄漏和无限重试；
- 独立验证器测试：禁止被生成流程修改，验证构建产物、规格覆盖和 checksum 可重复。

## Verification Gaps
尚未验证真实 HarmonyOS 构建、AI 长跑、恢复、视觉审查及离线数据完整性；任一假设失败，预计代价为 **1–3 个迭代周期**，并可能再次整体重启。

## Balanced Scorecard
- 正确性：中  
- 完整性：低  
- 鲁棒性：低  
- 运维适配：低  
- 战略一致性：高  

## Positive Validation
应保留：统一 `.ralph` 状态目录、CLI 门禁、行为规格模板、fixture/故障注入测试、`test:all` 总入口；但必须先补齐契约、状态机和可重复验证证据。

### [TheOpponent]

## Position
**Flawed but salvageable。相对当前系统，直接启动 Idiom‑V6 并非净改进；先补最小闭环后可有条件启动。**

已有缓解：统一 `.ralph/` 状态、97条静态规则、编译—验证循环、故障注入及一致性测试，确实降低了语法回归和状态散落风险；但尚未证明“离线成语 App 能从中断点可靠恢复并交付”。

**评分：Severity = Impact × Likelihood × Detectability × (1−Existing Mitigation)**，各项1–5、缓解0–1，≥40为阻断。

## Blocking Flaws
1. **验证对象错位**：现有大量测试验证 HOS‑Ralph 自身，不等于验证 Idiom‑V6 的成语数据、搜索、收藏、迁移与离线启动。I5/L4/D4/M0.2=64。**Repair**；成本中。  
2. **恢复协议未定义**：多个状态文件没有原子写入、版本号、提交点、损坏恢复和幂等规则。断电可能出现“阶段完成但产物未生成”。5/4/4/0.1=72。**Repair**；成本中。  
3. **需求模板污染**：通用模板默认网络、下拉刷新、TabBar、共享元素；fixture 甚至允许“不适用/跳过”，可能让成语核心需求缺失仍通过。4/4/4/0.1=57.6。**Replace**为应用专属规格；成本低。  
4. **构建不可复现**：仅约束 Node≥16，未见 Harmony SDK、hvigor、依赖锁及离线资源哈希的固定。5/3/4/0.1=54。**Repair**；成本中。

## Non-Blocking Concerns
AI/ForgeCouncil 结论不是 ground truth；视觉审查也无法证明点击行为和数据持久化。3/4/3/0.3=25.2。**Accept with monitoring**，但不得作为发布门禁的唯一证据。

## Unstated Assumptions / Residual Risks
假设 CLI 可完全替代目标设备验证、成语语料合法且无错、AI重试可收敛、旧状态与新规格兼容。即使历史测试显示改善，上述缺陷仍会使结果失效，因为测试覆盖的是框架 fixture，而非真实 App 和崩溃恢复路径。

## Required Mitigations / Minimum Viable Fix
建立一个 Idiom‑V6 黄金切片：冷启动→离线搜索→详情→收藏→重启保持；固定工具链与数据哈希；状态采用原子临时文件+rename、schemaVersion、产物校验和；在每阶段注入终止并证明可幂等续跑；任何“跳过”必须显式批准。

## Final Verdict
**Approve with Conditions**：上述黄金切片、干净环境构建及三处故障恢复测试全部通过后启动。相对“不行动”，这是最小可行改进；未通过则 **Reject**，继续第六次循环只会增加不可诊断状态。

## Round 2

### [SystemArchitect]

## Position
**Conditional**——仅批准一条可恢复的 MVP 纵向切片；状态权威、独立验收和恢复演练通过前，禁止 AI 自主长循环及功能扩张。

## Reasoning

| 评估项 | 架构判断 | Domain Correctness / Evidence |
|---|---|---|
| 需求与数据契约 | 冻结版本化 `MVP-spec`：本地数据→搜索→详情→重启恢复；需求 ID 贯通任务、提交、测试、产物。数据契约必须定义成语唯一键、字段语义、排序及迁移不变量，而非仅定义类型。 | **假设**：该切片代表 V6 核心价值；我不具备判断成语内容准确性的资格。需产品签字及权威语料抽检；搜索结果、释义或迁移前后记录不一致即可证伪。 |
| 编排与状态机 | `.ralph/phase_state.json` 作为唯一阶段权威；其他文件是派生视图。采用版本号、run/task ID、原子写入、检查点、租约和幂等提交，禁止 AI 直接写入 `VERIFIED/DONE`。避免现在建设通用编排平台。 | **假设**：停滞主因是状态漂移和虚假完成。若审计显示六次失败主要由工具链或需求变化导致，应调整优先级。 |
| 验收与反馈 | 完成必须由独立 gate 判定：锁定工具链后的干净构建、业务断言、离线/重启测试、真机证据；报告绑定源码、规格、数据和产物哈希。失败自动进入 ledger，形成“失败→归因→修复→回归规则”闭环。 | 静态规则和截图不能证明搜索语义、持久化及内容正确；需黄金数据集、可执行场景和人工内容抽检。 |

**反事实：**如果现有回归结果或 AI 信号过拟合，以上“状态权威＋外部验收＋证据绑定”仍成立；但任何新增规则或智能编排均不成立，应删除。

### Failure-scenario matrix

| 场景 | 检测与恢复 | Domain Correctness / Evidence |
|---|---|---|
| 部分执行/崩溃 | 步骤提交标记、产物哈希；从最后检查点重跑，临时产物隔离 | 重启后收藏、索引与数据版本保持不变量 |
| 重复执行/超时重试 | task ID 去重、幂等写入、租约过期接管 | 重复导入不得增加记录或改变排序 |
| 部署失败/回滚 | 保留上一可运行产物与状态快照；迁移前备份、回滚演练 | 回滚后黄金查询及用户状态一致 |

## Key Concerns
1. **严重：**多状态文件与非原子提交造成静默跳步或证据错配。  
2. **严重：**AI 自评完成，缺少独立业务真值门。  
3. **中等：**97 条框架规则带来“测试很多即产品正确”的错觉及维护债。

## Conditions
启动前必须完成：MVP 与语义契约签字；唯一状态机落地；三类故障注入；三次干净环境全链复现；真机构建及黄金业务流通过。任一失败即停在切片阶段，不扩展收藏、统计或通用平台。

**校准问题：**状态一致性、幂等、回滚和可观测性属于架构敏感；成语准确性、搜索相关性与 MVP 价值属于领域敏感，必须由产品、内容专家和真实测试证据裁决。

### [SoftwareDeveloper]

## Position
**Conditional — 有条件通过**：仅允许启动“离线数据→搜索→详情→重启恢复”的最小纵向切片；启动前必须证明状态、数据、构建证据可追踪且可恢复。

## Mandatory Domain-Risk Scan
代码看似正确仍可能静默错误：
1. 成语 ID、规范词形、异体字或重复项漂移，导致搜索、详情、收藏错配。
2. 数据版本与应用版本不匹配，迁移后丢失或串联用户状态。
3. `.ralph` 状态显示成功，但引用旧 commit、旧产物或旧报告。
4. 离线搜索结果“有返回”但排序、匹配范围或数据完整度不符合规格。
5. 中断恢复重复执行非幂等步骤，覆盖正确产物。

## Reasoning
不要先重构 HOS-Ralph；建立一个版本化 `run-manifest`，绑定 `runId、requirementId、commit、datasetHash、toolchain、artifactHash、evidence`，并令 `phase_state.json` 成为唯一阶段权威。其他状态文件是派生信息，禁止反向推进阶段。

AI 只能提出变更和运行检查，不能修改规格、删除失败测试或签发 PASS。门禁顺序固定为：数据契约→静态检查→干净构建→业务 E2E→重启/离线验证→真机证据。

简单化的代价：V6 暂不覆盖收藏、题库、统计及通用编排；接受功能范围不足，由产品负责人确认。暂不建设数据库式事件系统，接受有限审计能力，由框架维护者通过 manifest 和日志检测。

发现数据或引擎缺陷时必须修复身份模型、写入协议或状态转换根因，不接受仅重跑、清状态或针对单 fixture 打补丁。

## Key Concerns
1. 多状态文件与证据未绑定，容易“假完成”。
2. 数据身份、迁移和离线语义尚非一等契约。
3. Node/DevEco/HarmonyOS 版本未锁定，干净构建不可复现。

## Structured Rubric
| 维度 | 权重 | 当前 |
|---|---:|---:|
| 实现可行性 | 30% | 22 |
| 领域/统计正确性 | 25% | 12 |
| 数据完整性/契约 | 30% | 13 |
| 运行可观测性 | 15% | 8 |
**总分：55/100，未达启动线 80。**

## Silent Failure Scenario
- **Condition**：恢复时复用旧数据集产物。
- **Impact**：测试通过但用户看到错误成语或详情。
- **Detection**：启动、测试及报告共同校验 `datasetHash + artifactHash + commit`。
- **Mitigation**：哈希不一致立即失效产物，从最后已提交检查点重建；状态采用临时文件、原子重命名和版本校验。

## Conditions
1. 冻结 MVP、数据身份规则及可执行验收标准。
2. 落地单一状态权威和不可变运行清单。
3. 锁定工具链，并完成三次干净构建。
4. 通过编译失败、进程中断、状态损坏三类恢复演练。
5. 真机验证离线搜索、详情和重启一致性。

## Final Recommendation
- **Verdict**：**CONDITIONAL PASS**
- **Conditions**：以上五项全部满足后才开放 AI 长循环。
- **Evidence**：哈希绑定报告、E2E 结果、真机记录、恢复演练日志。
- **Risks**：未满足任一项即可能再次停滞或产生不可察觉的错误交付。

### [ProductManager]

## Position
**Build a smaller version——仅批准 Idiom‑V6“启动资格切片”，通过前不得开启自主长循环或完整功能开发。**

## Value Assessment
核心用户价值不是再造一套 AI 编排平台，而是证明 HOS‑Ralph 能稳定交付并恢复一个真实离线 App。冻结唯一纵向切片：**内置成语数据 → 首页搜索 → 详情展示 → 进程重启后结果一致**。收藏、题库、统计、数据迁移平台及通用编排增强全部移出 V6 启动范围。

接受其他委员指出的关键风险：现有框架测试不能证明业务正确；多个状态文件、非原子写入和旧证据复用可能制造“假完成”。但不应因此全面重构，应只补齐该切片所需契约。

## Effort Estimate
**Medium。**复用现有 loop、check-engine 和验证设施，仅增加：

1. 版本化 MVP 规格及稳定需求 ID；
2. 单一运行清单，明确 `.ralph/phase_state.json` 为阶段权威；
3. 原子状态写入、检查点、幂等恢复及证据与运行 ID/产物哈希绑定；
4. 业务级离线搜索与重启验证；
5. 构建中断、状态损坏、验证中断三类恢复演练。

不新增复杂多代理调度、通用工作流 DSL 或大规模规则体系。

## Success Criteria
启动评审边界必须可客观关闭：

- 锁定 Node、HarmonyOS SDK、hvigor、依赖及成语数据版本；
- 干净环境中连续 **3 次**完成：静态门禁零错误、真实构建成功、黄金业务流程通过；
- 三类故障注入均能从最近有效检查点恢复，无重复副作用、死循环或旧证据误用；
- AI 无权降低规格、删除失败测试或自行判定验收；
- 每项 MVP 需求可追踪至任务、代码、测试和带哈希产物。

任一条件失败即暂停，不扩展功能。

## Opportunity Cost
该门禁会推迟收藏、题库、统计和 UI 精修，但代价可控；若先建设完整协同体系，将再次消耗周期于框架完善，却仍无法证明第六次能交付。

### [QaTester]

## Position
**Approve with test requirements — 仅批准冻结的 MVP 纵向切片与门禁建设；下列阻断项通过前，禁止自主长循环和功能扩展。**

## Positive Validation
现有 `loop.js`、集中式 `.ralph/` 状态、97 条规则、故障注入与追踪测试提供了可复用基础；“本地数据→搜索→详情→重启恢复”是合理最小验收链，应保留，避免重构整个平台。

## Testability Assessment
- **P0｜全局｜契约根因**：需求模板未定义成语数据身份、搜索语义、持久化及“不适用”审批规则，无法从需求 ID 追踪到测试与证据。
- **P0｜全局｜架构根因**：多个状态文件存在双重权威；未证明原子提交、状态/产物一致性、幂等重试和损坏恢复。
- **P1｜局部→全局｜环境根因**：AI、视觉服务和 HarmonyOS 工具链存在非确定性，缺少固定版本、mock、超时及可重放 fixture。

## Systemic Architecture and Interaction Risks
状态机、AI 编排、构建产物和验收报告若无统一 `runId/taskId/specHash/artifactHash`，重启后可能复用旧证据并产生“假完成”。AI 不得修改规格、测试或门禁，也不得写入 PASS；验收器必须独立。需要定义合法迁移、重试预算、终止态及人工恢复入口。

## Edge Case Risks
1. **P0｜全局｜状态模型**：构建成功但状态写入中断，重启后重复执行或误判完成。  
2. **P0｜全局｜数据契约**：空库、重复成语、损坏/升级数据导致搜索静默缺失。  
3. **P1｜局部｜恢复策略**：CLI 超时、磁盘满、进程被杀、视觉服务不可用造成死循环。  
4. **P1｜局部｜业务语义**：空查询、生僻字、模糊匹配、快速重复操作结果不一致。

## Required Test Coverage
- 状态迁移表的模型测试；每个提交点执行 kill、磁盘满、状态截断和旧证据注入。
- 黄金数据集验证精确/模糊/空搜索、详情一致性、重启持久化和数据迁移。
- 锁定 Node、SDK、hvigor、依赖及数据哈希；干净环境连续三次构建产物与证据链一致。
- Mock AI/视觉服务覆盖超时、乱码、部分响应；真实设备完成冷启动、离线、重启 E2E。
- 8–12 小时无人值守 soak，验证重试上限、无进展检测、可恢复终止。
- 对门禁自身做 mutation/负向测试，证明坏产物不能通过。

## Verification Gaps
尚未验证真实项目构建、真机离线链、状态原子性、依赖可复现及长期收敛。任一失败预计造成 **1–5 天排障或第六次重启**；旧证据误验收可能造成整版返工。

## Balanced Scorecard
正确性 **2/5**；完整性 **2/5**；鲁棒性 **1/5**；运营适配 **2/5**；战略一致性 **4/5**。满足上述 P0 后方可进入受限实现阶段。

### [TheOpponent]

## Position
**Flawed but salvageable / Reject 当前启动。**相对当前系统与“不启动”，受控完成一个纵向切片是净改进；开放 AI 长循环则会扩大第六次失败成本。

## Existing Mitigations
已有 `loop.js`、集中 `.ralph/` 状态、97 条规则、故障注入、conformance、行为断言及构建门禁，降低了明显代码错误；但现有证据主要验证**框架 fixture**，不能外推为 Idiom‑V6 业务闭环。

评分：`Severity=影响×可能性×可检测性×(1-现有缓解)`，各项1–5、缓解0–1，≥40才阻断。

## Critical Flaws

### Blocking Flaws
1. **状态权威仍未被证明**：声明 `phase_state.json` 唯一权威，却同时保留 `state.json/build_plan/fix_errors/context`；未定义原子提交、版本迁移和冲突裁决。断电可出现“阶段已完成、产物未落盘”。  
   S=5×4×4×0.8=64；修复成本中；**Repair**。

2. **验收基准不独立**：AI可生成规格、代码和测试，形成自证闭环；截图、三次成功运行也可能稳定复现同一错误。  
   S=5×4×4×0.8=64；成本低；**Repair**：冻结人工黄金数据与预期结果，验证器只读且 AI 不得修改。

3. **业务证据缺失**：现有 fixture 的“至少一个可点击元素”等弱断言，即使全部通过，也不证明成语准确、离线搜索、重启持久化或迁移正确。因此经验性“测试改善”未被否认，而是**与目标结果不具构念对应性**，不能支持启动结论。  
   S=5×5×4×0.8=80；成本中；**Replace**通用 fixture 为业务验收集。

### Non-Blocking Concerns
工具链仅约束 Node≥16，未锁定 Node、Hvigor、SDK、依赖及数据哈希。S=4×3×3×0.7=25.2；成本低；**Repair**。模板含网络、下拉刷新等离线 App 无关项，易污染范围；成本低，**Accept/裁剪监控**。

## Unstated Assumptions
CLI 真能覆盖目标设备构建部署；成语数据源合法且正确；“恢复”不会重复执行破坏性步骤；所谓 ground truth 不是另一份 AI 输出。

## Required Mitigations / Minimum Viable Fix
只允许 MVP：固定数据→搜索→详情→重启一致。锁定工具链与数据哈希；实现带 `runId/schemaVersion/commitId` 的原子状态提交；注入“写状态前、构建后、验证中”三类故障；在干净环境完成一次构建及一次真实设备验收。失败即停止，不要求先重构全平台。

## Residual Risks
设备差异、数据语义遗漏及长循环漂移仍需监控，三次重复成功不能消除系统性错误。

## Final Verdict
**Approve with Conditions**：仅批准上述最小切片与恢复演练；未通过独立业务门禁前，拒绝全面启动 Idiom‑V6。

## Round 3

### [SystemArchitect]

## Position
**Conditional — 仅批准“离线数据→搜索→详情→重启恢复”的启动资格切片；在独立门禁和恢复演练通过前，禁止 AI 自主长循环及功能扩展。**

## Reasoning

| 评估项 | 架构判断 | Domain Correctness / Evidence |
|---|---|---|
| 需求与数据契约 | 建立版本化 `product-spec`、`idiom-schema` 和 `run-manifest`；数据契约必须包含字段语义、规范化、唯一键、排序及迁移规则，而非只有类型。 | **领域假设**：内置数据准确且搜索语义符合用户预期。本人不具备成语内容权威性；须由内容专家签署黄金数据。错释义、错出处、同义查询失败即可证伪。 |
| 编排与状态机 | `.ralph/phase_state.json` 应为唯一状态权威；其他文件只能是派生视图。状态提交采用临时文件、原子替换、版本号和产物哈希；阶段必须幂等。 | 现有目录与测试名称只证明能力入口存在，不证明真实 App 已端到端收敛。应以故障注入、事件轨迹和重放结果验证。 |
| 完成与反馈 | AI 不能修改验收基线或自批完成。独立验证器按 `runId + specHash + sourceHash + dataHash + buildHash` 验收；失败写入结构化 failure ledger，并进入下一轮计划。 | 完成证据必须包括干净构建、离线搜索黄金用例、重启一致性及真机结果；旧报告或仅截图不得复用。 |

相比当前成熟度，全面重构编排平台收益不足、债务过高；最小切片能以可逆改动验证核心机制。

## Key Concerns
1. **P0：伪完成**——AI 同时生成需求、实现和测试，形成自证闭环。  
2. **P0：状态与产物分裂**——崩溃、重复执行或旧证据复用导致错误推进。  
3. **P1：模板语义失配**——联网、刷新、权限等通用模板污染纯离线需求。

## Conditions

| 故障场景 | 必须行为 | 验收证据 |
|---|---|---|
| 部分执行/崩溃 | 从最后提交点恢复；未提交产物隔离 | 各阶段注入中断后结果一致 |
| 重复执行 | 幂等或按执行键去重 | 连续重放无重复数据、无越级 |
| 部署回滚 | 代码、数据、状态模式兼容回退 | 回滚后可启动、查询且状态可解释 |

启动条件：锁定工具链和哈希；三次干净环境构建；黄金数据、离线/重启 E2E、故障注入和回滚全部通过。

**反事实**：若测试或 AI 生成信号过拟合，本建议仍成立，因为架构依赖独立黄金门禁；若门禁也由同一 AI 生成，则不成立。

**校准问题**：状态权威、幂等、回滚和证据绑定属于架构敏感；成语准确性、搜索预期及 MVP 取舍属于领域敏感。

### [SoftwareDeveloper]

## Position
**Conditional** — 仅批准“离线成语数据→搜索→详情→重启恢复”的启动资格切片；条件满足前禁止 AI 自主长循环及功能扩展。

## Mandatory Domain-Risk Scan
代码看似正确仍可能静默出错：

1. 成语同名、异体字或错误释义被错误去重；必须定义稳定 `idiomId`、规范字形、来源与版本。
2. 搜索结果“有返回”但语义错误，如拼音、多音字、首字母、繁简及排序规则不一致。
3. 数据升级后收藏引用错位或丢失，即使 UI、编译和测试均通过。
4. 旧截图、旧 APK/HAP 或旧报告被当前运行复用，造成假完成。
5. 状态显示 `VERIFIED`，但产物、数据哈希与验证证据不属于同一 run。

## Reasoning
现有测试体系丰富，但主要证明框架规则存在，不证明 Idiom‑V6 业务正确。应系统性修复状态和证据模型，而非继续给局部脚本打补丁：

- `phase_state.json` 作为唯一状态权威；其余文件为派生视图。
- 增加不可变 `run-manifest`，绑定 runId、需求版本、Git SHA、数据哈希、工具链版本、产物哈希和验证报告。
- 状态写入采用临时文件、原子替换、提交点与 schema 迁移；每阶段幂等且可重放。
- AI 可生成实现，但不得修改已批准规格、黄金数据、门禁或自行签发通过。
- 预计 **3–5 个开发日、约 800–1500 行代码/测试、2 个核心抽象**：RunManifest 与 PhaseCommit。若继续建设通用工作流平台，复杂度会失控。

API 应保持单入口：`ralph loop --project --run-id`、`ralph resume --run-id`、`ralph verify --run-id`；拒绝隐式选择“最近一次运行”。

**简化取舍：**首阶段不支持云同步、复杂收藏迁移和全量模糊检索；接受功能范围缩小，不接受数据身份、离线性或恢复正确性降低。产品负责人接受范围，独立 QA 检测风险。

## Structured Rubric

| 维度 | 权重 | 当前评分 | 通过要求 |
|---|---:|---:|---|
| 实现可行性 | 30% | 22 | 单状态权威、幂等恢复 |
| 领域/统计正确性 | 25% | 12 | 黄金数据与搜索语义测试 |
| 数据完整性/契约 | 25% | 10 | 稳定身份、版本迁移、哈希绑定 |
| 运维可观测性 | 20% | 11 | runId 日志、阶段耗时、失败分类 |
| **总计** | **100%** | **55** | **≥80 且无 P0** |

## Silent Failure Scenario
- **Condition：**崩溃发生在产物生成后、状态提交前，恢复时又读取旧报告。  
- **Impact：**错误产物被标记通过或重复修改。  
- **Detection：**校验 manifest 中 runId、输入/产物/报告哈希及提交序号。  
- **Mitigation：**两阶段阶段提交、原子替换、证据不匹配立即 fail-closed，并执行故障注入。

## Key Concerns
1. 多状态文件与证据未绑定导致假完成。
2. 数据身份和迁移被当作格式问题，而非业务正确性。
3. AI 同时生产规格、代码和验收，形成自证闭环。

## Conditions
1. 冻结 MVP 规格、黄金数据及搜索语义。
2. 完成单一状态权威、原子提交、manifest 和迁移测试。
3. 锁定 Node、DevEco、SDK、依赖及数据哈希。
4. 三次干净环境构建成功，并通过真机离线、重启、升级验证。
5. 在“生成后/构建中/验证后”三个故障点完成恢复演练。
6. 独立验证器证明篡改 runId、哈希或报告时门禁必定失败。

## Final Recommendation
- **Verdict：**受控启动资格切片。
- **Conditions：**上述六项全部满足。
- **Evidence：**当前仅有框架测试和 fixture，尚无足够业务及恢复证据。
- **Risks：**静默数据错误、旧证据复用、状态分裂、不可复现构建。

**最终裁决：CONDITIONAL PASS（附 6 项前置条件）。**

### [ProductManager]

## Position
**Build a smaller version：仅批准 Idiom‑V6 的“启动资格切片”，暂不开放自主长循环、全功能开发或 HOS‑Ralph 协同体系重构。**

## Value Assessment
用户价值是验证最核心承诺：无网络仍能查成语、查看详情，重启后数据和用户状态不丢失；项目价值是证明 HOS‑Ralph 能从需求生成可验收产物，而非再次停滞或伪完成。该切片覆盖离线数据、首页搜索、详情、最小收藏/状态恢复和构建验证，足以暴露前五次失败的主要原因，价值高于继续堆叠 AI 编排能力。

必须吸收评审中的关键约束：冻结版本化需求与人工黄金数据；明确单一权威状态、原子提交、检查点、幂等恢复和旧证据隔离；AI 不得修改规格、删除测试或自我批准。现有多状态文件、通用模板和 fixture 只能作为实现基础，不能当作业务验收证据。

## Effort Estimate
**Medium。**不要求重写框架，但需补齐业务契约、`run-manifest`/状态版本、原子恢复、可重放 Mock AI、离线真机 E2E、故障注入及独立验收器。若发现必须全面改造编排器，立即缩小范围或暂停，而不是扩大项目。

## Success Criteria
满足以下全部条件才算“启动资格通过”：

1. 需求→数据→代码→测试→构建产物→报告可追踪，数据哈希和工具链版本锁定。  
2. 干净环境连续 **3 次**构建并通过静态检查、业务测试和离线运行。  
3. 真机验证搜索、详情、收藏/状态持久化及重启后一致性。  
4. 注入进程中断、状态损坏、重复执行三类故障后，可恢复、不中报假完成且不复用旧证据。  
5. 所有门禁由独立验证器执行；任一 P0 失败即停止扩展。

## Opportunity Cost
暂不建设通用 AI 自主循环、多 App 抽象、复杂视觉编排、迁移体系和额外功能页面；这些投入必须等最小切片连续稳定交付后再评估。

### [QaTester]

## Position
**附测试要求批准**：仅启动“离线数据→搜索→详情→重启恢复”的资格切片；P0 门禁通过前，禁止 AI 自主长循环、功能扩展及自我验收。

## Positive Validation
现有 `test:all`、故障注入、conformance、trace-graph、质量门禁及 CLI 构建入口应保留；规格模板提供了 Given/When/Then 基础。各方已收敛到最小纵向切片、独立验收和可恢复执行，方向合理。

## Testability Assessment
- **P0｜全局｜架构根因**：`.ralph/` 多状态文件尚无唯一权威、事务边界和状态迁移契约，无法确定崩溃后应重试、回滚还是推进。
- **P0｜全局｜治理根因**：若 AI 可同时修改规格、实现、测试和判定结果，形成不可独立验证的自证闭环。
- **P1｜全局｜环境根因**：Node 仅声明 `>=16`，未证明 DevEco/Hvigor/SDK、依赖及数据版本锁定，干净构建不可复现。
- **P1｜局部→全局｜测试设计根因**：现有 fixture 的“至少一个可点击元素”等弱断言不能证明成语准确性、搜索语义或持久化正确性。

## Systemic Architecture and Interaction Risks
状态、产物和验证报告若非同一 `run-id/spec-hash/data-hash/toolchain-hash` 原子提交，旧证据可能批准新构建。AI 超时、视觉服务失败、构建中断与重试相互作用可能造成重复修改、跳阶段或无限循环。必须定义状态图、非法迁移、重试预算、人工接管及终态。

## Edge Case Risks
1. **P0｜全局｜状态模型**：写状态后产物未落盘，重启误判完成。  
2. **P0｜全局｜数据契约**：同形异音、空白/标点、罕见字及重复 ID 导致静默错搜。  
3. **P1｜全局｜恢复策略**：测试/LLM/构建持续失败触发无界重试。  
4. **P1｜局部｜持久化**：升级、损坏、低存储或强杀后收藏/历史丢失。  

## Verification Gaps
未验证真实工具链干净构建、真机完全断网、进程强杀/断电、状态损坏、数据迁移、8–12 小时无人值守、门禁自身负向测试。假设失败成本：**高**——第六次停滞、错误内容发布或无法恢复，预计数天至数周返工。

## Required Test Coverage
1. 模型化状态迁移测试及每个提交点故障注入；验证幂等、原子写、损坏恢复和重试上限。  
2. 人工冻结黄金成语集；覆盖精确/模糊/无结果/Unicode/重复项及内容校验。  
3. Mock LLM 的超时、限流、畸形输出、重复响应与可重放测试。  
4. 锁定工具链后，空缓存连续三次构建；报告绑定全部哈希。  
5. 真机断网 E2E：安装、搜索、详情、强杀、重启、升级迁移。  
6. 对门禁注入旧报告、篡改哈希、弱断言和失败测试，确认其必须拒绝。

## Balanced Scorecard
正确性 **2/5**；完整性 **2/5**；健壮性 **1/5**；运营适配 **1/5**；战略一致性 **4/5**。方向正确，但端到端恢复证据尚不足。

### [TheOpponent]

## Position
**有缺陷但可挽救；相对当前系统，批准“受控 MVP 资格切片”是净改进，但拒绝直接启动自主长循环和功能扩展。**

## 已有缓解
现有 `check-engine`、多项故障/一致性/追踪测试、阶段状态文件、规格模板及 CLI 构建门禁，能降低框架级回归风险；但它们主要证明“规则和脚本存在”，不能证明 Idiom-V6 的离线业务闭环。

## Blocking Flaws

1. **业务真值未建立**：fixture 的断言偏页面结构，不能证明成语释义、拼音、出处、搜索边界和数据完整性。  
   影响4 × 可能性4 × 可检测性4 × (1-现有缓解0.2)=**51.2，高**；成本：中。  
   **修复而非替换**：人工批准黄金数据集、版本与哈希，加入业务断言和坏数据负向测试。

2. **状态—产物提交协议未证明**：`phase_state.json` 等文件即使指定为权威，也没有证据证明原子写入、崩溃恢复、版本迁移、重复执行和旧证据隔离。  
   影响5 × 可能性4 × 可检测性4 × 0.8=**64，高**；成本：中高。  
   **修复**：单一 `run-manifest`，事务式 checkpoint（临时文件、fsync/rename、generation、输入/输出哈希），故障注入后可重放。

3. **AI 自证闭环**：同一 AI 可能生成需求、代码、测试和“通过”报告，现有门禁无法保证验收独立性。  
   影响5 × 可能性3 × 可检测性5 × 0.8=**60，高**；成本：中。  
   **修复**：AI 不得修改黄金规格、测试或批准结果；独立 verifier 使用只读输入和固定 fixture。

## Non-Blocking Concerns
工具链版本、真机环境和视觉服务尚未锁定（影响4、可能性3、可检测性3、缓解0.3，约25）；模板仍含联网/通用交互假设；长时间运行和迁移测试不足。均应**修复并监控**，不必先重构框架。

## Residual Risks
即使观察到既有测试通过，也只能说明框架回归改善，不能推翻上述结论：测试未覆盖真实成语业务、断电窗口和独立验收，因此不能外推到 Idiom-V6。

## Required Mitigations / Minimum Viable Fix
冻结 MVP：内置数据、搜索、详情、重启恢复；完成一次黄金流程、三次干净构建、真机离线/重启/断电模拟/损坏状态恢复，并验证旧证据拒绝、重复执行幂等、全链路追踪。失败即停，不自动修规格。

## Final Verdict
**Approve with Conditions**，相对当前系统仅批准上述纵向切片；未满足全部验收条件前，**不启动自主长循环**。

## Synthesis


