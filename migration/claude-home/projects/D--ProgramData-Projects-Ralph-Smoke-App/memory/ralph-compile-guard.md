---
name: ralph-compile-guard
description: "HOS-Ralph loop.js _quickCompileCheck 机制——guard FAIL 时真实错误在 .hvigor/outputs/build-logs/build.log，先静态核对再动手"
metadata:
  node_type: memory
  type: project
  originSessionId: 7caf05d3-71b6-4c74-a1ab-12b1f7b14f09
  modified: 2026-08-24T14:42:42.047Z
---

HOS-Ralph 的 `engine/loop.js` `_quickCompileCheck()`（在 `D:\ProgramData\Projects\HOS-Ralph`，不在本仓库）判定构建是否通过：先 `node tools/deveco-cli/index.js detect --build --json`，**但读的是 `detect.buildCli` 字段而 cli-detector 返回 `{type,path}`——字段不匹配，探测分支恒不命中**；实际总是走 fallback：执行项目根 `hvigorw.bat assembleHap --no-daemon`。两者都无/失败 → fail-safe 返回 false，记录 "compile guard failed, task reverted"（revert 仅回滚 `.ralph/build_plan.md` 任务标记，不碰源码）。

**2026-08-24 根因链完整还原**（Iteration 23）：
1. modelVersion 不一致（已修复：两处均 6.1.1）→ 之后 guard 真正跑起了 hvigor。
2. Iteration 21 的 guard 实际执行了真实构建并报 **9 条真实 ArkTS 编译错误**（TextOverflow.ellipsis 小写 ×4 / Column.stateEffect 不存在 / @kit.ArkUI 无 Curve 导出 / Index 私有方法名 pageTransition 撞 CustomComponent 基类钩子）。agent 随后修完了全部 9 条但从未被再次构建验证——Iteration 22 直接空转到 max turns。
3. 主会话 PowerShell 工具静态校验拦截一切 hvigorw.bat 直调（.\、cmd /c、& 调用符、绝对路径全被拒），Agent 无法主动构建验证；只能静态核对 build.log 错误清单 vs 当前源码。

**✅ 2026-08-24 Iteration 24 收尾确认：build.log 时间窗 2026-08-24T22:18:57~22:19:09 记录 `BUILD SUCCESSFUL in 15 s 822 ms`**——CompileArkTS/PackageHap/SignHap 全过，Iteration 21 的 9 条错误修复经真实构建验证闭环，骨架阶段编译问题清零。注意 build.log 是追加式日志：读尾部时先按时间戳分窗（旧 FAIL 段落可能残留），以最后一段 `COMPILE RESULT` / `BUILD SUCCESSFUL` 为准；日志尾部 `worker exits with exit code 1` 属 DEBUG 噪音不代表失败。

**How to apply:** 连续多轮 "compile guard failed" 时，第一动作是读 `.hvigor/outputs/build-logs/build.log` 尾部 `10505001 ArkTS Compiler Error` 段落（不是猜环境问题）；若错误清单里的文件:行号在当前源码中已是修复态，说明上轮 agent 已修完只欠验证——此时不要再重复修复或空转审查，直接收尾让下一轮 compile guard 出结果。SDK 6.1.0(23) API 坑清单见 lessons-learned.md（Ellipsis 大写 / clickEffect 替代 stateEffect / Curve 是全局枚举勿从 Kit 导入 / 方法名避开 pageTransition）。

**Why:** 项目前 16 轮因缺工程根 `hvigorw.bat` 空转；17-18 轮因 modelVersion 不一致；21 轮起因「修复后未验证 + 后续轮次误判为环境问题」继续空转；22 轮空转后 24 轮 guard 首次通过、骨架阶段收尾。见 [[deveco-build-environment]]。
