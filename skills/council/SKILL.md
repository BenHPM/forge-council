---
name: council
version: 0.1.0
description: " convene a multi-model technical council for architecture decisions, implementation discussions, and strategy debates. USE WHEN the user asks to discuss a technical topic, needs multiple perspectives on a design decision, wants to debate pros/cons of an approach, or explicitly mentions council/panel/experts/discussion."
argument-hint: "[topic to discuss] [-r roles] [-n rounds] [-t fast|strong]"
---

# Council

When the user asks for a multi-perspective technical discussion, run the ForgeCouncil CLI to convene a council of specialists.

## When to Use

- User asks to "discuss" or "debate" a technical topic
- User mentions "council", "panel", "experts", "multiple perspectives"
- Architecture decisions that benefit from cross-role input
- Implementation strategy discussions
- Any situation where a single perspective is insufficient

## How to Invoke

Run the forge-council CLI:

```bash
forge-council discuss "<topic>" [OPTIONS]
```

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
| Quick opinion (1 min) | SoftwareDeveloper only, --rounds 1 |
| Deep analysis | SystemArchitect, SoftwareDeveloper, SecurityArchitect, TheOpponent, DevOpsEngineer, ProductManager |
| Auto-select (any topic) | `-r auto` — engine picks based on keywords |

### Options

| Flag | Values | Default | Description |
|------|--------|---------|-------------|
| `--rounds` / `-n` | 1-5 | 3 | Discussion rounds (1 = quick, 3 = standard). Overridden by `-r auto` |
| `--tier` / `-t` | fast, strong | fast | Model tier: fast=Sonnet, strong=Opus |
| `--output` / `-o` | path | none | Save discussion report to file |
| `--json` | flag | false | Output as JSON for programmatic use |
| `--triggered-by` | skill | none | Internal: emit machine-readable marker on stderr |

## Before Running

**Always tell the user you are starting the council discussion before executing the CLI.** Say something like:

> "正在启动多专家讨论，[N] 位专家将进行 [M] 轮评审..."

This gives the user immediate visual feedback that the council was triggered — especially important in VS Code chat and Feishu where CLI execution is invisible.

## Invocation

When you run the CLI, pass `--triggered-by skill` to emit a machine-readable marker on stderr:

```bash
forge-council discuss "<topic>" --triggered-by skill
```

### Examples

```bash
# Default: 3 roles, 3 rounds, fast tier
forge-council discuss "Should we split the monolith?"

# Architecture decision with all perspectives
forge-council discuss "How to handle ASR failures?" -r SystemArchitect SecurityArchitect TheOpponent -n 2

# Quick opinion
forge-council discuss "Use Redis or Memcached?" -r SoftwareDeveloper -n 1

# Deep analysis, strong model
forge-council discuss "Database migration strategy" -r SystemArchitect SoftwareDeveloper SecurityArchitect DevOpsEngineer TheOpponent -n 3 -t strong

# Save report
forge-council discuss "Caching strategy" -o output/discussions/cache-strategy.md

# Auto-select experts based on topic
forge-council discuss "我们的认证系统有安全问题" -r auto
```

## Post-Discussion Actions

### Calibrate (L2)

After a discussion, you can calibrate each expert's judgment against the actual outcome:

```bash
forge-council calibrate --session-id <discussion-id>
```

This asks each expert to self-assess how their position related to the final recommendation. Results are stored automatically.

### Evolve (L3)

After accumulating enough calibrations for a role (default: 5), analyze their blind spots:

```bash
forge-council evolve --role SystemArchitect
```

This produces a report of blind spots, bias patterns, and suggested prompt improvements.

### Project data isolation

When a project calls forge-council as a service, it should use `--data-dir` to keep all data inside its own repo:

```bash
# Project's own data lives in its repo
forge-council discuss "My architecture question" --data-dir /path/to/my-project/.forge-council
forge-council calibrate --session-id <id> --data-dir /path/to/my-project/.forge-council
forge-council evolve --role SystemArchitect --data-dir /path/to/my-project/.forge-council
```

This ensures discussion history, calibration records, and experience data all live in the project's own directory, not in ForgeCouncil's defaults.

### Applying evolution suggestions

After `evolve` produces suggestions, use `--apply` to write them back:

```bash
# Preview changes
forge-council evolve --role SystemArchitect --dry-run --data-dir /path/to/my-project/.forge-council

# Apply changes to the project's own roles definition
forge-council evolve --role SystemArchitect --apply --roles-file /path/to/my-project/roles.py --data-dir /path/to/my-project/.forge-council
```

The `--roles-file` flag targets the project's role definitions (not ForgeCouncil's). Apply the suggestions when ready.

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
This lets calling integrations (relay, skill) know the discussion ended. Do not treat the absence of this marker as an ongoing task — if you've already received the output, the discussion is done.
