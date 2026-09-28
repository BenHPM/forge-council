---
name: idiom-v6-loop-death-cause-and-model-retro
description: 2026-09-25 复盘取证：V6 自动循环真正的死因是 ground-truth-fail 连败 15 轮（不是限流）；限流是过程性且已被引擎吸收；flash 模型的能力瓶颈已被定为「上下文溢出」而非推理不足
metadata: 
  node_type: memory
  type: project
  originSessionId: 872de35e-d394-441d-9fae-ca05b8961cd5
  modified: 2026-09-26T14:49:07.229Z
---

用户 2026-09-25 问「用 DeepSeek V4.1flash / GLM5.3flash 会不会还因为上下文而无法落地」。取证后**前提要改**：

**V6 循环真正的终点**（`D:\ProgramData\Projects\Idiom-V6\.ralph\exit-report.reported.json`）：
`kind=blocked-verification-limit`，2026-09-13T01:53Z，polish 阶段**15/15 轮**仍未通过验证，
全局迭代 65/70，WIP `f022c5c`。最刺眼的证据是 `run-manifest.json` 最后 14 条（迭代 52–65）
**全部** `verifyPassed:false`，`passGateReason:"ground-truth-fail"` —— 即 **AI 每轮都声称完成、
ground-truth 每轮都不认**。所以"落地不了"的真身是**完成度自评过高**，不是 API 断线。

**限流是过程性的、且已被引擎吸收**（当年 opus 槽 429×939 / 402×67 / 503×125）：
429 → 睡到 reset 重试**不烧轮**；402 → 立即 BLOCKED（不自愈）；503 → 走崩溃阈值。
代价是**轮次**：26 轮里 10 轮空转（38.5%），claudeCrashes=26（末次 category=timeout，7200s）。
本机 cc-switch 代理库独立复核（窗口 08-26→09-25）：`claude-opus-4-8` 1354 次**全失败**、
`claude-haiku-4-5` 873 次**全失败**，而 `glm-5.3` 4886 / `glm-5-3-flash` 14279 /
`deepseek-v4.1-flash` 16831 次**失败数 0**；95 个踩 429 的会话里 **56 个同会话被别的模型兜住**。

**flash 的能力瓶颈已有定论（别重新怀疑）**：`tools/experiments/p11-exp-report.json` 实测
——瘦身 prompt 38.6KB + glm-5.3-flash 精确复现 ground-truth CRITICAL（`gtCaught/gtPrecise=true`），
裁决为「**上下文溢出，非推理不足**」；用户 2026-09-08 亦已裁定 glm-5.3flash 编程+视觉皆可胜任。
**限定：n=1 正对照，只证明能力存在，不是分布可靠性证明。**

**换弱模型时真正的三个单点**：① 专家三态门 UNKNOWN 3 轮 → BLOCKED，且 `exit-report.js` 的
分类对未知 reason **默认 INFRA** ⇒ "模型太弱"会被上报成"环境故障"；② 上下文超预算时
**从尾部长砍**（`prompt-builder.js` 的按段优先截断只有注释、未实现），砍掉的恰是 handoff/验证错误；
③ 完成标记协议（只认扁平 `{"status":"complete"}` 或 `LOOP_COMPLETE`；子会话只能写 `[~]`）
——弱模型漏标记/抢标记 → 迭代照烧但永不 VERIFIED，**与 V6 的死因同形**。

**成本真身**：不是模型贵，是**每轮喂进去的上下文大**——`glm-5.3` 单月 $655.64，
385.1M 输入 / 4.2M 输出 = **平均每次请求 ≈7.9 万新输入 token**；同窗口 flash 是 6.8k / 1.5k。

**2026-09-26 二次取证（直查 cc-switch `proxy_request_logs`，窗口 08-26→09-14，裁决文档
`docs/reviews/flash-capability-verdict-2026-09-26.md`）——四条硬结论，推翻"换 flash 试试"的设想**：
① **7.9 万只是新 input，算上 cache 读真上下文是 9.1 万（flash）~15.6 万（强模型 glm-5.3）/请求**；
② **flash 早就承担了全程**：glm-5-3-flash 12,583 次 100% 成功（65% 请求），死亡窗口两个槽全包
（3,888 次），强模型死前 3 天只出现 1 次——"flash 完成不了"被否定，"强模型会不会少谎报"从未被测；
③ **限流限的是强模型配额**：429×978 的错误正文点名 `z-ai/glm-5.3`（request limit / AccountQuotaExceeded
5 小时与月度），flash 道 0 次 429；claude-\* 别名直通上游 0 成功（opus 1302 / haiku 814 全灭，
haiku 的 400×611 是 `thinking.type disabled` 参数不兼容）；④ 裁决：降本杠杆是**上下文体积**
（prompt-builder 截断未实现）与 judge 解耦 A/B，**不是换模型**。

**2026-09-26 订正（原话是错的，别再引用）**：先前写"约 25 个 provider 几乎都把四槽映射到同一模型"
——**错**。实查 21 个 claude provider：**11 个抹平、10 个真分槽**（UniVibe terra/sol、
Bailian kimi-k3、**DeepSeek: `sonnet = deepseek-v4-flash-vision-exp`** —— 正是"sonnet=视觉槽"的化石）。
准确说法：**抹不抹平取决于当前挂哪个 provider**，而"挂哪个"只在 `is_current` 那一列里。
机制是四跳、两个变量：`ANTHROPIC_DEFAULT_<槽>_MODEL`（CLI 看到的**别名**，如 `claude-opus-5[1M]`）
→ cc-switch 代理 → `..._MODEL_NAME`（**真实模型**）⇒「分级被抹平」在 CLI 侧**不可见**。

**已固化进仓库**（这条链条现在不用靠记忆）：`harness/model-routing.json`（槽的语义契约 + 轮类型→槽 +
两槽的厂商套利来历）、`tools/shared/model-routing.js`（现读 env 打「槽→别名→真实模型」+ 告警）、
`test/model-routing.test.js`（守卫：槽名在册 / 契约与 phases.json 逐条一致 / 纯函数不读真实环境）。
**换 provider 后第一件事**：`node tools/shared/model-routing.js`。

**How to apply**：判断"能不能用便宜模型跑"别看"跑没跑通"，看三个数——每轮**真上下文**
（`input_tokens + cache_read_tokens + cache_creation_tokens`，只看 input 会把 9.1 万看成 6 千）、
`passGateReason` 里 `ground-truth-fail` 占比、专家 UNKNOWN 占比（前两个已落 `.ralph/`；
退场报告现在还附 `modelRouting` 快照＝当时真实跑的是哪个模型）。
结论口径：限流类中断不会重演；上下文类大幅缓解但非零；**完成度纪律类是弱模型的主要风险**。
关联 [[new-machine-deployment-ai-led-2026-09]]（同一天的另一处取证）、[[toolchain-evaluation-idiom-v6]]、
[[visual-review-model-bias]]、[[do-small-improvements-without-asking]]。
