---
name: council
version: 0.1.0
description: " convene a multi-model technical council for architecture decisions, implementation discussions, and strategy debates. USE WHEN the user asks to discuss a technical topic with multiple experts, needs multiple perspectives on a design decision, wants to debate pros/cons of an approach with a panel, evaluate from different angles with specialists, run a multi-expert review, or explicitly mentions council/panel/experts/discussion/多专家/多人评审/交叉评审/不同角度/综合评估/评审一下/让大家看看/帮我看看/讨论一下/cron/幂等/补跑/漏跑/挂了怎么办/静默失败. Do NOT use for simple questions that can be answered by a single expert."
argument-hint: "[topic to discuss] [-r roles] [-n rounds] [-t haiku|fable|sonnet|opus]"
---

# Council

When the user asks for a multi-perspective technical discussion, run the ForgeCouncil CLI to convene a council of specialists.

## When to Use

- User asks to "discuss" or "debate" a technical topic
- User mentions "council", "panel", "experts", "multiple perspectives"
- Architecture decisions that benefit from cross-role input
- Implementation strategy discussions
- Any situation where a single perspective is insufficient

### When NOT to Use

- Simple factual questions ("what does this function do?")
- Quick fixes with obvious answers
- User just wants your opinion, not a panel discussion
- The topic is too narrow for multi-perspective analysis
- User explicitly says "just tell me" or "quick answer"

### Trigger Refinement

The council skill triggers on broad keywords, but **quality triggers** are more specific:

**Strong triggers** (almost always invoke council):
- "帮我评审" / "多专家" / "交叉评审" — explicit multi-expert request
- "大家怎么看" / "不同角度分析" — explicit call for diverse viewpoints
- Architecture decisions with no clear right answer
- Security + performance + UX trade-off discussions
- "Should we use A or B?" when both have merit
- "可靠性" / "容错" / "cron靠谱吗" / "挂了怎么办" / "会不会漏跑" — execution reliability concerns
- "能补跑吗" / "幂等" / "静默失败" — operational reliability questions

**Weak triggers** (consider context before invoking):
- "讨论一下" — could mean a quick chat, not a full council
- "帮我看看" — ambiguous; invoke only if the topic spans domains
- "review" — invoke only for substantial code/architecture reviews, not typo fixes

### Intent Self-Check (BEFORE deciding NOT to use council)

If the user expresses ANY of the following intents, you MUST invoke this skill
rather than improvising with manual agent spawning:

1. **"多专家" / "multi-expert"** — user explicitly wants multiple experts involved
2. **"评审" / "review"** — user wants something reviewed (code, design, plan, posting)
3. **"不同角度" / "different angles"** — user wants diverse viewpoints
4. **"大家看看" / "让大家评评"** — user wants the team/community to weigh in
5. **"帮我看看" / "帮我评审"** — user asks for your assessment + implies breadth
6. **"讨论一下" / "discuss"** — user wants a discussion, not a single answer
7. **"交叉评审" / "综合评估"** — user wants cross-role or integrated evaluation
8. **Decision has trade-offs** — no obvious right answer, multiple valid approaches
9. **Topic spans domains** — involves security + performance + UX + ops
10. **"可靠性" / "容错" / "cron" / "幂等" / "补跑" / "漏跑" / "挂了怎么办" / "静默失败"** — user is concerned about execution reliability

**Rule: When in doubt, invoke the skill.** Running an unnecessary council is far
less harmful than silently improvising and losing the benefits of the ForgeCouncil
ecosystem (calibration, evolution, persistence, data isolation).

**Do NOT improvise council via manual Agent spawning** — always run the CLI
(`forge-council discuss`) so the discussion is recorded, calibratable, and
evolvable.

## How to Invoke

Run the forge-council CLI:

```bash
forge-council discuss "<topic>" [OPTIONS]
```

### Project attribution (read before running)

The discussion is stored under the project detected from the **current working
directory** (git origin), not from `--project`. That is a silent trap:

- Run the command **from the project being reviewed** (its own working directory).
- Do **not** `cd` into the ForgeCouncil repo just to reach the CLI — it is
  installed globally, so `forge-council` works from any directory, but data
  would then be recorded under `forge-council`.
- When you must run from elsewhere, pass `--project-name <project>` (same as
  setting `FORGE_COUNCIL_PROJECT`) so the store directory, the saved report and
  the L1 growth tag all attribute to the reviewed project.
- If the CLI prints `Project: <a> · data: <path>` and `<a>` is not the project
  you are reviewing, stop and rerun with `--project-name`.

### Default Roles

