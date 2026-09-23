<#
.SYNOPSIS
    Mount this repo's agents/ and the 7 council skills into the user-level ~/.claude,
    standing in for the not-installed forge CLI.

.DESCRIPTION
    This machine has no `forge` CLI, so `make install` cannot run. Skills and agents
    are mounted as Windows directory junctions instead. Junctions need neither admin
    rights nor Developer Mode, and edits to the repo take effect immediately.

    For each target:
      - missing                -> create
      - exists and is a link   -> delete and recreate (idempotent)
      - exists as a real dir   -> abort without touching anything (never clobber)

    NOTE: keep this file pure ASCII. Windows PowerShell 5.1 reads .ps1 as the system
    ANSI codepage (GBK here); non-ASCII text breaks string literals at parse time.

.PARAMETER RepoRoot
    Repo root. Defaults to the script's parent directory.

.PARAMETER ClaudeHome
    User-level .claude directory. Defaults to $env:USERPROFILE\.claude.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\link-skills.ps1
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [string]$ClaudeHome
)

# Resolved here, not in param() defaults: Windows PowerShell 5.1 leaves
# $PSScriptRoot empty while binding parameter defaults.
if (-not $RepoRoot) { $RepoRoot = Split-Path -Parent $PSScriptRoot }
if (-not $ClaudeHome) { $ClaudeHome = Join-Path $env:USERPROFILE ".claude" }

$ErrorActionPreference = "Stop"

$skills = @(
    "council", "DebateCouncil", "DeveloperCouncil", "HiringCouncil",
    "KnowledgeCouncil", "ProductCouncil", "ResearchCouncil"
)

if (-not (Test-Path (Join-Path $RepoRoot "skills"))) {
    throw "No skills/ under RepoRoot: $RepoRoot"
}
if (-not (Test-Path $ClaudeHome)) {
    throw "ClaudeHome not found: $ClaudeHome"
}

$links = @{ (Join-Path $ClaudeHome "agents") = (Join-Path $RepoRoot "agents") }
foreach ($s in $skills) {
    $links[(Join-Path $ClaudeHome "skills\$s")] = (Join-Path $RepoRoot "skills\$s")
}

# Pre-flight: abort before making any change if a target would clobber a real directory.
foreach ($kv in $links.GetEnumerator()) {
    $link = $kv.Key
    if ((Test-Path $link) -and -not (Get-Item $link -Force).LinkType) {
        throw "$link already exists and is NOT a link (real directory) - remove it manually first. Nothing was changed."
    }
}

foreach ($kv in $links.GetEnumerator()) {
    $link, $target = $kv.Key, $kv.Value
    if (Test-Path $link) {
        Remove-Item $link -Force -Recurse
    }
    New-Item -ItemType Junction -Path $link -Target $target | Out-Null
    if (-not (Test-Path $link)) {
        throw "Failed to create: $link -> $target"
    }
    Write-Host ("  {0}  ->  {1}" -f $link.Replace($ClaudeHome, '~\.claude'), $target)
}

Write-Host ("Done: agents + {0} council skills mounted (junctions; no admin needed)." -f $skills.Count)
