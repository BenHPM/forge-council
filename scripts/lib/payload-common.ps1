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

Question 2 is answered against a path-independent key (Get-ProjectName below), so
the answer survives the repository living at a different path - which it will.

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

# Skills this deployment DEPENDS on, as opposed to skills it happens to have.
#
# The criterion is exact and checkable: the skill is referenced by an instruction file
# (~/.claude/CLAUDE.md names one for every image the model cannot see). Those are
# installed by default; everything else the payload carries stays uninstalled until it
# is asked for, because the machine's rule is "install what is useful, not what is
# plentiful" (2026-10-03). To promote a skill: an instruction file has to name it
# first, then it gets added here.
#
# The list is EMPTY on purpose (2026-10-03). The one skill that met the criterion,
# `vision`, is repo-owned now: it lives in HOS-Ralph (<framework>/tools/vision, in git)
# and that repo's `node tools/vision/install.js` mounts it into ~/.claude/skills.
# Carrying a copy here is the fork this file already warns about for the council
# skills - and the copy that was here had gone stale (its client still had the
# OpenRouter backend deleted on 2026-09-29). The judgment "vision is present" moved
# with it: HOS-Ralph's bootstrap `accept` fails when that link is missing.
$essentialSkills = @()

function Test-EssentialSkill([string]$Name) {
    return ($essentialSkills -contains $Name)
}

# Whether a skill can be reinstalled is a MACHINE-LEVEL fact, owned by the workstation
# repo (skills.md, the recoverability table). The payload carries only the skills with no
# public source, so "local but not in the payload" is the design, not drift - and this
# file must not duplicate that table (one fact in two places is the bug this whole
# exercise keeps finding). So: locate the doc, read the table, decide nothing on our own.
#
# The doc is looked up as a SIBLING of this repo (<projects>/workstation/skills.md), so
# no path is hardcoded. If it cannot be read, callers must SAY so rather than assume
# either way (see the caller in verify-deployment.ps1).
function Get-InfraSkillsDoc([string]$RepoRoot) {
    return (Join-Path (Split-Path -Parent $RepoRoot) "workstation/skills.md")
}

# The two anchors this parser keys on are Chinese words, and THIS FILE MUST STAY PURE
# ASCII: PowerShell 5.1 reads .ps1 as the system ANSI codepage (GBK here), so a literal
# would break the file at parse time. Built from code points instead.
$script:InfraHeadingWord = -join [char[]](0x88C5, 0x56DE, 0x6765)          # the section heading word
$script:InfraNoSourceWord = -join [char[]](0x6CA1, 0x627E, 0x5230)         # "no ... found"

# Parses the recoverability table. Tolerant about shape, strict about one thing: a row
# whose source column says no authoritative source was found is skipped, because that
# skill is NOT recoverable. Names are picked up as `backticked`, parenthesised or
# slash-separated lists, and prefix* families - the table groups them ("lark-*",
# "Anthropic ... 6 (docx/xlsx/...)"), it is not one row per skill.
function Get-RecoverableSkills([string]$DocPath) {
    $out = @{ Ok = $false; Patterns = @(); Reason = "" }
    if (-not (Test-Path $DocPath)) {
        $out.Reason = "not found: $DocPath"
        return $out
    }
    $inTable = $false
    $patterns = New-Object System.Collections.Generic.List[string]
    foreach ($line in (Get-Content -Path $DocPath -Encoding UTF8)) {
        if ($line -match '^#{2,3}') {
            $inTable = $line.Contains($script:InfraHeadingWord)
            continue
        }
        if (-not $inTable) { continue }
        if ($line -notmatch '^\s*\|') { continue }
        if ($line -match '^\s*\|[\s\-|:]+\|\s*$') { continue }
        $cells = @($line.Trim().Trim('|') -split '\|')
        if ($cells.Count -lt 4) { continue }
        # A header row is not data. The count column is the structural tell: it starts
        # with a digit in every real row (the grouped ones read "6 (docx/xlsx/...)").
        if ($cells[1] -notmatch '^\s*\d') { continue }
        if ($cells[3].Contains($script:InfraNoSourceWord)) { continue }
        $head = $cells[0] + " " + $cells[1]
        foreach ($m in [regex]::Matches($head, '([A-Za-z0-9_][A-Za-z0-9_\-]*)\*')) { $patterns.Add($m.Groups[1].Value + "*") }
        foreach ($m in [regex]::Matches($head, '`([^`]+)`')) { $patterns.Add($m.Groups[1].Value) }
        foreach ($m in [regex]::Matches($head, '[A-Za-z][A-Za-z0-9_\-]{2,}')) { $patterns.Add($m.Value) }
    }
    $out.Ok = $patterns.Count -gt 0
    if (-not $out.Ok) { $out.Reason = "no table rows parsed from: $DocPath" }
    $out.Patterns = @($patterns | Select-Object -Unique)
    return $out
}

# A local skill is recoverable if the parsed table names it, or names a prefix family it
# belongs to ("lark-*").
function Test-RecoverableSkill([string]$Name, [string[]]$Patterns) {
    foreach ($p in $Patterns) {
        if ($p -eq $Name) { return $true }
        if ($p.EndsWith("*") -and $Name -like $p) { return $true }
    }
    return $false
}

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
