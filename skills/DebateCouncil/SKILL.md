---
name: DebateCouncil
version: 0.2.0
description: "Convene a PAI-style council — 3-round debate where specialists challenge each other. USE WHEN multi-perspective discussion, architecture debate, strategy decisions, cross-domain analysis, needs multiple viewpoints, wants experts to weigh in, decision needs cross-role input, 多专家讨论/不同角度/交叉分析/决策评审/帮我看看/让大家评评."
argument-hint: "[topic or question to debate] [with security|with opponent|with docs] [autonomous|interactive|quick]"
extends: _shared
---

# DebateCouncil

> Extends: [Council Skill Template](../_shared/SKILL.md)
>
> This skill adds the debate-specific roster, optional extras, and verdict format on top of the shared template.

## Roster

**Default (always)**: SystemArchitect, UxDesigner, SoftwareDeveloper, WebResearcher

**Optional extras** (added when requested or clearly relevant):

| Condition | Add |
|-----------|-----|
| "with security", auth/data/compliance topics | SecurityArchitect |
| "with opponent", high-stakes decision, major pivot | TheOpponent |
| "with docs", public-facing, API, documentation | DocumentationWriter |

## Step 4: Round 1 — Initial Positions

Collect all specialist positions via SendMessage. Wait for all to report.

**If quick mode**: Skip to Step 6 (synthesis).

**If checkpoint or interactive mode**: Present Round 1 positions to the user:

```
### Round 1: Initial Positions

**SystemArchitect**: [position summary]
**UxDesigner**: [position summary]
**SoftwareDeveloper**: [position summary]
**WebResearcher**: [position summary]
```

Then ask via **AskUserQuestion**:
- Question: "Round 1 positions above. Any context to add or focus to redirect before the debate rounds?"
- Options: "Continue to debate", "Add context (free text)", "Skip to synthesis (Round 1 only)"

If user adds context, include it in Round 2 prompts. If user skips, go to Step 6.

## Step 6: Synthesize and Teardown — Verdict Format

```markdown
### Council Debate: [Topic]

**Roster**: [who participated]
**Rounds**: [how many completed]

#### Round 1: Initial Positions
[Brief summary of each specialist's opening take]

#### Round 2: Key Challenges
[The most substantive challenges and responses between specialists]

#### Round 3: Final Positions
[Where each specialist landed after the debate]

---

#### Areas of Convergence
Points where multiple specialists agreed, especially if they started from different positions.

#### Remaining Disagreements
Where specialists still differ — present both sides fairly.

#### Recommended Path
Synthesized recommendation that accounts for all perspectives. Prioritized action items.
```

## Step 6.5: Persist Discussion

After producing the verdict, persist the discussion to the ForgeCouncil data store so L1/L2/L3 can function:

```bash
forge-council discuss "TOPIC" --type debate --mode MODE --persist-only --synthesis "VERDICT_MARKDOWN"
```

Replace `TOPIC` with the original discussion topic, `MODE` with the detected mode, and `VERDICT_MARKDOWN` with the full verdict produced above. No `--data-dir` needed — data is auto-stored in `~/.forge-council/projects/<project-name>/`.

If `forge-council` CLI is not available, log:
> "⚠️ ForgeCouncil persistence unavailable — discussion results not saved to growth system (L1/L2/L3)."

After persistence:
1. Send **shutdown_request** to each teammate
2. **TeamDelete** to clean up
