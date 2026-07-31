---
name: _shared
version: 0.1.0
description: "Shared council skill template. Do not invoke directly — extended by domain-specific skills."
---

# Council Skill Template

> **DO NOT use this skill directly.** This is the shared template. Domain-specific skills
> extend this template with their own roster, trigger keywords, and specialization details.

## Shared Structure

All council skills follow this 7-step structure:

### Step 1: Parse Input

Extract from the user's input:

1. **Topic**: The question or subject
2. **Mode**: Detected from keywords (default: checkpoint)

| Keyword | Mode | Behavior |
|---------|------|----------|
| _(none)_ | checkpoint | Pause after Round 1 for user input |
| "autonomous", "fast" | autonomous | All 3 rounds without interruption |
| "interactive", "step by step" | interactive | Pause after every round |
| "quick", "quick check" | quick | Round 1 only + synthesis |

### Step 2: Select Roster

See the extending skill for default roster and conditional additions.

**General rule**: 3-7 specialists. More voices doesn't mean better debate.

### Step 3: Spawn Team

1. **TeamCreate** with name `council`
2. For each roster member, spawn via **Task** tool with:
   - `team_name: "council"`
   - `subagent_type: "{AgentName}"`
   - `name: "council-{role}"`
   - `mode: "bypassPermissions"`
   - Prompt: topic + their perspective + round instruction
3. **TaskCreate** for each specialist

### Step 4: Round 1 — Initial Positions

Collect all specialist positions via SendMessage. Wait for all to report.

**If quick mode**: Skip to Step 6.

**If checkpoint/interactive**: Present Round 1 positions to the user, then ask via AskUserQuestion:
- "Continue to debate" / "Add context" / "Skip to synthesis"

### Step 5: Rounds 2 & 3 — Debate

**Round 2**: Send each specialist the full Round 1 transcript + user context.
Instruction: "Respond to specific points from other specialists BY NAME. Challenge assumptions. 50-150 words."

**Round 3**: Send each specialist the full Round 1+2 transcript.
Instruction: "Identify convergence points, remaining disagreements, and your final recommendation. 50-150 words."

**If interactive mode**: Present Round 2 and ask user before Round 3.

### Step 6: Synthesize and Teardown

Produce the final verdict (format varies by domain — see extending skill).

### Step 6.3: Meta-Review Self-Check

After producing the verdict, run a quick self-check on the discussion quality:

1. **Covered dimensions**: List the review dimensions this discussion covered
2. **Skipped dimensions**: Identify any dimensions intentionally skipped (and why)
3. **Unintentional gaps**: Flag any dimensions that may have been unintentionally omitted
4. **Gut feelings**: Note any conclusions that "feel wrong but you can't articulate why"

Include the meta-review as a section in the verdict markdown before persisting.

The CLI runs meta-review automatically (haiku tier, minimal cost). To disable:
```bash
forge-council discuss "topic" --no-meta-review
```

### Step 6.5: Persist Discussion

After producing the verdict, persist the discussion to the ForgeCouncil data store so that L1 experience recording, L2 calibration, and L3 evolution can function. **Without this step, the growth system is broken.**

Run via Bash:

```bash
forge-council discuss "TOPIC" --type COUNCIL_TYPE --mode MODE --persist-only --synthesis "VERDICT_MARKDOWN"
```

Where:
- `COUNCIL_TYPE` = the skill's type key (debate, developer, product, hiring, knowledge, research)
- `MODE` = the detected mode (autonomous, interactive, quick, checkpoint)
- `VERDICT_MARKDOWN` = the verdict markdown produced in Step 6

No `--data-dir` needed — ForgeCouncil auto-detects the project from the current
working directory and stores data in `~/.forge-council/projects/<project-name>/`.

If `forge-council` CLI is not available or `--persist-only` is not supported, log a warning:
> "⚠️ ForgeCouncil persistence unavailable — discussion results not saved to growth system (L1/L2/L3). Install forge-council CLI or update to latest version."

After persistence:
1. Send **shutdown_request** to each teammate
2. **TeamDelete** to clean up

### Step 7: Sequential Fallback

If agent teams are not available:

1. **Round 1**: For each roster member, use **Task** tool (no `team_name`). Collect results.
2. **[Checkpoint]**: Present positions, ask user (same as Step 4).
3. **Round 2**: For each, spawn new Task with Round 1 transcript + Round 2 instruction.
4. **Round 3**: For each, spawn new Task with Round 1+2 transcript + Round 3 instruction.
5. Synthesize using the same verdict format.

Each round's Tasks can run in parallel.

### Constraints (all skills)

- The main session IS the moderator — do not spawn a moderator agent
- Provide full context in every prompt — agents don't inherit conversation
- In Round 2+, agents MUST reference other specialists by name
- If the topic is trivial with an obvious answer, skip the council and just answer
- Maximum roster size: 7
