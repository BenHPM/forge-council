# 模型调用约定（JSON 提取路径）

本文档记录本仓库所有"要求模型输出结构化 JSON"的调用必须遵守的约定。
违反这些约定曾导致整个自我迭代闭环（L1 经验 → L2 校准 → L3 进化）静默失效，
修复过程与根因详见下文"背景"。

## 核心约束 1：不要发送 thinking 参数；cc-switch 上游可能强制 extended thinking

项目通过本地代理调用 Claude：

```
http://127.0.0.1:15721   (cc-switch)
```

**不要在任何调用里发送 `thinking={"type": "disabled"}`。** cc-switch 代理会
忽略它，但严格遵循 Anthropic 兼容协议的上游（实测：智谱 / 火山方舟 request-id
风格的服务）会直接 400 `InvalidParameter: thinking.type disabled is not
supported by this model`——2026-09-09 的 L2 批量校准因此 47/47 全灭。
省略该参数即是无害默认（对支持 thinking 的模型也不请求思考）。

同时，部分上游会对 sonnet 强制开启 extended thinking，复杂 prompt 会触发
超长思考（实测最高 26K 字符 ≈ 5500 token）。

### 失败模式

当 `max_tokens` 设置过小时：

1. 超长 `thinking` block 先消耗完整个预算；
2. 真正的 JSON `text` block 从未产生；
3. `extract_json()` 报 `Expecting value: line 1 column 1 (char 0)`；
4. 旧的实现会静默 fallback（如校准静默归为 `unknown`），错误被掩盖。

结果是：**所有 JSON 提取路径都表现"永远失败但看起来正常"**——元评审全 fallback、
校准全是 `unknown`、进化永远返回 None，L2/L3 看起来"死了"但没有报错。

## 规则

### R1：JSON 提取路径必须用大 `max_tokens`

所有需要模型输出 JSON 的调用（无论走 `_call_with_reliability` 还是直接
`client.messages.create`）必须设置 `max_tokens=16384`。

- `max_tokens` 只是**上限**——计费按实际 usage，调大不增加成本；
- 调大是为了让 extended thinking 无法饿死 JSON text block。

受影响调用点（截至 2026-08）：

| 调用点 | 文件 | 历史值 → 现值 |
|--------|------|--------------|
| 校准 `_calibrate_experience` | `calibration.py` | 2048 → 16384 |
| 进化 `evolve_role` | `evolution.py` | 1024 → 16384 |
| 元评审 `_meta_review` | `engine.py` | 1024 → 16384 |
| 综合裁决 `_synthesize` | `engine.py` | 8192 → 16384 |

**新增任何 JSON 提取调用时，默认 `max_tokens=16384`。** 若确有理由调小，
必须用 `thinking` block 的长上限验证（见"验证"）。

### R2：解析/调用失败必须显性化，且校准失败不得写入 DB

任何 `extract_json` 失败都不能静默降级：

- **校准（L2）**：`_calibrate_experience` 调用/解析失败必须 **raise**，
  绝不能返回假的 `{"outcome": "unknown"}`——2026-09-09 一次 provider 400
  曾把 47 条经验永久标成 calibrated('unknown')，无法重试。批量/单会话
  调用方捕获后跳过并报告，经验保持未校准状态等下一轮重跑。
- **进化（L3）/元评审**：错误前缀 `EVOLUTION_ERROR:` / `META_REVIEW_ERROR:`
  + 原始模型输出预览（前 500 字符）保留在报告/诊断里。

静默 fallback 是让闭环"看起来死了"的元凶。CLI 检测这些前缀并显式警告。

### R3：校准的 outcome 证据要窗口化"两端"

`Calibrator._build_outcome_summary()` 只取 synthesis 的**头部**时，会漏掉裁决：

- 综合裁决的最终推荐几乎总是落在 synthesis **末尾**；
- 低质量 session 的 synthesis 开头是模型的元评论（"We need produce the Council
  Lead synthesis..."），根本不含裁决；
- 500 字符窗口曾让评估器看到"截断/只有指令"而被迫答 `unknown`（false unknown）。

