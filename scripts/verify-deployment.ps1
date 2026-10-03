<#
Post-deployment check for a new machine. Answers one question: is this box
actually able to run a council discussion right now?

Run from the repo root:

    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\verify-deployment.ps1

Exit code 0 = every check passed. Exit code 1 = at least one FAIL (warnings do
not fail the run). Pass -WithTests to also run the pytest suite (slow).

Besides the live machine, this also asserts the committed payload (section
"payload scope"): that migration/ carries this project's memory, no copy of a
repo-owned council skill, no credential the scan can recognise, and - if it
carries one - that this machine actually received its config.yaml. That scope is
what restore-migration.ps1 enforces, and a violation is fixed by re-packing on the
source machine - see docs/deployment.md section 5.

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

# Council-skill detection and the "is this our project?" predicate are shared with
# pack-migration.ps1 and restore-migration.ps1, so the scope this script asserts is
# the very scope those two enforce.
. (Join-Path $PSScriptRoot "lib\payload-common.ps1")
. (Join-Path $PSScriptRoot "lib\secret-patterns.ps1")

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

# ---- 1b. payload scope ------------------------------------------------------
# The payload is committed to git and is a *snapshot*: whatever it holds is
# re-materialised by every restore, on every machine. So its scope is asserted here
# rather than trusted. A payload carrying another project's memory, or a copy of a
# repo-owned council skill, is exactly the 2026-10-02 failure: one restore brought
# back 13 memory dirs and 8 skill copies that had been deleted on purpose.
Section "payload scope"
$payloadClaude = Join-Path $RepoRoot "migration\claude-home"

# pack-migration.ps1 writes the payload's scope into MANIFEST.txt, so a wide payload
# is distinguishable from a narrow one without running anything. No line at all means
# the payload predates the declaration (packed before 2026-10-02) - which is not a
# licence to carry everything, so it is asserted like any other scope.
$declaredScope = $null
$manifestPath = Join-Path $RepoRoot "migration\MANIFEST.txt"
if (Test-Path $manifestPath) {
    foreach ($line in (Get-Content $manifestPath -Encoding UTF8)) {
        if ($line -match '^Memory scope:\s+(\S+)') { $declaredScope = $Matches[1].Trim() }
    }
}

$ownSlug = Get-ProjectSlug $RepoRoot
$payloadProjects = Join-Path $payloadClaude "projects"
$ownMem = @(); $foreignMem = @()
if (Test-Path $payloadProjects) {
    foreach ($d in (Get-ChildItem -Path $payloadProjects -Directory | Sort-Object Name)) {
        if (Test-OwnProjectDir $d.Name $RepoRoot) { $ownMem += $d.Name } else { $foreignMem += $d.Name }
    }
}

if ($declaredScope -eq "all-projects") {
    Check "memory scope" $true ("declared all-projects - {0} dir(s) carried by design" -f $foreignMem.Count)
} elseif ($foreignMem.Count -eq 0) {
    $label = if ($declaredScope) { $declaredScope } else { "not declared" }
    Check "memory scope" $true ("{0} - {1} dir(s), all this project" -f $label, $ownMem.Count)
} else {
    Check "memory scope" $false ("{0} other project(s) ({1}) - re-pack on the source machine" -f
                                 $foreignMem.Count, (($foreignMem | Select-Object -First 3) -join ", "))
}

Check "payload carries this project" ($ownMem.Count -gt 0) ("expected a dir keyed '{0}' (or this machine's slug '{1}')" -f (Get-ProjectName $RepoRoot), $ownSlug) -WarnOnly

# A council skill copy here is never legitimate: the repo supplies all seven through
# link-skills.ps1, and a payload copy is a fork that stops tracking the repo.
$payloadSkills = Join-Path $payloadClaude "skills"
$skillCopies = @()
if (Test-Path $payloadSkills) {
    $skillCopies = @(Get-ChildItem -Path $payloadSkills -Directory |
        Where-Object { ($councilSkills -contains $_.Name) -or (Test-CouncilSkill $_.FullName) } |
        Sort-Object Name)
}
$skillDetail = if ($skillCopies.Count -eq 0) { "none" } else {
    "re-pack on the source machine - " + (($skillCopies | Select-Object -First 3) -join ", ") }
Check "no council skill copies in payload" ($skillCopies.Count -eq 0) $skillDetail

