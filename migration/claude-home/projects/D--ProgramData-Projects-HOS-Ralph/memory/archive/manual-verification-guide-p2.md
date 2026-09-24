---
name: manual-verification-guide-p2
description: P0-P2 加固完成后的人工集中验证流程（4 阶段引导）— 用户需要时调出使用
metadata: 
  node_type: memory
  type: project
  originSessionId: 27f776c4-3ce5-4573-8d69-68a37c42e772
  modified: 2026-08-08T02:06:58.425Z
---

P0/P1/P2 全部闭环（2026-08-08，P2-4 提交 020038a）后的人工集中验证引导。目的：确认承诺在真实运行中兑现 + 产出走查证据决定 P1-6/P2-7 是否激活。

**关键认知**：代码已闭环，人工验证不是放行阻塞，是置信度检查 + deferred 项触发器。P1-6（ground-truth）/ P2-7（TUI/Web）是设计性挂起，等走查证据证明需要才构建。

## 阶段 1：框架自测（30 秒，无需 App）
```bash
npm run test:all                    # 应 exit 0
node tools/verify-known-fixes.js    # 应 "27 项全部有效"
node tools/preflight/index.js --project .  # 框架门禁
```
预期：前两个全绿。preflight 报 3 个 ❌（PROMPT.md / app.json5 / entry module）= **预期**，因 `.` 是框架仓库非 HarmonyOS App。框架门禁（trace-graph / causal-chains / quality-gate / fault-injection / consistency-gate / symptom-gate / behavioral-assert / quality-dashboard / ralph-conformance / failure-baseline）应全 ✅。

## 阶段 2：走查脚本（P0-G，2-3 分钟）
```bash
node tools/operator-walkthrough/walkthrough.js --project .
```
8 项自动（W-01~W-08 跑真实门禁）+ 3 项人工（W-M1 睡眠/断电、W-M2 过期 key、W-M3 磁盘满/杀软）。产出 `.ralph/walkthrough-obstacles.md`。自动项应全 PASS（W-04 在框架仓库可能 NO DATA 属正常）。**此步是 P1-6/P2-7 激活的关键证据来源。**

## 阶段 3：真实 App 验证
```bash
node tools/preflight/index.js --project "D:\Projects\你的App"   # 3a 此时应 0 FAIL
node engine/loop.js --project "D:\Projects\你的App" --max-iterations 1   # 3b 观察各门禁兑现
node tools/operator-walkthrough/walkthrough.js --project "D:\Projects\你的App"  # 3c W-04 症状门禁才有意义
```
重点观察：quality-gate 是否 record、failure-ledger 是否有数据、failure-baseline 是否签名校验通过、trace-graph 门禁是否 PASS。

## 阶段 4：P2-4 新能力手验
```bash
node tools/check-engine/index.js trace --project "App" --symptom entry/src/main/ets/Index.ets
node tools/check-engine/index.js trace --project "App" --report "App\verification-reports\check-engine.json"
node tools/check-engine/index.js trace --project "App" --symptom Index.ets --confirm components/HdsTabs.ets --by "BenH"  # 谨慎：改 concern-registry.json
```
4a 看候选根排序直觉、4b 看同根聚合、4c 确认后 registry 多一条 CC-003 confirmed。

## 验证结果处置
- 全绿 → P1-6/P2-7 保持 deferred，P0-P2 收口
- 自动项 FAIL → 复现步骤贴回，我来修
- 走查证明终端表面不足 → 激活 P2-7
- 走查证明需要 ground-truth → 激活 P1-6

## 项目选择（阶段 3）
优先：**之前迭代失败的项目**（P0-P2 全是失败路径加固，这才是核心证明）；其次 **V5 已收敛项目**（回归证明不倒退）；空白项目价值最低（只测 greenfield 生成，非本次重点）。失败项目有旧 `.ralph/` / `verification-reports/` 属正常，可清空 `.ralph/` 后跑干净，或保留测 P2-3 旧格式迁移（missing-signature WARN 设计可迁移）。相关：[[framework-hardening-p2-5-2026-08]]、[[ai-execution-protocol-plan-2026-08]]
