# Migration payload

Produced by `scripts/pack-migration.ps1` on the machine that held the data.

**Do not restore this by hand.** Run, from the repo root:

```powershell
# -DryRun prints the whole plan and cannot write anything: try it first
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\restore-migration.ps1 -DryRun
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\restore-migration.ps1
```

The script verifies this payload against `MANIFEST.txt` (SHA256 of the two
growth files) *before* copying, then restores:

| Payload | Target |
|---------|--------|
| `forge-council/` | `~/.forge-council/` — review history + L1/L2/L3 growth data |
| `claude-home/` | `~/.claude/` — `CLAUDE.md`, sound hooks, `skills/`, `projects/*/memory/`, `settings.json` |
| `config.yaml` | `<repo>/config.yaml` — the local engine config, gitignored so this is its only channel; a local file is never overwritten |

Scope — a payload is a snapshot, and a restore re-materialises whatever it holds,
so the default is deliberately narrow:

- `projects/*/memory/` carries **this project only** unless it was packed with
  `-AllProjectMemory` (then `MANIFEST.txt` says `Memory scope:  all-projects`).
  It is keyed by the **project name** (`projects/forgecouncil/memory`), not by the
  local Claude Code directory name, which is derived from the absolute path and
  would be meaningless on another machine. On restore the own-project memory is
  re-keyed to the *restoring* machine's project slug, because Claude Code only
  reads `~/.claude/projects/<that slug>/`. Payloads packed before 2026-10-02 use
  the path-derived name instead and are not recognised - re-pack them.
- no copy of the seven council skills, under any directory name.

A payload that carries another project's memory brings back memories that were
deleted on purpose (2026-10-02: 13 project memory dirs, 12 of them other projects,
plus 8 skill copies).
`scripts/verify-deployment.ps1` asserts both rules against this directory.

Merge policy: it never silently destroys local work. Existing `~/.forge-council`
data stops the restore unless `-Force` is passed (target is backed up first);
differing local files keep their copy and take the payload version as
`<name>.incoming`; a local real directory under `~/.claude/skills/` is never
replaced. `settings.json` is merged key-by-key rather than overwritten, and
`C:\Users\<old>` paths are retargeted to the new machine's profile.

Then: `pip install -e .` → `scripts\link-skills.ps1` → `scripts\verify-deployment.ps1`.

The seven council skills are deliberately **not** in this payload — they arrive
through git and are mounted from the repo by `scripts\link-skills.ps1`.

`MANIFEST.txt` carries per-project session counts and the hashes to verify.
`.project-marker` files have had their `origin=` line removed on purpose: a
stored origin naming a different filesystem path makes the engine redirect the
data directory to `<name>-<hash8>/`, which reads as empty history.

**PRIVATE REPOSITORY ONLY** — contains private project names and pasted
credentials. Delete before this repo is ever made public.
