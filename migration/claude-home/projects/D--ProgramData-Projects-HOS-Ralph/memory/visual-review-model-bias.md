---
name: visual-review-model-bias
description: 视觉审查模型误判模式 + 3轮校准结果 — 77%→43%→0% ERROR
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 9444e45f-4414-4429-bd9d-f17285d7c2e7
  modified: 2026-09-08T13:58:52.485Z
---

# 视觉审查模型误判 + 校准历程（2026-07-16）

## 三轮校准结果

| 指标 | 校准前 | 第1次校准 | 第2次校准 |
|------|--------|----------|----------|
| 总问题 | 28 | 121 | 39 |
| ERROR | 13 | 30 | **0** |
| WARN | 5 | 44 | 9 |
| INFO | 4 | 46 | 30 |
| 状态 | FAIL | FAIL | **PASS** |
| 误判率 | 77% | 43% | **0%** |

## 三处关键改进（commit b3f77a7）

1. **页面匹配约束** — 截图与原型图不匹配时报 INFO mapping-error，不报 ERROR
2. **答题页面特殊规则** — 红/绿边框标识对错是正常交互，不是品牌色违规
3. **review.js issue rule 字段** — 从 type 继承，便于按规则过滤

## 4 类已知误判模式（全部已解决）

1. 配色方案幻觉 — designNotes.palette 声明浅色主题 ✅
2. 截图-原型图映射错误 — prompt 指示报 INFO ✅
3. 答题状态颜色误判 — prompt + designNotes 声明正常交互 ✅
4. 内容存在性误判 — prompt 约束中文渲染差异不算缺失 ✅

## 架构说明

review.js **不硬编码任何模型 ID 或 API URL**。所有配置由 cc-switch 通过环境变量注入：
- `MAAS_API_URL` — API 地址
- `MAAS_API_KEY` — 认证密钥
- `MAAS_MODEL` — 视觉模型 ID（cc-switch 为 sonnet 角色配置）

**Why:** 模型切换决策权在 cc-switch，不在视觉审查工具。参见 [[visual-review-toolchain-status]]

## MaaS API 连接

- API 地址: `MAAS_API_URL` 环境变量（cc-switch 设置）
- 模型: `MAAS_MODEL` 环境变量（cc-switch 为视觉角色设置）
- 认证: `MAAS_API_KEY`（cc-switch 配置）
- 命令: `node review.js --project <path> --backend maas`（环境变量由 cc-switch 预注入）

**Why:** 误判率从 77% 降到 0%，视觉审查终于可用于自动化流程
**How to apply:** 每次视觉审查前确认 designNotes.palette 和 keyCopy 完整；审查后对 mapping-error 类 INFO 不进入修复队列

## V6 补充（2026-09-07 取证澄清）

77%→0% 的校准是 V5 时期（07-04/07-16）完成的；Idiom-V6 实测（cc-switch 网关 27190 条日志取证）doubao-seed-2.0-lite 被真实调用 310 次全 200、0 失败（V6 窗口 08-27~09-06 共 100 次 + 08-26 修复验证日 107 次 + V5 期与后续其余），仅 2 个可解释反例（规则上下文盲区 catdim-3 + home 输出偶发不可解析）——**该模型视觉能力基本胜任，勿再引用"77% 误判"质疑 V6 视觉结论**。V6 视觉链路的真问题是链路配置可靠性（路由假象/逃生门配额/raw 不落盘），见 [[toolchain-evaluation-idiom-v6]] P0-1。

## glm-5.3-flash 接任视觉槽的三处陷阱（2026-09-07 canary 实测）

1. **thinking 型模型**：先烧输出预算再吐 text，maxTokens 64 全被 thinking 吃光 → text 空，request `|| data` 兜底会把原始 JSON 伪装成"响应文本"——空响应必须 failover 而非兜底
2. **探测 prompt 不得含颜色示例**（'如"红色"'）：text-only 模型复述示例即可骗过探测——PROBE_PROMPT 已去泄漏，test 锁住
3. **usage 只计文本 token**：glm 型 input_tokens 不含图片 token（实测 48≈纯 prompt），input 指纹下限校验对 glm 型必须关闭（默认 0）；doubao 型 usage 含图片 token 可设 2000
输出预算需 thinking 余量：probe 512 / 评审 8192；stop_reason=max_tokens 是截断信号。修复见 commit 030bd74（P0-1）。

## glm-5.3flash 多模态能力确认（2026-09-08 用户裁定）

用户确认：**当前 glm-5.3flash 具备多模态能力——编程与视觉审查皆可胜任**。即当前模型池单模型即可双角色（编程会话 + MAAS_MODEL 视觉槽），无需按端点分流到不同模型；此前 P1-1① 的"flash 撑不住"裁定是上下文溢出（38.6KB 瘦身 prompt）而非多模态能力缺失。