规则：`_build_outcome_summary()` 对超过 4000 字符的 synthesis 取
**头 2000 + 尾 2000**（头部给上下文，尾部给裁决），中间标注省略。
`calibrate_all_uncalibrated` 复用同一逻辑。

### R4：校准 prompt 的示例值必须不可回显

prompt 里的 JSON 示例 `"notes": "brief, evidence-based explanation"` 会被模型
逐字回显（实测 19 条 unknown 中 9 条 notes 就是这句占位符）。示例值必须用
尖括号占位（`"<your evidence-based explanation, ...>"`）并显式指示
"Never repeat the placeholder text verbatim"。

## 核心约束 2：通过 cc-switch 时发送裸 tier 名，不硬编码 Claude 版本 ID

### 失败模式

ForgeCouncil 原来硬编码 4 个 Claude 模型 ID：`claude-haiku-4-5`、
`claude-fable-5`、`claude-sonnet-4-6`、`claude-opus-4-8`。通过 cc-switch
路由到非 Anthropic provider（如火山 CodingPlan）时：

- `claude-fable-5` **不是**真实的 Anthropic 模型名（没有 Claude Fable），
  cc-switch 不认识它属于 "fable" tier，**直接透传**给火山 API ->
  404 `UnsupportedModel: The requested model does not support the coding plan feature`
- `claude-fable-5` 在部分 provider 上还触发 401（76 次）
- 实测：裸 tier 名 `fable` 100% 被 cc-switch 正确映射到 `deepseek-v4-flash`（status=200），
  而 `claude-fable-5` 只有在不被拒绝时才偶尔映射成功

### 规则 R5：tier-alias 模式

`config.use_tier_aliases()` 为 True 时（cc-switch 代理自动启用），
`resolve_model_id()` 返回裸 tier 名（`"haiku"`/`"fable"`/`"sonnet"`/`"opus"`），
由 cc-switch 按 `ANTHROPIC_DEFAULT_*_MODEL` 映射到当前订阅的模型。

- **默认**：proxy 是 `127.0.0.1:15721`（cc-switch）-> 自动 tier-alias 模式
- **显式覆盖**：`config.yaml: model_alias_mode: tier|full_id`，或
  `forge-council config --alias-mode tier|full_id`
- **直接调 Anthropic API**（非 cc-switch）-> 自动 full_id 模式

### 规则 R6：不硬编码模型版本 ID 作为唯一选项

`DEFAULT_TIER_MODELS` 保留完整 Claude 模型 ID 作为 **full_id 模式的 fallback**
（直连 Anthropic API 时需要），但不能是唯一途径。用户通过 cc-switch 配置模型时，
ForgeCouncil 必须发裸 tier 名让 cc-switch 按订阅映射。

**所有独立建 client 的模块（校准 `Calibrator`、进化 `EvolutionEngine`）同样
必须经 `resolve_model_id()` 解析默认模型**——它们曾各自硬编码
`claude-sonnet-4-6`，绕过 tier-alias 约定（2026-09-09 修复）。

## 核心约束 3：上游要的请求头用 `proxy_headers` 提供，不在引擎里加协议层

### 失败模式

2026-10-02：cc-switch 选中的 provider 是 **OpenCode Go**（OpenAI Chat Completions 形状，
cc-switch 里 `meta.apiFormat = openai_chat`，四个 tier 都映射到 `deepseek-v4.1-flash`）。
**形状转换是 cc-switch 在做**——引擎依旧只说 Anthropic。真正缺的是一个请求头：上游要求
每次请求带 `x-opencode-session`，否则 400 `MissingSessionID`。Claude Code 客户端会带
（所以它一切正常），裸 Anthropic SDK 调用不带（所以引擎全专家失败）。

实测四个变体，定位得很干脆：

| 变体 | 结果 |
|------|------|
| 裸调用（引擎当时的做法） | 400 MissingSessionID |
| 带 `metadata.user_id` | 400（cc-switch 不会把它翻成该头） |
| 带 `x-opencode-session` 头 | 成功，model 解析为 `deepseek-v4.1-flash` |
| 两者都给 | 成功 |

### 规则 R7：给引擎一个通用的额外请求头入口，不写死某个 provider