If the user does not specify roles, use this sensible default:
- SystemArchitect — system design perspective
- SoftwareDeveloper — implementation feasibility
- TheOpponent — critical review, devil's advocate

### Role Selection

**When the user doesn't specify roles**, use the default trio:
- SystemArchitect — system design perspective
- SoftwareDeveloper — implementation feasibility
- TheOpponent — critical review, devil's advocate

**When the user specifies `-r auto`**, the engine auto-selects experts based on topic keywords. You don't need to decide — the engine picks roles and round count. Tell the user: "系统已根据话题自动选择了专家组合。"

**When the user explicitly requests specific roles**, honor their choice and add TheOpponent if not already included.

| User Intent | Recommended Roles |
|-------------|-------------------|
| Architecture / design decision | SystemArchitect, SoftwareDeveloper, TheOpponent |
| Security-sensitive change | SystemArchitect, SecurityArchitect, TheOpponent |
| Implementation approach | SoftwareDeveloper, DevOpsEngineer, QaTester |
| Product / feature decision | ProductManager, SoftwareDeveloper, TheOpponent |
| Performance / scaling | SystemArchitect, DevOpsEngineer, TheOpponent |
| Execution reliability / cron / automation | SystemArchitect, SoftwareDeveloper, DevOpsEngineer, TheOpponent |
| Quick opinion (1 min) | SoftwareDeveloper only, --rounds 1 |
| Deep analysis | SystemArchitect, SoftwareDeveloper, SecurityArchitect, TheOpponent, DevOpsEngineer, ProductManager |
| Auto-select (any topic) | `-r auto` — engine picks based on keywords |

### Chinese Intent → Role Mapping

| User Says (中文) | Auto-Map To |
|-----------------|-------------|
| "架构/设计" | `-r SystemArchitect SoftwareDeveloper TheOpponent` |
| "安全/合规/漏洞" | `-r SystemArchitect SecurityArchitect TheOpponent` |
| "代码review/实现" | `-r SoftwareDeveloper QaTester` |
| "产品/功能/需求" | `-r ProductManager SoftwareDeveloper TheOpponent` |
| "性能/扩容/部署" | `-r SystemArchitect DevOpsEngineer TheOpponent` |
| "cron/定时/自动化/可靠性/容错" | `-r SystemArchitect SoftwareDeveloper DevOpsEngineer TheOpponent` |
| "招聘/JD/职位" | `-r auto` (delegates to HiringCouncil) |
| "知识/笔记/整理" | `-r auto` (delegates to KnowledgeCouncil) |
| "调研/查查/证据" | `-r auto` (delegates to ResearchCouncil) |
| "帮我看看/评评" (ambiguous) | `-r SystemArchitect SoftwareDeveloper TheOpponent` (default trio) |

When the user's Chinese intent maps clearly to a domain, honor the mapping
without asking.

### Options

| Flag | Values | Default | Description |
|------|--------|---------|-------------|
| `--rounds` / `-n` | 1-5 | 3 | Discussion rounds (1 = quick, 3 = standard). Overridden by `-r auto` |
| `--tier` / `-t` | haiku, fable, sonnet, opus, fast, strong | fable | Model tier: haiku=fastest, fable=balanced, sonnet=strong reasoning, opus=deepest. Legacy: fast=sonnet, strong=opus |
| `--type` | debate, developer, product, hiring, knowledge, research | none | Council type: selects a specialist roster for the domain |
| `--mode` | standard, checkpoint, autonomous, interactive, quick | standard | Discussion mode (checkpoint/interactive emit markers for skill layer) |
| `--persist-only` | flag | false | Skip discussion, only persist pre-computed results (used by domain skills to bridge Agent-path results into growth system) |
| `--synthesis` | text | none | Pre-computed synthesis text (used with --persist-only) |
| `--meta-review/--no-meta-review` | flag | enabled | Run meta-review self-check after synthesis (default: enabled) |
| `--meta-review-json` | JSON | none | Pre-computed meta-review JSON to persist (used with --persist-only) |
| `--output` / `-o` | path | none | Save discussion report to file |
| `--project-name` | name | CWD git origin | Attribute the store dir / report / L1 growth tag to this project (use when not running from the reviewed project) |
| `--json` | flag | false | Output as JSON for programmatic use |
| `--triggered-by` | skill | none | Internal: emit machine-readable marker on stderr |
| `--context` | text | none | Additional context (code, project info) to inject into the discussion |
| `--project` | path | none | Project path to auto-collect code context from. CLI reads key files and injects them. |
| `--include` | glob (repeatable) | none | Force specific file(s) into `--project` context before the default gatherers. Included files do not consume the 20-file auto-gather budget but still count toward the 100KB total; sensitive/excluded files are skipped. Missing patterns warn, never fail. |
| `--exclude` | dir names (comma-separated) | none | Prune directories from `--project` traversal (e.g. `knowledge-base,assets`). Exclusions apply before the walk descends. |
| `--discussion-timeout` | int (seconds) | skill: 1800, else unbounded | Whole-discussion deadline. On expiry the discussion stops cleanly, synthesizes from completed rounds, and is marked PARTIAL — never killed externally. `0` = unbounded |
| `--model-timeout` | int (seconds) | config `timeout_seconds` (180) | Per-model-call timeout. Raise it when the upstream provider is slower than ~120s per call (slow proxies) |
| `--max-words` | int | none | Protocol-level output budget: each expert keeps responses within N words. Bounds review scope |