# A payload is committed to git, so a credential that got in is in history for
# good. pack-migration.ps1 refuses to pack a hit; this re-checks what is already
# committed, on the machine that pulled it.
$brokenPatterns = Test-SecretPatterns
if ($brokenPatterns.Count -gt 0) {
    Check "credential patterns" $false ("pattern(s) fail their own sample: " + ($brokenPatterns -join ", "))
} else {
    $payloadRoot = Join-Path $RepoRoot "migration"
    $latin1 = [System.Text.Encoding]::GetEncoding(28591)
    $secretHits = @()
    $scannedFiles = 0
    Get-ChildItem -Path $payloadRoot -Recurse -File -Force -ErrorAction SilentlyContinue | ForEach-Object {
        if ($_.Length -gt 64MB) { return }
        $scannedFiles++
        foreach ($name in (Get-SecretHits ([System.IO.File]::ReadAllText($_.FullName, $latin1)))) {
            $secretHits += ("{0} in {1}" -f $name, $_.FullName.Substring($payloadRoot.Length).TrimStart(''))
        }
    }
    $secretDetail = if ($secretHits.Count -eq 0) {
        "{0} file(s) scanned, {1} pattern(s)" -f $scannedFiles, $script:SecretPatterns.Count
    } else {
        "re-pack WITHOUT the file(s): " + (($secretHits | Select-Object -First 2) -join "; ")
    }
    Check "no credentials in payload" ($secretHits.Count -eq 0) $secretDetail
}

# SQLite sidecars are transient by design (-wal holds uncommitted pages, -shm is a
# shared-memory index) and pack excludes them, but ANY read-only connection to a WAL
# database recreates them - including a person inspecting the payload by hand. If
# one is committed, a restore from the .db alone can be missing its newest rows.
$sidecars = @(Get-ChildItem -Path (Join-Path $RepoRoot "migration") -Recurse -File -Force -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -like "*.db-shm" -or $_.Name -like "*.db-wal" -or $_.Name -like "*.db-journal" })
$sidecarDetail = if ($sidecars.Count -eq 0) { "none" } else {
    "delete them before committing: " + (($sidecars | Select-Object -First 3 | ForEach-Object { $_.Name }) -join ", ") }
Check "no SQLite sidecars in payload" ($sidecars.Count -eq 0) $sidecarDetail

