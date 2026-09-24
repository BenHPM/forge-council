---
name: hvigor-obfuscation-wiring
description: ArkGuard 混淆配置的真实接线语义（模块级优先 + 规则文件相对模块目录解析）；T058 已修复为模块级单一事实源并经 release 构建验证
metadata:
  node_type: memory
  type: project
  originSessionId: 592c4090-db4d-44f1-b14e-a8a15b2e59c4
  modified: 2026-09-08T09:47:03.725Z
---

ArkGuard 混淆接线的 hvigor-ohos-plugin 真实语义（源码考证 `D:\ProgramData\Huawei\DevEco Studio\tools\hvigor\hvigor-ohos-plugin\src\`）：

1. **模块级 > 工程级**：`build-mode-manager.js` 合并链中标量冲突先并入者胜——工程级 build-profile.json5 的 obfuscation 配置会被模块级压过。
2. **规则文件路径相对模块目录解析**：`obfuscation-config-resolver.js` checkObFile 用 `path.resolve(moduleDir, file)`——`./obfuscation-rules.txt` 指向 `entry/obfuscation-rules.txt`，根目录同名文件是死配置。
3. debug 构建永不混淆（`s.debuggable` 提前 return）；规则文件缺失硬失败（OBFUSCATION_FILE_LOST）。

**状态（2026-09-08 T058 已修复）**：T056 把配置写工程级 + 根目录（死配置），模块级模板版规则文件（含被禁的 property/filename 混淆）才是真实参与解析的——评审 CRITICAL。已收敛模块级单一事实源：`entry/build-profile.json5` release `enable:true` + `entry/obfuscation-rules.txt` 保守规则（仅 `-enable-toplevel-obfuscation` + `-enable-export-obfuscation`），工程级配置块与根目录文件已删除。

**验证方法（release 构建实跑实证）**：`assembleHap -p buildMode=release` → BUILD SUCCESSFUL 50.8s；`entry/build/default/outputs/default/symbol/release/entry-nameCache.json` 生成，IdentifierCache 有顶层重命名（`DatabaseService -> s34`）= 顶层/导出混淆生效，MemberMethodCache/属性名保留原值 = property 混淆未启用。

**Why:** 该配置链在编译期零报错、debug 门禁完全看不见，只有 release 实跑 nameCache 才能验证；文档声称"已生效"曾属虚假断言（L011 已修正）。
**How to apply:** 未来改混淆规则只改 `entry/obfuscation-rules.txt`（勿在工程级重复配置）；引入 HSP/HAR 多包或动态 import 时重估 `-enable-export-obfuscation` 跨包影响；release 发布前真机冒烟待办在 docs/07 L011。
