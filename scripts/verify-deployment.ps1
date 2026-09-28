<#
Post-deployment check for a new machine. Answers one question: is this box
actually able to run a council discussion right now?

Run from the repo root:

    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify-deployment.ps1

Exit code 0 = every check passed. Exit code 1 = at least one FAIL (warnings do
not fail the run). Pass -WithTests to also run the pytest suite (slow).

Keep this file pure ASCII - Windows PowerShell 5.1 reads .ps1 as the system
ANSI codepage and non-ASCII breaks string literals at parse time.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [string]$ClaudeHome,
    [string]$DataHome,
    [switch]$WithTests
)

$ErrorActionPreference = "Continue"
if (-not $RepoRoot) { $RepoRoot = Split-Path -Parent $PSScriptRoot }
if (-not $ClaudeHome) { $ClaudeHome = Join-Path $env:USERPROFILE ".claude" }
if (-not $DataHome) { $DataHome = Join-Path $env:USERPROFILE ".forge-council" }

$script:Fails = 0
$script:Warns = 0

function Check {
    param([string]$Name, [bool]$Ok, [string]$Detail = "", [switch]$WarnOnly)
    if ($Ok) {
        Write-Host ("  PASS  {0,-38} {1}" -f $Name, $Detail) -ForegroundColor Green
    } elseif ($WarnOnly) {
        $script:Warns++
        Write-Host ("  WARN  {0,-38} {1}" -f $Name, $Detail) -ForegroundColor Yellow
    } else {
        $script:Fails++
        Write-Host ("  FAIL  {0,-38} {1}" -f $Name, $Detail) -ForegroundColor Red
    }
}

function Section { param([string]$Title) Write-Host ""; Write-Host $Title -ForegroundColor Cyan }

# ---- 1. repo ----------------------------------------------------------------
Section "repo"
Check "repo root" (Test-Path (Join-Path $RepoRoot "forge_council\engine.py")) $RepoRoot
Check "migration payload" (Test-Path (Join-Path $RepoRoot "migration\MANIFEST.txt"))

$branch = (& git -C $RepoRoot rev-parse --abbrev-ref HEAD 2>$null)
Check "git branch" ($branch -eq "main") "$branch"

$dirty = (& git -C $RepoRoot status --porcelain 2>$null | Measure-Object).Count
Check "working tree clean" ($dirty -eq 0) "$dirty change(s)" -WarnOnly

# ---- 2. python --------------------------------------------------------------
Section "python"
$pyVersion = (& python --version 2>&1)
Check "python on PATH" ($LASTEXITCODE -eq 0) "$pyVersion"

$verOk = $false
if ($pyVersion -match "Python (\d+)\.(\d+)") {
    $verOk = ([int]$Matches[1] -gt 3) -or (([int]$Matches[1] -eq 3) -and ([int]$Matches[2] -ge 10))
}
Check "python >= 3.10" $verOk "$pyVersion"

$show = (& pip show forge-council 2>$null)
$editable = ($show | Select-String -SimpleMatch "Editable project location" | Select-Object -First 1)
Check "forge-council installed (editable)" ([bool]$editable) ($editable -replace '\s+', ' ')

$entry = (& forge-council --version 2>&1)
Check "forge-council entry point" ($LASTEXITCODE -eq 0) "$entry"

# ---- 3. claude home ---------------------------------------------------------
Section "claude home"
$links = @(
    @{ Path = "agents";                       Kind = "dir"   },
    @{ Path = "skills\council";               Kind = "dir"   },
    @{ Path = "skills\DebateCouncil";         Kind = "dir"   },
    @{ Path = "skills\DeveloperCouncil";      Kind = "dir"   },
    @{ Path = "skills\HiringCouncil";         Kind = "dir"   },
    @{ Path = "skills\KnowledgeCouncil";      Kind = "dir"   },
    @{ Path = "skills\ProductCouncil";        Kind = "dir"   },
    @{ Path = "skills\ResearchCouncil";       Kind = "dir"   }
)
foreach ($l in $links) {
    $p = Join-Path $ClaudeHome $l.Path
    if (-not (Test-Path $p)) {
        Check $l.Path $false "missing"
        continue
    }
    $item = Get-Item $p -Force
    $isLink = $item.LinkType -in @("Junction", "SymbolicLink")
    if ($isLink) {
        $target = $item.Target -join ","
        Check $l.Path ($target -like "$RepoRoot*") $target
    } else {
        Check $l.Path $false "REAL DIRECTORY - run link-skills.ps1"
    }
}

foreach ($f in @("CLAUDE.md", "play-sound.ps1", "settings.json")) {
    Check $f (Test-Path (Join-Path $ClaudeHome $f))
}

$settingsPath = Join-Path $ClaudeHome "settings.json"
if (Test-Path $settingsPath) {
    $s = Get-Content $settingsPath -Raw | ConvertFrom-Json
    $env2 = $s.env
    Check "  ANTHROPIC_BASE_URL -> proxy" ($env2.ANTHROPIC_BASE_URL -eq "http://127.0.0.1:15721") "$($env2.ANTHROPIC_BASE_URL)"
    Check "  agent teams enabled" ($env2.CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS -eq "1")
    $hookOk = $s.hooks.PermissionRequest -and $s.hooks.Stop
    Check "  sound hooks" ([bool]$hookOk) -WarnOnly
}

# ---- 4. data -----------------------------------------------------------------
Section "data"
Check "~/.forge-council" (Test-Path $DataHome) $DataHome

$growthDb = Join-Path $DataHome "growth\experiences.db"
$overrides = Join-Path $DataHome "growth\role_overrides.yaml"
Check "growth/experiences.db" (Test-Path $growthDb)
Check "growth/role_overrides.yaml" (Test-Path $overrides)