## Boundedness (automatic for skill invocations)

Skill-triggered discussions are **architecturally bounded by default**: the CLI
applies a 30-minute whole-discussion deadline (`--discussion-timeout 1800`)
whenever `--triggered-by skill` is passed and no timeout is given. This replaces
the old external kill with a clean architectural guarantee — if a review runs
long, the engine stops on the deadline, synthesizes from the rounds that
completed, and marks the session `partial` instead of failing hard.

- To extend/override: pass `--discussion-timeout <seconds>`.
- To explicitly allow unbounded: pass `--discussion-timeout 0`.
- To cap each expert's output: add `--max-words 400` (opt-in; quality-preserving default is no cap).

**Expected runtime**: with the current cc-switch provider (~100s per model
call), a 3-member × 2-round discussion takes roughly 5–10 minutes. When stdout
is not a TTY the CLI prints plain progress lines to stderr (`round 1/2`,
`... responding (a model call can take ~100s)`, `synthesizing`). Do not kill a
run just because stdout is quiet — wait for `FORGE_COUNCIL_DONE=` on stderr.

**Slow-proxy profile** (measured 2026-11-17: fable ~99–111s/call, HTTP 200):
use `--model-timeout 240 --discussion-timeout 1200 -n 2` and optionally
`--max-words 400`. A 120s per-call default is only ~20% above real latency and
will misclassify normal slow calls as timeouts. Never wrap the CLI in a shorter
external timeout; the architectural budget belongs to `--discussion-timeout`.

## Context Collection (MANDATORY — Step 0)

**ForgeCouncil experts have NO local file system access.** They can only reason about what you provide in the topic text. Before invoking the CLI, you MUST gather relevant context and inject it into the discussion.

### Preferred: `--project` flag (auto-collect)

Pass `--project <path>` to the CLI. It automatically reads key files from the project
and injects them as context. This is the recommended approach:

```bash
forge-council discuss "评审这个项目的架构" --project /path/to/project --triggered-by skill
```

The CLI reads these files automatically:
- Project config: `pyproject.toml`, `package.json`, `CLAUDE.md`
- Entry points: `main.py`, `__main__.py`, `index.{ts,js}`
- Core modules: `engine.*`, `config.*`, `models.*`
- Domain code: `strategies/`, `services/`, `factors/`, `backtest*`
- Specs/docs: `SPECS/*.md`, `docs/**/*.md`

Each file is capped at 8KB. Total context is capped at ~20 files / 100KB, so a
large repository costs **scan time, not tokens** — the model never sees more
than the cap.

The scan walks the tree once and prunes excluded directories before descending
(hidden dirs, `vendor/`, `_archive/`, git submodules, nested projects, plus
`--exclude`). It stops at a hard budget (20k dirs / 15s) and prints a warning
instead of hanging. For projects with large data directories, pass them
explicitly:

```bash
forge-council discuss "..." --project . --exclude knowledge-base,assets,verification-reports --triggered-by skill
```

Prefer pointing `--project` at a bounded source snapshot (e.g., an exported
source tree) over a multi-GB working directory.

### Explicit includes (`--include`)

The default gatherers only cover a fixed set of patterns; a review that needs a
specific file outside them (e.g. `tools/visual-review/review.js`,
`verification/integration-verify.ps1`) should name it explicitly:

```bash
forge-council discuss "..." --project .ralph/artifacts/council-src \
  --include 'tools/visual-review/review.js' \
  --include 'verification/integration-verify.ps1' \
  --discussion-timeout 1200 --model-timeout 240 --triggered-by skill
```

Included files are collected **before** the heuristic gatherers, so they get the
first claim on the byte budget; they do **not** consume the 20-file auto-gather
budget (that cap bounds heuristic picks, not explicit requests). They still count
toward the 100KB total and the 8KB per-file cap, and the same security/exclusion
checks apply (sensitive files and pruned directories are skipped). A pattern that
matches nothing prints a warning and the discussion continues.

