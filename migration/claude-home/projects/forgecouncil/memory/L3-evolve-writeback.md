---
name: l3-evolve-writeback
description: "forge-council evolve (L3) now supports --apply, --dry-run, --roles-file, and --data-dir for project data isolation"
metadata: 
  node_type: memory
  type: feedback
  originSessionId: 53bd0e6c-d688-4871-b8d6-a34fa0c4b7a2
---

**Task:** L3 "进化"输出没有回写机制 — forge-council evolve produces suggestions but had no way to write them back.

**Done:**
- Added `EvolutionWriter` class in `forge_council/evolution.py` with configurable `roles_file`
- Added `--apply`, `--dry-run`, `--roles-file` to `evolve` CLI command
- Added `--data-dir` global CLI option so projects keep all data inside their own repo
- Updated `skills/council/SKILL.md` with project data isolation docs

**How it works:**
- `suggested_perspective_additions` -> appended to `ROLE_PERSPECTIVES[AgentRole.<name>]`
- `suggested_framework_changes` -> inserted before closing `"""` of `ROLE_PROMPTS[AgentRole.<name>]`
- `EvolutionWriter(roles_file=...)` -> project provides its own roles definition file
- `--data-dir` -> project provides own data directory; DB at `<data-dir>/forge_council.db`

**Project calling pattern:**
```bash
forge-council discuss "topic" --data-dir /my-project/.forge-council
forge-council calibrate -s <id> --data-dir /my-project/.forge-council
forge-council evolve -r SystemArchitect --apply --roles-file /my-project/roles.py --data-dir /my-project/.forge-council
```