function AsInt { param($Value) if ("$Value" -match '^\d+$') { [int]$Value } else { -1 } }

if (Test-Path $growthDb) {
    $n = AsInt (& python -c "import sqlite3,sys;print(sqlite3.connect(sys.argv[1]).execute('select count(*) from experiences').fetchone()[0])" $growthDb 2>$null)
    Check "L1 experiences" ($n -gt 0) "$n row(s)"
    $cal = AsInt (& python -c "import sqlite3,sys;print(sqlite3.connect(sys.argv[1]).execute('select count(*) from experiences where calibrated_at is not null').fetchone()[0])" $growthDb 2>$null)
    Check "L2 calibrated" ($cal -gt 0) "$cal row(s)" -WarnOnly
}

# per-project session counts against the payload baseline
$manifestPath = Join-Path $RepoRoot "migration\MANIFEST.txt"
if ((Test-Path $manifestPath) -and (Test-Path $DataHome)) {
    $inPayload = $false
    foreach ($line in (Get-Content $manifestPath -Encoding UTF8)) {
        if ($line -match 'Per-project payload') { $inPayload = $true; continue }
        if ($line -match 'Critical file hashes') { $inPayload = $false }
        if (-not $inPayload) { continue }
        if ($line -match '^\s+(\S+)\s+db\s+([\d,]+) bytes\s+sessions/\s+(\d+) md') {
            $proj = $Matches[1]; $wantMd = [int]$Matches[3]
            $sess = Join-Path $DataHome "projects\$proj\sessions"
            $gotMd = if (Test-Path $sess) { (Get-ChildItem $sess -File).Count } else { 0 }
            Check "  $proj sessions" ($gotMd -ge $wantMd) "$gotMd md (payload baseline $wantMd)"
        }
    }
}

# ---- 5. growth baseline ------------------------------------------------------
# The repo's growth/ is a published union of every machine's growth. If this
# machine has not absorbed it, the council runs on an older generation of
# expert perspectives than the checkout contains - which is the one thing
# "clone the repo" is supposed to make impossible. growth-status --json writes
# straight to stdout (not through Rich, which would wrap and break the JSON).
Section "growth baseline"
$repoBaseline = Join-Path $RepoRoot "growth\role_overrides.yaml"
Check "repo baseline present" (Test-Path $repoBaseline)

if ((Test-Path $repoBaseline) -and (Get-Command forge-council -ErrorAction SilentlyContinue)) {
    $status = $null
    try {
        $status = (& forge-council growth-status --json 2>$null | Out-String) | ConvertFrom-Json
    } catch { $status = $null }

    if (-not $status) {
        Check "growth-status readable" $false "could not parse growth-status --json" -WarnOnly
    } else {
        $pullExp = @($status.experiences.only_baseline).Count
        $pullRoles = @($status.evolved_roles.only_baseline).Count
        $pushExp = @($status.experiences.only_local).Count
        $pushRoles = @($status.evolved_roles.only_local).Count
        $pullDetail = "pull would add {0} experience(s), {1} role(s) - run: forge-council growth-import" -f $pullExp, $pullRoles
        Check "baseline absorbed" (($pullExp -eq 0) -and ($pullRoles -eq 0)) $pullDetail
        $pushDetail = "push would add {0} experience(s), {1} role(s) - run: forge-council growth-export" -f $pushExp, $pushRoles
        Check "local growth published" (($pushExp -eq 0) -and ($pushRoles -eq 0)) $pushDetail -WarnOnly
    }
}

# ---- 6. model link -----------------------------------------------------------
Section "model link"
$tcp = New-Object System.Net.Sockets.TcpClient
$proxyUp = $false
try {
    $iar = $tcp.BeginConnect("127.0.0.1", 15721, $null, $null)
    $proxyUp = $iar.AsyncWaitHandle.WaitOne(1500, $false) -and $tcp.Connected
} catch { $proxyUp = $false } finally { $tcp.Close() }
$proxyDetail = ""
if (-not $proxyUp) { $proxyDetail = "start cc-switch; enable local proxy" }
Check "cc-switch proxy 127.0.0.1:15721" $proxyUp $proxyDetail

if (Test-Path (Join-Path $env:USERPROFILE ".cc-switch\cc-switch.db")) {
    Check "cc-switch config present" $true
} else {
    Check "cc-switch config present" $false "~/.cc-switch missing - copy it or re-enter provider keys" -WarnOnly
}

# ---- 7. git hooks + tests ----------------------------------------------------
Section "repo hygiene"
$hooksPath = (& git -C $RepoRoot config core.hooksPath 2>$null)
Check "core.hooksPath" ($hooksPath -eq ".githooks") "$hooksPath" -WarnOnly

if ($WithTests) {
    Write-Host "  running pytest (this takes a while)..." -ForegroundColor DarkGray
    & python -m pytest -q --no-header -p no:cacheprovider 2>&1 | Select-Object -Last 3 | ForEach-Object { Write-Host "    $_" }
    Check "pytest suite" ($LASTEXITCODE -eq 0)
}

# ---- summary -----------------------------------------------------------------
Write-Host ""
if ($script:Fails -eq 0) {
    Write-Host ("ALL CHECKS PASSED ({0} warning(s))" -f $script:Warns) -ForegroundColor Green
    Write-Host "Next: forge-council discuss 'connectivity check' -r SystemArchitect -n 1"
    exit 0
} else {
    Write-Host ("{0} CHECK(S) FAILED ({1} warning(s))" -f $script:Fails, $script:Warns) -ForegroundColor Red
    exit 1
}