`config.yaml`（gitignored）或环境变量：

```yaml
proxy_headers:
  x-opencode-session: "{uuid}"
```

```sh
FORGE_COUNCIL_PROXY_HEADERS="x-opencode-session={uuid}"
```

- `{uuid}` 每次解析生成一个 uuid4 hex：**一次运行内所有调用共用一个 id**（这就是上游语义里
  的 session），下一个 client 换新 id。其他值原样发送。
- 环境变量优先于 config.yaml；格式 `k=v,k2=v2`，畸形项跳过并告警。
- 讨论、校准、进化、健康探测全部经 `config.build_async_client()` 建 client，所以这一套头
  对所有调用生效（四个调用点各建一次 client 是最初漏掉它的原因）。
- 直连 Anthropic 时配置留空即可（不发送这个 kwarg），不要把它变成硬编码。

> **机器级登记**：这条坑（含"端口在听 ≠ 能用"与四种调用的判别表）记在
> `workstation` 仓库的 `gotchas.md` C4 —— 它影响**任何**经 cc-switch 调用模型的客户端，
> 不只是本引擎。本文保留引擎侧的约定（R7/R8），机器级的症状与排查在那边。

### 规则 R8：健康检查的失败文案必须指向正确的层

`describe_proxy_failure()` 按异常分类，CLI 原样打印，并同时给出两条排查方向
（代理没开 / provider 不兼容）：

| 异常 | 文案 |
|------|------|
| `APIConnectionError` / `ConnectionError` / `OSError` | cannot reach the proxy at &lt;url&gt; |
| HTTP 4xx/5xx | the proxy is up, but the upstream rejected the request (HTTP 400): … |
| 超时 | the proxy did not answer in time |

"代理不可达"与"代理答了但上游拒绝"是两个不同层的故障。此前一律报"unreachable"，把排查
引向一个其实在正常服务（当时成功率 94.7%）的代理。

## 核心约束 4：输出上限可配，截断必须上到会话层；模板回显不算答案

### 失败模式

2026-10-02 实测（provider 是 cc-switch 的 OpenCode Go / deepseek-v4.1-flash）：
**7/7 个成员响应打满 `max_tokens=4096`、7/7 条轮次摘要打满 256**。截断标记机制本身是好的
（每条被截的文本后面都有标记），但：

- 上限**写死在代码里**，看到标记也没有补救手段；
- 只有"某一句话里有个标记"，**轮次之间照常用被截断的摘要继续辩论，综合照常把结论当完整的**——
  session 层没有任何东西说"这次讨论是打折的"。QaTester 在那一轮的 Risks 里自己点了这件事。

### 规则 R9：上限走配置，截断聚合到会话层

```yaml
# config.yaml（或 FORGE_COUNCIL_MAX_TOKENS_MEMBER / _SUMMARY / _JSON）
output_max_tokens:
  member: 16384     # 单个专家一轮的回复
  summary: 4096     # 喂给下一轮的成员摘要
  json: 16384       # 综合 / 元评审 / 校准（JSON 提取路径，见 R1）
```

**默认 16384 / 4096 / 16384**（2026-11-04 再次上调；10-04 从 4096/256 调到 8192/2048）。
两次上调是同一类证据：上限是**绑定约束**，不是安全网。10-04 之后仍有两场上下文很重的评审
（noteforge 2026-11-04 截断 5 条、quant 2026-11-03 截断 2 条；hos-ralph / zmedia 也在上限）——
**10-04 以来每一次 partial 都是输出上限，不是接口故障**。按实际用量计费，抬天花板本身不增成本；
叠加 cc-switch 代理强制 thinking 共享同一预算，16k member / 4k summary 才是诚实的下限。
非法值（非数字、超出 16..200000）回落到默认并告警，不把垃圾上限发给上游。
`_call_with_reliability` 每次遇到 `stop_reason == "max_tokens"` 都记一条账，讨论结束时若有账：
**写入 `partial_reasons` + `completion=partial`**（CLI 会打印，事件即持久化），
判据：任何一次讨论打满上限，会话记录里必须能查到原因，而不是只在某段文本尾部留个标记。

