# Migration payload

Produced by `scripts/pack-migration.ps1` on the machine that held the data.

**Do not restore this by hand.** Run, from the repo root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\restore-migration.ps1
```

The script verifies this payload against `MANIFEST.txt` (SHA256 of the two
growth files) *before* copying, then restores:

| Payload | Target |
|---------|--------|
| `forge-council/` | `~/.forge-council/` — review history + L1/L2/L3 growth data |
| `claude-home/` | `~/.claude/` — `CLAUDE.md`, sound hooks, `skills/`, `projects/*/memory/`, `settings.json` |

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