### Fallback: Manual context collection

If `--project` doesn't cover your needs, manually collect context:

1. **Identify the scope**: Based on the user's request, determine which files/directories are relevant
2. **Read the files**: Use `Read` or `Grep` to collect code content
3. **Summarize, don't dump**: Extract the key structure, patterns, and potential issues
4. **Inject via `--context`**: Pass the summary as the `--context` parameter

### Context format

Structure the context like this:

```
### 项目结构
[目录树 + 关键文件说明]

### 核心代码
[关键代码片段 — 每个文件最多 200 行]

### 当前问题
[用户提到的具体问题或你发现的可疑点]

### 评审重点
[你希望专家特别关注的方向]
```

**Rule: A council discussion without code context produces generic advice. Always collect context first.**

## Before Running

**Always tell the user you are starting the council discussion before executing the CLI.** Say something like:

> "正在启动多专家讨论，[N] 位专家将进行 [M] 轮评审..."

This gives the user immediate visual feedback that the council was triggered — especially important in VS Code chat and Feishu where CLI execution is invisible.

## Invocation

When you run the CLI, pass `--triggered-by skill` to emit a machine-readable marker on stderr.
**Always collect context first (Step 0). Preferred method: pass `--project` to let CLI auto-collect code. Fallback: `--context` for manual injection.**

```bash
# Preferred: auto-collect from project (recommended)
forge-council discuss "Review this project's architecture" \
  --project "/path/to/project" \
  --triggered-by skill

# With explicit roles
forge-council discuss "安全审计" --project . -r SystemArchitect,SecurityArchitect,TheOpponent --triggered-by skill

# Manual context (when you want to control exactly what experts see)
forge-council discuss "review this code" \
  --context "$(cat <<'EOF'
### 项目结构
...

### 核心代码
...
EOF
)" \
  --triggered-by skill

# Pipe context from stdin
echo "### Context here" | forge-council discuss "review this" --context - --triggered-by skill
```

### Examples

```bash
# Default: 3 roles, 3 rounds, smart tier allocation
forge-council discuss "Should we split the monolith?"

# Architecture decision with all perspectives
forge-council discuss "How to handle ASR failures?" -r SystemArchitect SecurityArchitect TheOpponent -n 2

# Quick opinion
forge-council discuss "Use Redis or Memcached?" -r SoftwareDeveloper -n 1

# Deep analysis, top-tier model
forge-council discuss "Database migration strategy" -r SystemArchitect SoftwareDeveloper SecurityArchitect DevOpsEngineer TheOpponent -n 3 -t opus

# Export the report to a file (default location: <data-dir>/reports/)
forge-council discuss "Caching strategy" -o cache-strategy-report.md

# Auto-select experts based on topic
forge-council discuss "我们的认证系统有安全问题" -r auto
```

## Post-Discussion Actions

### Meta-Review (automatic)

After every discussion, ForgeCouncil runs a meta-review self-check that identifies:
- Which review dimensions were covered
- Which dimensions were skipped or unintentionally omitted
- Blind-spot signals (groupthink, missing adversarial perspective, etc.)
- Suggestions for what to review next

The meta-review runs automatically (haiku tier, minimal cost). To disable:
```bash
forge-council discuss "topic" --no-meta-review
```

To view dimension coverage history:
```bash
forge-council dimensions
forge-council dimensions --history
forge-council dimensions --signals
```

To add a custom dimension to the project:
```bash
forge-council dimension-add knowledge_management --display-name "知识管理" --description "Knowledge capture and documentation" --roles DocumentationWriter,SystemArchitect
```

### Record the real outcome (best signal for L2)

Calibration can only learn from ground truth. When the result of a
recommendation becomes known, record it against the session:

```bash
forge-council outcome --session-id <discussion-id> --result "上线后第二天出现 X；我们最终采用了 Y"
```

Then calibrate. Without a recorded outcome, L2 falls back to comparing each
expert with the council's own synthesis — which is **not** ground truth and
cannot penalize a dissenting expert who later turns out to be right. (The
2026-11-04 audit found 101 calibrations with **zero** `rejected` verdicts under
the synthesis-only fallback, which is why the loop kept appending generic
advice instead of correcting wrong judgments.)

### Calibrate (L2)

After a discussion, calibrate each expert's judgment:

```bash
forge-council calibrate --session-id <discussion-id>
```

This uses the recorded real outcome when present; otherwise it labels the
council's final recommendation explicitly as non-ground-truth and judges
whether the expert's central recommendation survived into it.