### 规则 R10：结构化输出必须能识破"模板回显"

元评审 prompt 里给的 JSON 模板本身就带占位符（`"name": "..."`、`"covered_by": ["Role1"]`）。
模型原样回显时，得到的是**语法合法、内容为空**的 JSON，解析器分辨不出——
2026-10-02 真的发生了：入库的元评审每个维度都叫 `...`、attribution 全是 `Role1`，
而元评审层存在的唯一意义就是发现"讨论漏了什么"，于是它静默变成空转。

`is_template_echo()` 判定两种形态：全部名称/建议/直觉都是 `...`（或空），
或者名称是真的但 attribution 全是模板里的 `RoleN`。命中即视为解析失败 → 走修复重试 →
再失败则走既有的显性降级（`META_REVIEW_ERROR` + 原文，CLI 报警）。
**新增任何带示例的结构化 prompt 时照此办理**：示例值必须不可回显（R4 的同一条道理）。

2026-11-04 补上同族的第二种形态：模型在 thinking 里打转，`extract_json` 只找到 `{}`
（或一个没有任何键的对象）。旧解析器把它当作"成功但什么都不覆盖"的元评审入库。
现在**六组字段全空 = 解析失败**，同样走修复重试与 `META_REVIEW_ERROR` 降级。
判据：结构化解析结果必须有至少一个实质字段，否则不叫成功。

## 核心约束 5：单次调用超时必须覆盖上游的实际延迟

2026-11-18 实测：cc-switch 当前 provider（OpenCode Go → `deepseek-v4.1-flash`）
单次调用约 60 tok/s，fable 97s、sonnet 113s，**HTTP 200 正常返回**。旧的
`DEFAULT_TIMEOUT=120` 只比实际延迟高约 20%，普通慢调用就会被记成超时
（2026-11-17 quant 的 TheOpponent 连续两轮 3 次重试全部超时，讨论降级为 2/3 轮）。

- 默认值改为 **180s**，走配置 `timeout_seconds`（`config.yaml` 可覆盖）。
- 单次运行可用 `--model-timeout <seconds>` 覆盖。
- 健康检查仍然 fail-fast（探针上限 15s），所以调大超时不会让死代理拖更久。
- 判据：超时值必须显著高于实测 P95，而不是贴着平均值；超时发生时，错误文本要带上
  实际等待时间与可调参数，而不是只报一句 "timed out"。

## 背景

- 元评审层（L1）haiku→sonnet 修复、校准 `--all` 批量命令、进化产出落地、
  跨项目盲区聚合：见 `CHANGELOG.md`。
- 完整根因链（含真实生产数据实证：109 经验 → 清理 24 孤儿 → 70 条校准 0 失败
  → 5 角色进化）：本会话的记忆 `forgecouncil-growth-loop-deadlock-2026-08`。

## 验证

- `tests/test_automation.py::TestRegressionModelCallFixes` 锁定 R1/R2/R3/R4：
  - 各调用点 `max_tokens == 16384`、**不发送 `thinking` 参数**；
  - 校准调用/解析失败 **raise**（原始输出在异常信息里），进化解析失败保留
    `EVOLUTION_ERROR` + 原始输出；
  - `_build_outcome_summary` 头尾窗口包含末尾推荐；
  - 校准 prompt 不再含可回显的示例 notes。
- R7/R8：`tests/test_comprehensive.py::TestConfig`（`proxy_headers` 的配置/环境变量优先级、
  `{uuid}` 单次解析共用同一 id、畸形项跳过、`build_async_client` 只在有配置时带
  `default_headers`）与 `tests/test_call_seam.py::TestHealthCheck`（上游 4xx 不得报成
  "unreachable"、连不上/超时各自归位）。
- R9/R10：`tests/test_automation.py::TestTruncationLedger`（截断记账 + 会话层 partial）、
  `::TestMetaReviewTemplateEcho`（模板回显识别 + 解析器拒绝）、
  `tests/test_comprehensive.py::TestConfig`（`output_max_tokens` 的默认/文件/环境变量/非法值）。
- 回归：`python -m pytest tests/`（全绿）。
