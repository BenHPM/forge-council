<#
Shared definitions for the migration payload scripts
(pack-migration.ps1, restore-migration.ps1, verify-deployment.ps1).

These three have to agree on two questions, so they are answered in exactly one
place here:

  1. Is this skill directory a copy of a repo-owned council skill?
  2. Is this project directory the project this repo belongs to?

Both were answered differently (or not at all) in different scripts, and both
gaps produced the same incident on 2026-10-02: a payload packed with every
project's memory and every hashed copy of the council skills re-materialised
13 memory dirs and 8 skill copies on a machine that never had them.

Keep this file pure ASCII - Windows PowerShell 5.1 reads .ps1 as the system
ANSI codepage, and non-ASCII breaks string literals at parse time.
#>

# The seven council skills live in this repo (skills/) and arrive by git. They are
# mounted into ~/.claude/skills by scripts/link-skills.ps1 and must never travel in
# the payload: a payload copy is a fork that stops tracking the repo.
$councilSkills = @(
    "council", "DebateCouncil", "DeveloperCouncil", "HiringCouncil",
    "KnowledgeCouncil", "ProductCouncil", "ResearchCouncil"
)

# Claude Code installs a skill under its declared name, but it can ALSO install a
# hashed duplicate (e.g. "Cu4Oo2k3") whose SKILL.md frontmatter still says
# "name: DeveloperCouncil". Those must be recognised too, which is why the test
# reads the declared name instead of the directory name.
function Test-CouncilSkill([string]$SkillDir) {
    $md = Join-Path $SkillDir "SKILL.md"
    if (-not (Test-Path $md)) { return $false }
    foreach ($line in (Get-Content $md -TotalCount 12)) {
        if ($line -match '^name:\s*"?([^"\r\n]+?)"?\s*$') {
            return ($councilSkills -contains $Matches[1].Trim())
        }
    }
    return $false
}

# Claude Code names a project's directory under ~/.claude/projects after the
# project's absolute path, with every non-alphanumeric character replaced by '-':
#   D:\Projects\forge-council  ->  D--Projects-forge-council
# A trailing separator would add a trailing '-' and silently match nothing, and
# PowerShell tab-completion appends one, so trim before converting.
function Get-ProjectSlug([string]$Path) {
    return (($Path.TrimEnd('\', '/')) -replace '[^A-Za-z0-9]', '-')
}

# The project's name on its own, stripped of path and punctuation. Two machines can
# hold the same project at different paths, so payload directory names derived from
# the OLD machine's path will not equal this machine's slug even for the same
# project ("D--ProgramData-Projects-ForgeCouncil" vs "D--Projects-forge-council").
# This is the part that survives that difference.
function Get-ProjectName([string]$Path) {
    return ((Split-Path -Leaf ($Path.TrimEnd('\', '/')) ) -replace '[^A-Za-z0-9]', '')
}

function Get-NormalizedName([string]$Name) {
    return (($Name -replace '[^A-Za-z0-9]', '').ToLower())
}

# The single scope predicate: does directory $DirName (a local ~/.claude/projects
# entry, or a directory inside the payload) belong to this repo's project?
#
# Exact slug first - that is what this machine's own directory is called. Then the
# name-suffix rule, which is the only one that can recognise the payload side, whose
# directory name was derived from the packing machine's path.
#
# Trade-off: the suffix rule would also accept a *different* project whose name ends
# in this one's name (e.g. "old-forgecouncil"). That is accepted deliberately: the
# alternative is a payload that cannot be recognised at all, and a name collision of
# that shape is not a real scenario here.
function Test-OwnProjectDir([string]$DirName, [string]$RepoRoot) {
    if ($DirName -eq (Get-ProjectSlug $RepoRoot)) { return $true }
    $own = Get-ProjectName $RepoRoot
    if (-not $own) {
        # Every name "ends with" an empty string, so an empty project name would pass
        # the whole payload through - the exact failure this predicate exists to stop.
        # Reachable in practice: a project directory whose name has no ASCII
        # alphanumerics at all (e.g. a non-Latin name) normalises to nothing.
        throw "Cannot derive a project name from RepoRoot '$RepoRoot' - refusing to guess the payload scope."
    }
    return ((Get-NormalizedName $DirName).EndsWith((Get-NormalizedName $own)))
}