The growth loop is only as honest as its data — fitting noise fits noise. To
enforce a floor on accumulated discussions before calibrating (the growth DB is
shared across projects):

```bash
forge-council calibrate --session-id <discussion-id> --min-sessions 10
```

With `--min-sessions`, calibration refuses (exit 1) until experiences span at
least N distinct discussions. Default is 0 (no gate, legacy behavior).

To clear the whole backlog across every project:

```bash
forge-council calibrate --all
```

For automation, `discuss --auto-calibrate` calibrates the session that just
finished. It is opt-in because each calibration is a model call.

### Evolve (L3)

After accumulating enough calibrations for a role (default: 5), analyze their blind spots:

```bash
forge-council evolve --role SystemArchitect
```

This produces a report of blind spots, bias patterns, and suggested prompt improvements.

Same honesty floor applies — a few calibrations spread over 1-2 sessions still
encodes noise, so gate on discussion count too:

```bash
forge-council evolve --role SystemArchitect --min-sessions 10
```

Use `--dry-run` to preview changes before applying, and `--apply` to write them
back to the project's own role definitions. When `--apply` pushes a role past
the 2000-char perspective / 3000-char framework budget, L3 dedupes near-identical
guidance and keeps the base output contract plus the newest rules (the omitted
count is labelled). `evolve --all --apply` does this for every qualifying role in
one pass.

### Project data isolation

ForgeCouncil automatically isolates data per project using the working directory.
Data lives in `~/.forge-council/projects/<project-name>/` — no manual setup needed.

When you run `forge-council discuss` from a project directory, the project name
is auto-detected from the git remote or directory name. Each project gets its
own SQLite database and session reports.

To explicitly specify a project name:
```bash
FORGE_COUNCIL_PROJECT=my-project forge-council discuss "topic"
```

The legacy `--data-dir` flag is deprecated for the relative form — passing a
relative path (e.g. `--data-dir .forge-council`) creates a stray folder inside
the consuming project instead of the centralized layout. Prefer the env var
above; if you need a custom location, pass an absolute path.

### Applying evolution suggestions

After `evolve` produces suggestions, use `--apply` to write them back.
Suggestions are written as role overrides into the shared growth root
(`~/.forge-council/growth/role_overrides.yaml`) or the project's data dir
(`<data-dir>/role_overrides.yaml`) — never into ForgeCouncil's source
`roles_data.yaml`:

```bash
# Preview changes
forge-council evolve --role SystemArchitect --dry-run

# Apply changes (cross-project by default; --scope project layers on top)
forge-council evolve --role SystemArchitect --apply
```

Apply the suggestions when ready.

### Closing the loop (when the result is known)

A discussion is only half the loop. When the recommendation's real result
becomes known, record it and calibrate:

```bash
forge-council outcome --session-id <discussion-id> --result "上线后实际发生了什么"
forge-council calibrate --session-id <discussion-id>
```

Without a recorded outcome, L2 falls back to "did the expert agree with the
council's own synthesis", which cannot reward a dissenting expert who was right.
Recording an outcome also resets that session's L2, so the next `calibrate`
re-judges it against the real result instead of keeping an earlier
synthesis-based verdict. A weekly `forge-council calibrate --all` (and a monthly
`evolve --all` dry-run) keeps the backlog from stalling; run them manually if no
schedule is installed. `forge-council audit` is the health check: it flags L1
text that is a heading or thinking leak, uncalibrated backlog, empty
meta-reviews, test topics, and roles whose calibration has never produced a
`rejected`.

## After the Discussion

Present the results to the user:
1. Show the synthesis (the final recommendation)
2. Summarize key disagreements and trade-offs
3. If the user asked a specific question, highlight the recommendation with confidence level

Do NOT run the discussion in the background. Wait for the full output and present it directly.

### Completion Signal

When the CLI finishes, it emits a completion marker on stderr:
```
FORGE_COUNCIL_DONE=success
```
or on failure:
```
FORGE_COUNCIL_DONE=failed all_members_failed
```
or when the discussion degraded but still produced a usable result:
```
FORGE_COUNCIL_DONE=partial
```
This lets calling integrations (relay, skill) know the discussion ended. Do not treat the absence of this marker as an ongoing task — if you've already received the output, the discussion is done.

**Handling `partial`**: a partial marker means some members/rounds failed or the
discussion deadline was hit, but synthesis still ran. Treat it as a usable result
with a caveat — present the synthesis, and if the review's goal (e.g. a security
audit) demands full expert coverage, retry the discussion (optionally with
`--discussion-timeout 0` for a slow-but-complete run) rather than silently
accepting the gaps.