# The payload's third-party skills are most of its bytes and nothing else can restore
# them (they are not in this repo; cc-switch's own skills table is empty, so they were
# not marketplace installs either). Reported: what the payload carries, split into the
# essentials (installed by default, because an instruction file names them) and the
# install-on-demand rest; whether every essential is actually present; what is
# available but not installed; and any LOCAL skill the payload does not have at all,
# because a machine move would silently lose that one.
$localSkillRoot = Join-Path $ClaudeHome "skills"
$payloadSkillRoot = Join-Path $payloadClaude "skills"
if ((Test-Path $payloadSkillRoot) -or (Test-Path $localSkillRoot)) {
    $payloadSkills = @()
    if (Test-Path $payloadSkillRoot) {
        $payloadSkills = @(Get-ChildItem -Path $payloadSkillRoot -Directory |
            Where-Object { ($councilSkills -notcontains $_.Name) -and -not (Test-CouncilSkill $_.FullName) })
    }
    $payloadBytes = ($payloadSkills | ForEach-Object {
        (Get-ChildItem $_.FullName -Recurse -File -Force -ErrorAction SilentlyContinue |
         Measure-Object -Property Length -Sum).Sum } | Measure-Object -Sum).Sum
    if (-not $payloadBytes) { $payloadBytes = 0 }
    Check "payload skill inventory" $true ("{0} skill(s), {1:N1} MB - the ones with no public source" -f
        $payloadSkills.Count, ($payloadBytes / 1MB))

    $payloadNames = @($payloadSkills | ForEach-Object { $_.Name })
    $localReal = @()
    $linkedSkills = @()
    if (Test-Path $localSkillRoot) {
        $candidates = @(Get-ChildItem -Path $localSkillRoot -Directory |
            Where-Object { ($councilSkills -notcontains $_.Name) -and -not (Test-CouncilSkill $_.FullName) })
        # A skill mounted from another repo is not supposed to be in the payload:
        # re-linking restores it, and a copy would block that link.
        $linkedSkills = @($candidates | Where-Object { (Get-Item $_.FullName -Force).LinkType -in @("Junction", "SymbolicLink") })
        $localReal = @($candidates |
            Where-Object { (Get-Item $_.FullName -Force).LinkType -notin @("Junction", "SymbolicLink") } |
            Sort-Object Name)
    }
    if ($linkedSkills.Count -gt 0) {
        Check "skills mounted from a repo" $true ("{0} - restore them by re-linking: {1}" -f
            $linkedSkills.Count, (($linkedSkills | Select-Object -First 3 | ForEach-Object { $_.Name }) -join ", "))
    }

    # The payload carries only the skills with NO public source (2026-10-03), so "local
    # but not in the payload" is the design here, not drift. What deserves a warning is
    # "not in the payload AND not recoverable" - and only the machine-level table knows
    # which is which. That table lives in the workstation repo and is READ, never copied
    # (one fact in one place). If it cannot be read, this says so instead of guessing.
    $docPath = Get-InfraSkillsDoc $RepoRoot
    $recoverable = Get-RecoverableSkills $docPath
    $localOnly = @($localReal | Where-Object { $payloadNames -notcontains $_.Name })
    $recoverableLocal = @($localOnly | Where-Object { Test-RecoverableSkill $_.Name $recoverable.Patterns })
    if (-not $recoverable.Ok) {
        Check "local skills not in the payload" $false ("cannot verify recoverability ({0}): {1} local skill(s) " -f
            $recoverable.Reason, $localOnly.Count + "are not in the payload - the authority is $docPath") -WarnOnly
    } else {
        $atRisk = @($localOnly | Where-Object { -not (Test-RecoverableSkill $_.Name $recoverable.Patterns) })
        Check "local skills not in the payload" $true ("{0} - {1} reinstallable from public sources, {2} other" -f
            $localOnly.Count, $recoverableLocal.Count, ($localOnly.Count - $recoverableLocal.Count))
        $atRiskDetail = if ($atRisk.Count -eq 0) { "none - a move would lose nothing that cannot be reinstalled" } else {
            "no public source and not in the payload ({0}): {1} - pack them" -f
                $atRisk.Count, (($atRisk | Select-Object -First 5 | ForEach-Object { $_.Name }) -join ", ") }
        Check "irrecoverable skills not in the payload" ($atRisk.Count -eq 0) $atRiskDetail -WarnOnly
    }

    # The payload's own skills are the ones nothing else can restore, so a machine holding
    # the payload should have them: a re-pack from a machine that lacks them would drop
    # them from the payload, and then they would exist nowhere.
    $localNames = @()
    if (Test-Path $localSkillRoot) {
        $localNames = @(Get-ChildItem -Path $localSkillRoot -Directory | ForEach-Object { $_.Name })
    }
    $missingHere = @($payloadSkills | Where-Object { $localNames -notcontains $_.Name })
    $missingDetail = if ($missingHere.Count -eq 0) { ($payloadNames -join ", ") } else {
        "{0} not installed here: {1} - the payload is their only copy, so a re-pack from this machine would drop them" -f
            $missingHere.Count, (($missingHere | ForEach-Object { $_.Name }) -join ", ") }
    Check "payload skills present here" ($missingHere.Count -eq 0) $missingDetail -WarnOnly
}

# config.yaml is gitignored, so the payload is its only channel. A machine that
# pulled the payload and did not get it will fail every model call with HTTP 400
# from a provider that wants an extra header - while every other check is green.
$payloadConfig = Join-Path $RepoRoot "migration\config.yaml"
$localConfig = Join-Path $RepoRoot "config.yaml"
if (-not (Test-Path $payloadConfig)) {
    Check "repo config (config.yaml)" $true "payload carries none (nothing to place)"
} elseif (-not (Test-Path $localConfig)) {
    Check "repo config (config.yaml)" $false ("payload carries one but <repo>\config.yaml is missing - " +
        "run scripts/restore-migration.ps1, or copy it: " +
        "Copy-Item migration\config.yaml config.yaml")
} else {
    $sameConfig = (Get-FileHash $payloadConfig -Algorithm SHA256).Hash -eq
                  (Get-FileHash $localConfig -Algorithm SHA256).Hash
    # The detail is printed on PASS as well as FAIL, so it has to read correctly
    # both ways.
    $configDetail = if ($sameConfig) { "identical to the payload" } else {
        "differs from the payload - provider/header settings may differ (payload version is at migration/config.yaml)" }
    Check "repo config (config.yaml)" $sameConfig $configDetail -WarnOnly
}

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

