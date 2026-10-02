<#
.SYNOPSIS
    Copy the ForgeCouncil data tree (~/.forge-council) to a backup location,
    for machine migration.

.DESCRIPTION
    ~/.forge-council holds the only non-reproducible state in the whole setup:
      projects/  - per-project session stores + Markdown artifacts
      growth/    - L1 experiences.db and the L3-evolved role_overrides.yaml
    None of it is in git. Losing it means L2/L3 calibration has no data and every
    expert falls back to its factory perspective.

    Also copies the whole ~/.claude/projects tree by default - every project's
    memory/ AND every project's .jsonl transcripts (those run to gigabytes).
    -SkipMemory leaves that entire tree out. This is a local, whole-machine backup
    and is deliberately wider than the git payload, which carries this project's
    memory only (scripts/pack-migration.ps1, docs/deployment.md section 5). Copying
    a project back out of this backup is a *restore*: only take the directory that
    belongs to the project, or deleted memories come back.

    Copy is done with robocopy (mirror-free, /E = include empty dirs, no /MIR so the
    destination is never deleted). SQLite files are copied with their -wal/-shm
    siblings if present.

    NOTE: keep this file pure ASCII. Windows PowerShell 5.1 reads .ps1 as the system
    ANSI codepage (GBK here); non-ASCII text breaks string literals at parse time.

.PARAMETER Destination
    Target directory. Defaults to <DriveOfHOME>\forge-council-migration-<yyyyMMdd>.

.PARAMETER SkipMemory
    Do not copy ~/.claude/projects memory folders.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\backup-data.ps1 -Destination E:\migration\forge-council
#>
[CmdletBinding()]
param(
    [string]$Destination,
    [switch]$SkipMemory
)

$ErrorActionPreference = "Stop"

if (-not $Destination) {
    $stamp = Get-Date -Format "yyyyMMdd"
    $Destination = Join-Path $env:USERPROFILE "forge-council-migration-$stamp"
}

$sources = @()
$dataRoot = Join-Path $env:USERPROFILE ".forge-council"
if (Test-Path $dataRoot) {
    $sources += $dataRoot
} else {
    Write-Warning "Not found (skipping): $dataRoot"
}

if (-not $SkipMemory) {
    $memRoot = Join-Path $env:USERPROFILE ".claude\projects"
    if (Test-Path $memRoot) { $sources += $memRoot } else {
        Write-Warning "Not found (skipping): $memRoot"
    }
}

if ($sources.Count -eq 0) { throw "Nothing to copy." }

New-Item -ItemType Directory -Path $Destination -Force | Out-Null

foreach ($src in $sources) {
    $leaf = Split-Path -Leaf $src
    $dst = Join-Path $Destination $leaf
    Write-Host ("robocopy {0} -> {1}" -f $src, $dst)
    # /NFL /NDL keep the log short; exit codes 0-7 are success for robocopy
    robocopy $src $dst /E /COPY:DAT /R:2 /W:1 /NFL /NDL | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed (exit $LASTEXITCODE) for $src" }
}

# Verify the two files that matter most
$exp = Join-Path $Destination ".forge-council\growth\experiences.db"
$ovr = Join-Path $Destination ".forge-council\growth\role_overrides.yaml"
foreach ($f in @($exp, $ovr)) {
    if (Test-Path $f) {
        Write-Host ("  ok  {0}  ({1:N0} bytes)" -f $f, (Get-Item $f).Length)
    } else {
        Write-Warning ("MISSING after copy: {0}" -f $f)
    }
}

Write-Host ""
Write-Host "Done. Destination: $Destination"
Write-Host "On the new machine, copy the contents back into the user profile, e.g.:"
Write-Host ("  robocopy `"{0}\.forge-council`" `"`$env:USERPROFILE\.forge-council`" /E" -f $Destination)
