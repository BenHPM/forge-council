<#
Shared definitions for the migration payload scripts
(pack-migration.ps1, restore-migration.ps1, verify-deployment.ps1).

These three have to agree on one question, so it is answered in exactly one place
here: does a project directory (a local ~/.claude/projects entry, or one inside
the payload) belong to this repo's project?

It was answered differently (or not at all) in different scripts, and that gap
produced a real incident on 2026-10-02: a payload packed with every project's
memory re-materialised 13 memory dirs, 12 of them other projects, on a machine
that never had them.

The question is answered against a path-independent key (Get-ProjectName below),
so the answer survives the repository living at a different path - which it will.

The payload carries NO skills (2026-10-04). Its only ~/.claude content is this
project's persistent memory; every machine-level file - CLAUDE.md, the sound
hook, the skills, settings.json - belongs to the workstation repo, whose
setup.ps1 deploys them. The skill predicates that used to live here (the
council-skill test, the recoverability-table parser, the essential-skill list)
went with the channel they served: nothing in this payload can be a skill copy,
so there is nothing here to classify one.

Keep this file pure ASCII - Windows PowerShell 5.1 reads .ps1 as the system
ANSI codepage, and non-ASCII breaks string literals at parse time.
#>

# The payload key for this project's memory: the project's own directory name, with
# the path and the punctuation removed ("forge-council" -> "forgecouncil").
#
# Deliberately path-independent. Claude Code names its per-project directory after
# the project's ABSOLUTE path, so a key derived that way ("D--ProgramData-Projects-
# ForgeCouncil") is meaningless on any other machine - which is what forced the old
# name-suffix guesswork, and what made the payload carry twelve other projects.
function Get-ProjectName([string]$Path) {
    return ((Split-Path -Leaf ($Path.TrimEnd('\', '/')) ) -replace '[^A-Za-z0-9]', '')
}

# Claude Code's own directory name for a project at $Path:
#   D:\Projects\forge-council  ->  D--Projects-forge-council
# A trailing separator would add a trailing '-' and match nothing, and PowerShell
# tab-completion appends one, so trim before converting. This is still needed: it is
# where restore has to put the memory, because Claude Code reads only that path.
function Get-ProjectSlug([string]$Path) {
    return (($Path.TrimEnd('\', '/')) -replace '[^A-Za-z0-9]', '-')
}

# The single scope predicate: does directory $DirName (a local ~/.claude/projects
# entry, or one inside the payload) belong to this repo's project?
#
# Two exact keys are accepted, and neither of them is guessed:
#   - the project-name key pack writes ("forgecouncil")
#   - this machine's own slug ("d--Projects-forge-council"), which is how payloads
#     packed by an older version of these scripts name this project locally
# Comparison is case-insensitive (PowerShell -eq on strings), so a clone directory
# named "ForgeCouncil" or "forge_council" resolves to the same key.
function Test-OwnProjectDir([string]$DirName, [string]$RepoRoot) {
    if ($DirName -eq (Get-ProjectName $RepoRoot)) { return $true }
    return ($DirName -eq (Get-ProjectSlug $RepoRoot))
}