# ---- 4b. data hygiene --------------------------------------------------------
# docs/data-hygiene.md writes the rules down; nothing enforced them, so a machine
# could carry 0-round shells (R3) or experiences whose session no longer exists
# (R5) forever - and the payload carries both to the next machine.
Section "data hygiene"
$hygieneProbe = @'
import glob, json, os, sqlite3
home = os.path.expanduser("~")
ids, shells = set(), []
for db in glob.glob(os.path.join(home, ".forge-council", "projects", "*", "forge_council.db")):
    try:
        con = sqlite3.connect("file:" + db + "?mode=ro", uri=True)
        for (sid,) in con.execute("select id from discussions"):
            ids.add(sid)
        for (sid,) in con.execute("select id from discussions where rounds_count = 0"):
            shells.append(sid)
        con.close()
    except Exception:
        pass
orphans = []
uncalibrated = 0
gdb = os.path.join(home, ".forge-council", "growth", "experiences.db")
if os.path.exists(gdb):
    con = sqlite3.connect("file:" + gdb + "?mode=ro", uri=True)
    orphans = [s for (s,) in con.execute("select distinct session_id from experiences")
               if s and s not in ids]
    uncalibrated = con.execute(
        "select count(*) from experiences where calibrated_at is null").fetchone()[0]
    con.close()

# Freed pages are never returned by default (auto_vacuum=0), so a store keeps the
# sessions that were deleted from it. pack vacuums its own copies; this reports what
# the LIVE stores are still carrying around.
reclaimable_kb = 0
for db in glob.glob(os.path.join(home, ".forge-council", "projects", "*", "forge_council.db")):
    try:
        con = sqlite3.connect("file:" + db + "?mode=ro", uri=True)
        page = con.execute("pragma page_size").fetchone()[0]
        free = con.execute("pragma freelist_count").fetchone()[0]
        con.close()
        reclaimable_kb += page * free // 1024
    except Exception:
        pass
print(json.dumps({"sessions": len(ids), "shells": shells, "orphans": orphans,
                  "uncalibrated": uncalibrated, "reclaimable_kb": reclaimable_kb}))
'@
$hygiene = $null
try { $hygiene = ($hygieneProbe | python - 2>$null | Out-String) | ConvertFrom-Json } catch { $hygiene = $null }

if (-not $hygiene) {
    Check "data hygiene probe" $false "could not read the session stores" -WarnOnly
} else {
    # A shell is what a failed run leaves behind, so it is a WARN with the ids to
    # clean (R3) - a provider outage is not a deployment defect. An orphan means a
    # session was deleted without its experiences (R5), which corrupts the L2/L3
    # baseline, so it fails.
    $shellDetail = if (@($hygiene.shells).Count -eq 0) { "none" } else {
        "clean them (R3): " + (@($hygiene.shells) | Select-Object -First 3) -join ", " }
    Check "session shells (rounds=0)" (@($hygiene.shells).Count -eq 0) $shellDetail -WarnOnly
    $orphanDetail = if (@($hygiene.orphans).Count -eq 0) {
        "{0} session(s), no orphans" -f $hygiene.sessions
    } else {
        "orphan experiences reference deleted sessions (R5): " + ((@($hygiene.orphans) | Select-Object -First 3) -join ", ")
    }
    Check "no orphan experiences" (@($hygiene.orphans).Count -eq 0) $orphanDetail

    # Pending work, not a defect: uncalibrated experiences are L2's queue. It is
    # worth saying out loud before a migration, because a session that never got
    # calibrated loses its evidence if it is ever pruned.
    $uncal = [int]$hygiene.uncalibrated
    $uncalDetail = if ($uncal -eq 0) { "all calibrated" } else {
        "{0} experience(s) awaiting L2 - run: forge-council calibrate --all" -f $uncal }
    Check "L2 queue empty" ($uncal -eq 0) $uncalDetail -WarnOnly

    # Threshold, not zero: a store is allowed to have some free pages. 512 KB across
    # every project is where it stops being noise (~25% of the live stores).
    $reclaimKb = [int]$hygiene.reclaimable_kb
    $reclaimDetail = if ($reclaimKb -lt 512) { "{0} KB reclaimable" -f $reclaimKb } else {
        "{0:N0} KB of deleted rows still in the store files - VACUUM them (pack already vacuums its payload copies)" -f $reclaimKb }
    Check "reclaimable store space" ($reclaimKb -lt 512) $reclaimDetail -WarnOnly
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
