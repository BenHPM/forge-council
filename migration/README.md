# Migration payload

Produced by `scripts/pack-migration.ps1` on the machine that held the data.
Restore on the target machine with:

    robocopy migration\forge-council "$env:USERPROFILE\.forge-council" /E

    robocopy migration\claude-home           "$env:USERPROFILE\.claude" /E
    (skills/ 下若已有同名真实目录，逐个合并；7 个 council 技能不在载荷里，
     它们由仓库 skills/ 经 scripts/link-skills.ps1 建 junction 提供)

Then: pip install -e . && forge-council history

`MANIFEST.txt` carries per-project session counts and SHA256 of
`growth/experiences.db` / `growth/role_overrides.yaml` - verify both after
restoring. `.project-marker` files have had their `origin=` line removed on
purpose: a stored origin naming a different filesystem path makes the engine
redirect the data directory to `<name>-<hash8>/`, which reads as empty history.

**PRIVATE REPOSITORY ONLY** - contains private project names and pasted
credentials. Delete before this repo is ever made public.
