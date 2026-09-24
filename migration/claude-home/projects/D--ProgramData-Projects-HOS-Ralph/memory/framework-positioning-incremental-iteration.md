---
name: framework-positioning-incremental-iteration
description: 用户裁定框架定位：自动化迭代已有 App（打磨是常态），禁止造新 App 做机制实验；API 不锁定单一平台渠道
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 8a6c4784-5aeb-4491-976b-806ffa9a95b1
  modified: 2026-09-08T00:48:36.406Z
---

用户裁定（2026-09-08，P1 机制实弹验证载体选择时）：

1. **HOS-Ralph 框架定位 = 自动化迭代已有 App**。一个 App 除首次开发外，后续有大量细节打磨需求——打磨/增量迭代才是框架的常态场景。**禁止为验证框架机制而造新 App 做实验**（当日曾 init 了 PomoFocus 实验项目，被用户纠正停止；目录 D:\ProgramData\Projects\PomoFocus 为 init 脚手架残留，无用户数据，可删）。若框架能力偏离此定位（如完结态项目重启循环的路径不通），必须全盘修改框架。
2. **实弹验证载体 = Idiom-V6 增量打磨**：T046 重启（[!]→[ ]）+ 新增 T056/T057/T058 打磨任务（评估报告 §2.3 遗留），skeleton 阶段续跑。
3. **MaaS/API 硬约束：不得锁定单一平台渠道**（用户强调过多次）。cc-switch 网关映射是渠道切换的运维入口；框架侧禁止硬编码供应商/端点。已写入评估报告 §七 P4 行。

**Why**: 实验性新项目消耗额度且偏离框架核心价值——打磨已有 App 的能力未经真实验证前，框架的迭代定位就是不完整的。
**How to apply**: 任何"启动一轮迭代验证"的请求，载体一律选用户现存的 App 项目（Idiom-V6 等）做增量任务；框架缺口按实弹发现修复。完结态项目重启循环的手工步骤：清 phase_state.json blocked + 重置 state.json iteration/phaseIterations + build_plan 追加任务 + [!] 任务人工重置为 [ ]（skeleton 不拾取 [!]，_getNextTaskDescription 只匹配 `- [ ] `）。相关 [[toolchain-evaluation-p0-progress]] [[idiom-v6-loop-status]]
