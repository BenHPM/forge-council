<#
Restores the migration payload (migration/) into the current user's profile.

Run this on the NEW machine, from the repo root. Idempotent: safe to re-run.

What it does
  1. Verifies the payload against migration/MANIFEST.txt (SHA256 of the two
     growth files) BEFORE copying anything.
  2. Merges ~/.forge-council by session id (union by default, -Prune to let the
     payload win; review history + L1/L2/L3 growth data).
  3. Restores the non-repo parts of ~/.claude (CLAUDE.md, play-sound.ps1, mp3
     hooks, skills/, projects/*/memory/, settings.json).
  4. Places the payload's config.yaml as <repo>/config.yaml when this machine has
     none (it is gitignored, so the payload is its only channel; a local file is
     never overwritten - the payload version lands as config.yaml.incoming).
  5. Absorbs the repo's growth/ baseline (forge-council growth-import), so the
     clone also carries the growth published by other machines. Skip with
     -SkipGrowthSync. Needs 'pip install -e .' to have run already.

Payload scope
  A payload is a snapshot of the packing machine, and a restore re-materialises
  whatever it holds, so the narrow default matters. Two rules:
    - persistent memory: only THIS project's, unless -AllProjectMemory is passed.
    - the seven council skills: never, whatever the payload holds (they come from
      the repo through link-skills.ps1).
  The own-project memory is also re-keyed to this machine's project slug: Claude Code
  reads memory only from ~/.claude/projects/<this machine's slug>/memory/, while the
  payload stores it under a path-independent project key.

Dry run
  -DryRun prints every copy it would make and writes nothing - it replaces the
  write primitives for the run instead of trusting each call site to check a flag,
  so a restore plan can be reviewed before it touches a machine.

Skills
  Only the ESSENTIAL skills are installed by default - the ones an instruction file
  depends on (~/.claude/CLAUDE.md names vision). The payload carries the rest (~50
  third-party skills) and they stay uninstalled until asked for: -Skill name1,name2,
  or -AllSkills. "Install what is useful, not what is plentiful."

Merge policy - never silently destroys local work
  - ~/.forge-council sessions: merged BY ID. The default is a union - every session
    the payload has and this store lacks is added, nothing local is removed, and
    running it twice adds nothing. -Prune makes the payload authoritative instead
    (local sessions it lacks are deleted, with their transcripts and experiences);
    -Force replaces the whole data tree with the payload's, after backing it up to
    <target>.bak-<timestamp>.
  - growth/: the payload's snapshot is placed only when this machine has none - the
    repo's growth/ text baseline is the union channel (growth-import, below).
  - ~/.claude files: copied when absent. When a local file differs, the payload
    version lands next to it as <name>.incoming instead of overwriting.
  - ~/.claude/skills/<name>: a local REAL directory is never replaced; the
    payload copy is skipped and reported.
  - growth/ baseline: a union. Nothing local is removed and a local evolution
    is never overwritten by a published one.

Keep this file pure ASCII - Windows PowerShell 5.1 reads .ps1 as the system
ANSI codepage and non-ASCII breaks string literals at parse time.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [string]$ClaudeHome,
    [string]$DataHome,
    [switch]$Force,
    [switch]$SkipHashCheck,
    [switch]$SkipGrowthSync,
    # Restore EVERY project's memory found in the payload (default: only this project's
    # -- see the scope note in step 3c for why the default is deliberately narrow).
    [switch]$AllProjectMemory,
    # Print what a restore would do and write nothing. Named -DryRun rather than
    # -WhatIf: this script does not implement ShouldProcess, and a -WhatIf that
    # behaves like a normal switch is a trap.
    [switch]$DryRun,
    # Treat the payload as authoritative for sessions: delete local ones it does not
    # carry, together with their transcripts and their experiences (data-hygiene R5).
    # Off by default because it deletes; the default is a union.
    [switch]$Prune,
    # Install every skill the payload carries. Default: only the essential ones (the
    # skills an instruction file depends on). The rest stay in the payload and are
    # installable on demand, because this machine's rule is "install what is useful".
    [switch]$AllSkills,
    # Install specific skills by name, comma-separated: -Skill lark-doc,docx
    [string]$Skill
)

$ErrorActionPreference = "Stop"

if (-not $RepoRoot) { $RepoRoot = Split-Path -Parent $PSScriptRoot }
if (-not $ClaudeHome) { $ClaudeHome = Join-Path $env:USERPROFILE ".claude" }
if (-not $DataHome) { $DataHome = Join-Path $env:USERPROFILE ".forge-council" }

$Payload = Join-Path $RepoRoot "migration"
$PayloadData = Join-Path $Payload "forge-council"
$PayloadClaude = Join-Path $Payload "claude-home"

# Council-skill detection and the "is this our project?" predicate are shared with
# pack-migration.ps1 and verify-deployment.ps1 -- see that file for why the payload
# scope must be defined in exactly one place. The seven council skills come from the
# repo through link-skills.ps1, never from the payload.
. (Join-Path $PSScriptRoot "lib\payload-common.ps1")

# A dry run must be UNABLE to write, not merely careful. Rather than guard every
# call site (thirteen of them, and the one nobody remembers is the bug), the write
# primitives themselves are replaced for the run: PowerShell resolves a function
# before a cmdlet of the same name, and before an external command, so the copies
# below become reporters. Defined only in this branch, so the real path is untouched.
#
# Two writes are not cmdlets and are guarded where they are: settings.json is
# written through [System.IO.File]::WriteAllText, and the growth baseline step
# shells out to forge-council growth-import.
$script:Planned = New-Object System.Collections.Generic.List[string]
if ($DryRun) {
    function Copy-Item {
        param([Parameter(Position = 0)]$Path, [Parameter(Position = 1)]$Destination,
              [switch]$Recurse, [switch]$Force)
        [void]$script:Planned.Add(("copy  {0} -> {1}" -f $Path, $Destination))
        Write-Host ("  DRY  copy  {0} -> {1}" -f $Path, $Destination)
    }
    function New-Item {
        param([Parameter(Position = 0)]$Path, [string]$ItemType, [switch]$Force)
        Write-Host ("  DRY  mkdir {0}" -f $Path)
    }
    function robocopy {
        param([Parameter(Position = 0)]$Source, [Parameter(Position = 1)]$Destination,
              [Parameter(ValueFromRemainingArguments = $true)]$Rest)
        # The callers check $LASTEXITCODE right after; a function does not set it, so
        # clear it explicitly or a stale value from an earlier native command trips
        # the "robocopy failed" guard.
        $global:LASTEXITCODE = 0
        [void]$script:Planned.Add(("tree  {0} -> {1}" -f $Source, $Destination))
        Write-Host ("  DRY  copy tree  {0} -> {1}" -f $Source, $Destination)
    }
    Write-Host "DRY RUN - nothing will be written. This is the plan:" -ForegroundColor Yellow
}

$script:Problems = 0
function Report { param([string]$Message) Write-Host $Message }
function Warn   { param([string]$Message) $script:Problems++; Write-Warning $Message }

function ConvertTo-HashtableDeep {
    param($Object)
    if ($null -eq $Object) { return $null }
    if ($Object -is [System.Management.Automation.PSCustomObject]) {
        $ht = [ordered]@{}
        foreach ($p in $Object.PSObject.Properties) { $ht[$p.Name] = ConvertTo-HashtableDeep $p.Value }
        return $ht
    }
    if (($Object -is [System.Collections.IEnumerable]) -and ($Object -isnot [string])) {
        $list = New-Object System.Collections.ArrayList
        foreach ($item in $Object) { [void]$list.Add((ConvertTo-HashtableDeep $item)) }
        return , $list
    }
    return $Object
}

function Merge-Missing {
    param($Local, $Payload, [string]$Prefix, $Added)
    foreach ($k in $Payload.Keys) {
        $path = if ($Prefix) { "$Prefix.$k" } else { $k }
        if (-not $Local.Contains($k)) {
            $Local[$k] = $Payload[$k]
            [void]$Added.Add($path)
        } elseif (($Local[$k] -is [System.Collections.IDictionary]) -and
                  ($Payload[$k] -is [System.Collections.IDictionary])) {
            Merge-Missing -Local $Local[$k] -Payload $Payload[$k] -Prefix $path -Added $Added
        }
    }
}

# settings.json is rewritten by cc-switch on every provider switch, so it is
# never copied over a local file: only keys the local file is missing get added.
# Profile paths are retargeted when the new machine's user name differs. A
# missing local file is the common case (fresh machine) and goes through the
# same path so the retargeting always runs.
function Merge-Settings {
    param([string]$PayloadFile, [string]$TargetFile, [string]$SourceProfile)

    $payloadText = [System.IO.File]::ReadAllText($PayloadFile)
    $payload = ConvertTo-HashtableDeep ($payloadText | ConvertFrom-Json)

    $existed = Test-Path $TargetFile
    $local = $null
    if ($existed) {
        $local = ConvertTo-HashtableDeep ([System.IO.File]::ReadAllText($TargetFile) | ConvertFrom-Json)
    } else {
        $local = [ordered]@{}
    }

    if ($SourceProfile -and ($SourceProfile -ne $env:USERPROFILE)) {
        $oldEsc = $SourceProfile.Replace('\', '\\')
        $newEsc = $env:USERPROFILE.Replace('\', '\\')
        $payloadText = $payloadText.Replace($oldEsc, $newEsc)
        $payload = ConvertTo-HashtableDeep ($payloadText | ConvertFrom-Json)
        Report ("  settings.json: retargeted {0} -> {1}" -f $SourceProfile, $env:USERPROFILE)
    }

    $added = New-Object System.Collections.Generic.List[string]
    Merge-Missing -Local $local -Payload $payload -Prefix "" -Added $added

    if ($existed -and $added.Count -eq 0) {
        Report "  ok       settings.json (local file already has every key)"
        return
    }

    if ($DryRun) {
        # Not a cmdlet call, so the shadow functions above cannot cover it.
        $action = if ($existed) { "merge into" } else { "create" }
        Report ("  DRY      would {0} settings.json (added: {1})" -f $action, ($added -join ", "))
        return
    }

    if ($existed) {
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        Copy-Item $TargetFile -Destination "$TargetFile.bak-$stamp" -Force
        Report ("  merged   settings.json (backup: settings.json.bak-{0})" -f $stamp)
    } else {
        Report "  created  settings.json"
    }

    $json = $local | ConvertTo-Json -Depth 20
    [System.IO.File]::WriteAllText($TargetFile, $json, (New-Object System.Text.UTF8Encoding($false)))
    Report ("           added: {0}" -f ($added -join ", "))
    Report "           cc-switch rewrites the ANTHROPIC_* keys on its next provider switch"
}

if (-not (Test-Path $Payload)) {
    throw "Payload not found: $Payload - was the repo cloned with migration/ present?"
}

# ---- 1. Payload integrity ----------------------------------------------------
$manifestPath = Join-Path $Payload "MANIFEST.txt"
$sourceProfile = $null
$payloadMemoryScope = $null      # 'this-project' / 'all-projects' / $null on older payloads
if (Test-Path $manifestPath) {
    $manifest = Get-Content -Path $manifestPath -Encoding UTF8
    foreach ($line in $manifest) {
        if ($line -match '^Source:\s+(\S.*)$') { $sourceProfile = $Matches[1].Trim() }
        if ($line -match '^Memory scope:\s+(\S+)') { $payloadMemoryScope = $Matches[1].Trim() }
    }
}

if (-not $SkipHashCheck -and (Test-Path $manifestPath)) {
    Report "Verifying payload against MANIFEST.txt..."
    $inHashes = $false
    $checked = 0
    $hashFailures = 0
    foreach ($line in $manifest) {
        if ($line -match 'Critical file hashes') { $inHashes = $true; continue }
        if (-not $inHashes) { continue }
        if ($line -match '^\s+(\S+)\s+([0-9A-Fa-f]{64})\s*$') {
            $rel = $Matches[1].Replace('\', [IO.Path]::DirectorySeparatorChar)
            $want = $Matches[2].ToUpper()
            $file = Join-Path $PayloadData $rel
            if (-not (Test-Path $file)) { Warn "  MISSING in payload: $rel"; $hashFailures++; continue }
            $got = (Get-FileHash -Path $file -Algorithm SHA256).Hash
            if ($got -ne $want) {
                Warn "  HASH MISMATCH: $rel`n    expected $want`n    actual   $got"
                $hashFailures++
            } else {
                Report ("  ok  {0}" -f $rel)
                $checked++
            }
        }
    }
    if ($hashFailures -gt 0) {
        # Stop here, before anything is written: "verify before copying, and do not
        # touch the target if the payload is bad" is what this script promises, and
        # a warning that then copies anyway is not that promise. -SkipHashCheck is
        # the documented way to override deliberately.
        throw ("Payload failed its integrity check ({0} file(s) missing or altered). " -f $hashFailures) +
              "Nothing was written. Re-pack on the machine that holds the data, or pass -SkipHashCheck to override."
    }
    if ($checked -eq 0 -and $script:Problems -eq 0) {
        Warn "  no hashes parsed from MANIFEST.txt - payload may be malformed"
    }
} else {
    Report "Skipping hash check."
}

# ---- 2. ForgeCouncil data ----------------------------------------------------
Report ""
Report "=== ~/.forge-council ==="

# Session merging is by id, in scripts/lib/merge_sessions.py. A session's identity
# is its id, so "the source deleted it" and "this machine never had it" stop looking
# the same - which is what the old file-by-file copy could never express, and why a
# session deleted on one machine came back on the next restore.
#
#   default        union: add what this store lacks, remove nothing
#   -Prune         the payload is authoritative: delete local sessions it does not
#                  carry, with their transcripts and their experiences (R5)
#   -Force         replace the whole ~/.forge-council tree with the payload's
#                  (backed up first) - for a deliberate reset, not for a merge
$MergeHelper = Join-Path $PSScriptRoot "lib\merge_sessions.py"
$GrowthDb = Join-Path $DataHome "growth\experiences.db"

function Invoke-SessionMerge {
    param([string]$ArchiveDir, [string]$LiveDir, [switch]$PruneSessions, [switch]$Plan)
    $mergeArgs = @($MergeHelper, "--archive", $ArchiveDir, "--live", $LiveDir)
    if ($PruneSessions) { $mergeArgs += "--prune" }
    if ($Plan) { $mergeArgs += "--dry-run" }
    if (Test-Path $GrowthDb) { $mergeArgs += @("--growth-db", $GrowthDb) }
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"   # the helper reports failures as JSON
    try {
        $raw = (& python @mergeArgs 2>&1 | Out-String)
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    $parsed = $null
    try { $parsed = ($raw | ConvertFrom-Json) } catch { $parsed = $null }
    return @{ Code = $code; Raw = $raw.Trim(); Data = $parsed }
}

$targetHasData = (Test-Path $DataHome) -and
                 ((Get-ChildItem -Path $DataHome -Recurse -File -Force -ErrorAction SilentlyContinue |
                   Measure-Object).Count -gt 0)

if ($Force) {
    if ($targetHasData) {
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $backup = "$DataHome.bak-$stamp"
        Report "  backing up existing data -> $backup"
        robocopy $DataHome $backup /E /COPY:DAT /R:1 /W:1 /NFL /NDL /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "backup failed (exit $LASTEXITCODE)" }
    }
    if (-not $DryRun) {
        robocopy $PayloadData $DataHome /E /COPY:DAT /R:2 /W:1 /NFL /NDL /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "restore failed (exit $LASTEXITCODE): $PayloadData" }
    }
    $restored = if (Test-Path $DataHome) {
        (Get-ChildItem -Path $DataHome -Recurse -File -Force | Measure-Object).Count } else { 0 }
    Report ("  -Force: replaced the data tree from the payload ({0} file(s))" -f $restored)
} else {
    if ($targetHasData) {
        Report ("  {0} already holds data - merging by session id (nothing is removed)" -f $DataHome)
    }
    if (-not $DryRun -and -not (Test-Path $DataHome)) {
        New-Item -ItemType Directory -Path $DataHome -Force | Out-Null
    }

    $payloadProjects = Join-Path $PayloadData "projects"
    $added = 0; $kept = 0; $pruned = 0; $mdPlaced = 0
    if (Test-Path $payloadProjects) {
        foreach ($project in (Get-ChildItem -Path $payloadProjects -Directory | Sort-Object Name)) {
            if (-not (Test-Path (Join-Path $project.FullName "forge_council.db"))) {
                # A project can be registered without ever having run a discussion
                # (only a .project-marker). Nothing to merge, and not a problem.
                Report ("  {0:<24} no store in the payload - nothing to merge" -f $project.Name)
                continue
            }
            $liveDir = Join-Path (Join-Path $DataHome "projects") $project.Name
            $res = Invoke-SessionMerge -ArchiveDir $project.FullName -LiveDir $liveDir `
                                       -PruneSessions:$Prune -Plan:$DryRun
            if ($res.Code -ne 0 -or $null -eq $res.Data -or $res.Data.error) {
                $detail = if ($res.Data.error) { $res.Data.error } else { $res.Raw }
                Warn ("  {0}: merge failed (exit {1}): {2}" -f $project.Name, $res.Code, $detail)
                continue
            }
            $nAdded = @($res.Data.added).Count
            $nPruned = @($res.Data.pruned).Count
            $added += $nAdded; $kept += [int]$res.Data.kept
            $pruned += $nPruned; $mdPlaced += [int]$res.Data.markdown_placed
            $verb = if ($DryRun) { "would add" } else { "added" }
            Report ("  {0:<24} {1} {2} session(s), {3} already present, {4} transcript(s) placed" -f
                    $project.Name, $verb, $nAdded, [int]$res.Data.kept, [int]$res.Data.markdown_placed)
            if ($nPruned -gt 0) {
                $verb = if ($DryRun) { "would prune" } else { "pruned" }
                Report ("  {0:<24}   {1} {2} session(s): {3}" -f $project.Name, $verb, $nPruned,
                        ((@($res.Data.pruned) | Select-Object -First 5) -join ", "))
                if ([int]$res.Data.pruned_experiences -gt 0) {
                    Report ("  {0:<24}   and {1} experience(s) with them (R5)" -f
                            $project.Name, [int]$res.Data.pruned_experiences)
                }
            }
        }
        # A local project with no counterpart in the payload is KEPT and reported:
        # packing from a machine that happens not to have that project is not a
        # statement that the project was deleted, and -Prune must not turn one
        # machine's narrower view into another machine's data loss.
        $liveProjectsDir = Join-Path $DataHome "projects"
        if (Test-Path $liveProjectsDir) {
            $payloadNames = @(Get-ChildItem -Path $payloadProjects -Directory | ForEach-Object { $_.Name })
            foreach ($liveProject in (Get-ChildItem -Path $liveProjectsDir -Directory | Sort-Object Name)) {
                if ($payloadNames -contains $liveProject.Name) { continue }
                Warn ("  {0}: not in the payload - kept as-is (prune is per project)" -f $liveProject.Name)
            }
        }
        $headline = if ($DryRun) { "would merge" } else { "merged" }
        Report ("  {0}: +{1} session(s), {2} already here, {3} transcript(s), {4} pruned" -f
                $headline, $added, $kept, $mdPlaced, $pruned)
    } else {
        Warn "  payload has no projects/ - no session data to merge"
    }

    # The growth layer has its own union channel: the repo's growth/ text baseline,
    # absorbed by growth-import below. So the payload's snapshot is only placed when
    # this machine has none - overwriting a live growth db would drop local history
    # that no text baseline has seen yet.
    $payloadGrowth = Join-Path $PayloadData "growth"
    $liveGrowth = Join-Path $DataHome "growth"
    if (Test-Path $payloadGrowth) {
        if (-not $DryRun -and -not (Test-Path $liveGrowth)) {
            New-Item -ItemType Directory -Path $liveGrowth -Force | Out-Null
        }
        foreach ($f in @("experiences.db", "role_overrides.yaml")) {
            $src = Join-Path $payloadGrowth $f
            $dst = Join-Path $liveGrowth $f
            if (-not (Test-Path $src)) { continue }
            if (Test-Path $dst) {
                Report ("  growth\{0}: kept local (the text baseline is the union channel)" -f $f)
            } elseif ($DryRun) {
                Report ("  DRY      would place growth\{0}" -f $f)
            } else {
                Copy-Item $src -Destination $dst -Force
                Report ("  placed   growth\{0}" -f $f)
            }
        }
    }

    # Stray root files of the data dir (context dumps from past reviews) - additive,
    # never overwritten.
    foreach ($src in (Get-ChildItem -Path $PayloadData -File -Force -ErrorAction SilentlyContinue)) {
        $dst = Join-Path $DataHome $src.Name
        if (Test-Path $dst) { continue }
        if ($DryRun) { Report ("  DRY      would place {0}" -f $src.Name) }
        else { Copy-Item $src.FullName -Destination $dst -Force; Report ("  placed   {0}" -f $src.Name) }
    }

    foreach ($f in @("experiences.db", "role_overrides.yaml")) {
        $p = Join-Path $liveGrowth $f
        if (Test-Path $p) {
            Report ("  ok  growth\{0} ({1:N0} bytes)" -f $f, (Get-Item $p).Length)
        } else {
            Warn ("  MISSING after restore: growth\{0} - the growth loop has no input" -f $f)
        }
    }
}

# ---- 3. Claude home ----------------------------------------------------------
Report ""
Report "=== ~/.claude ==="
if (-not (Test-Path $PayloadClaude)) {
    Warn "  payload has no claude-home/ - skipping"
} else {
    New-Item -ItemType Directory -Path $ClaudeHome -Force | Out-Null

    # 3a. top-level files
    Get-ChildItem -Path $PayloadClaude -File -Force | ForEach-Object {
        $dest = Join-Path $ClaudeHome $_.Name

        # settings.json always goes through the merge path, even when absent
        # locally, so the profile paths get retargeted on a differently-named user.
        if ($_.Name -eq "settings.json") {
            Merge-Settings -PayloadFile $_.FullName -TargetFile $dest -SourceProfile $sourceProfile
            return
        }

        if (-not (Test-Path $dest)) {
            Copy-Item $_.FullName -Destination $dest -Force
            Report ("  copied   {0}" -f $_.Name)
            return
        }
        $same = (Get-FileHash $_.FullName -Algorithm SHA256).Hash -eq
                (Get-FileHash $dest -Algorithm SHA256).Hash
        if ($same) {
            Report ("  ok       {0} (identical)" -f $_.Name)
        } else {
            Copy-Item $_.FullName -Destination "$dest.incoming" -Force
            Report ("  CONFLICT {0} differs -> wrote {0}.incoming, kept local" -f $_.Name)
        }
    }

    # 3b. skills - never clobber a local real directory
    $ps = Join-Path $PayloadClaude "skills"
    if (Test-Path $ps) {
        $wanted = @()
        if ($Skill) { $wanted = @($Skill -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }
        $copied = 0; $kept = 0; $deferred = @()
        Get-ChildItem -Path $ps -Directory | Sort-Object Name | ForEach-Object {
            if ($councilSkills -contains $_.Name -or (Test-CouncilSkill $_.FullName)) {
                Warn ("  skills\{0} is a copy of a repo-owned council skill - skipped (the repo supplies it)" -f $_.Name)
                return
            }
            if (-not $AllSkills -and -not (Test-EssentialSkill $_.Name) -and ($wanted -notcontains $_.Name)) {
                $deferred += $_.Name
                return
            }
            $dest = Join-Path (Join-Path $ClaudeHome "skills") $_.Name
            if (Test-Path $dest) {
                $kept++
                Report ("  kept     skills\{0} (local copy exists)" -f $_.Name)
            } else {
                robocopy $_.FullName $dest /E /COPY:DAT /R:1 /W:1 /NFL /NDL /NP | Out-Null
                if ($LASTEXITCODE -ge 8) { throw "skill copy failed: $($_.Name)" }
                $copied++
            }
        }
        Report ("  skills: {0} installed, {1} kept local, {2} left in the payload" -f
                $copied, $kept, $deferred.Count)
        if ($deferred.Count -gt 0) {
            Report "  skills: install on demand - -AllSkills for all of them, or -Skill name1,name2"
            Report ("          e.g. " + (($deferred | Select-Object -First 8) -join ", "))
        }
    }

    # 3c. persistent memory
    #
    # SCOPE: only THIS project's memory by default. The payload is a *snapshot* of the
    # packing machine at pack time, so restoring every memory dir it happens to contain
    # re-creates memories the user deliberately deleted -- on a machine that never had
    # them. Real incident, 2026-10-02: 13 project memory dirs reappeared on the new
    # machine after a restore, 12 of them belonging to other projects.
    # Pass -AllProjectMemory to restore the whole set.
    $pp = Join-Path $PayloadClaude "projects"
    if (Test-Path $pp) {
        # The payload stores this project's memory under a path-independent key
        # ("forgecouncil" - see pack-migration.ps1), while Claude Code reads memory from
        # ~/.claude/projects/<this machine's slug>/memory/ ("d--Projects-forge-council").
        # The key is therefore only an identifier: the own-project memory is re-keyed to
        # this machine's slug on the way in. Skipping that step leaves the files on disk
        # and the assistant starting blank - which is what happened on 2026-10-02 and had
        # to be fixed by hand afterwards.
        $localSlug = Get-ProjectSlug $RepoRoot
        $destRoot = Join-Path $ClaudeHome "projects"
        $existing = Get-ChildItem -Path $destRoot -Directory -ErrorAction SilentlyContinue |
                    Where-Object { $_.Name -eq $localSlug } | Select-Object -First 1
        if ($existing) { $localSlug = $existing.Name }   # keep the case Claude Code used

        $memCopied = 0; $memConflict = 0; $memMatched = 0; $memSkipped = @()
        Get-ChildItem -Path $pp -Directory | Sort-Object Name | ForEach-Object {
            $own = Test-OwnProjectDir $_.Name $RepoRoot
            if (-not $AllProjectMemory -and -not $own) {
                $memSkipped += $_.Name
                return
            }
            $src = Join-Path $_.FullName "memory"
            if (-not (Test-Path $src)) { return }
            $memMatched++

            $destName = if ($own) { $localSlug } else { $_.Name }
            if ($destName -ne $_.Name) {
                Report ("  memory: re-keyed {0} -> {1} (this machine's memory dir)" -f $_.Name, $destName)
            }
            $dest = Join-Path (Join-Path $destRoot $destName) "memory"
            New-Item -ItemType Directory -Path $dest -Force | Out-Null

            # -Recurse: pack copies the memory tree whole, so restoring only its top
            # level would drop anything below it.
            Get-ChildItem -Path $src -File -Recurse -Force | ForEach-Object {
                $rel = $_.FullName.Substring($src.Length).TrimStart('\', '/')
                $d = Join-Path $dest $rel
                $parent = Split-Path -Parent $d
                if (-not (Test-Path $parent)) {
                    New-Item -ItemType Directory -Path $parent -Force | Out-Null
                }
                if (-not (Test-Path $d)) {
                    Copy-Item $_.FullName -Destination $d -Force
                    $memCopied++
                } elseif ((Get-FileHash $_.FullName -Algorithm SHA256).Hash -ne
                          (Get-FileHash $d -Algorithm SHA256).Hash) {
                    Copy-Item $_.FullName -Destination "$d.incoming" -Force
                    $memConflict++
                }
            }
        }
        Report ("  memory: {0} file(s) copied, {1} conflict(s) written as .incoming" -f $memCopied, $memConflict)
        if ($memMatched -eq 0 -and -not $AllProjectMemory) {
            $expect = "the key '{0}' or this machine's slug '{1}'" -f (Get-ProjectName $RepoRoot), $localSlug
            Warn ("  memory: nothing in the payload belongs to this project - expected {0}." -f $expect)
            Report ("  memory: a payload packed before 2026-10-02 names that dir after the packing " +
                    "machine's path instead; re-pack it on the machine that holds the data.")
        }
        if ($memSkipped.Count -gt 0) {
            Report ("  memory: skipped {0} other project(s) in the payload -- pass -AllProjectMemory to restore them" -f $memSkipped.Count)
            if ($payloadMemoryScope -eq "this-project") {
                Warn ("  memory: yet the payload declares 'Memory scope: this-project', so those dirs " +
                      "should not be there - it was packed before the scope fix. Re-pack on the source " +
                      "machine (see docs/deployment.md section 5).")
            }
        }
    }
}

# ---- 4. Repo-local engine config ---------------------------------------------
# config.yaml is gitignored, so the payload is the only channel that can bring it
# across. Never overwrite a local one: it is machine-specific (which provider this
# box uses, what headers it needs) and a wrong one is worse than none.
Report ""
Report "=== repo config (config.yaml) ==="
$payloadConfig = Join-Path $Payload "config.yaml"
if (-not (Test-Path $payloadConfig)) {
    Report "  payload has no config.yaml - nothing to place"
} else {
    $targetConfig = Join-Path $RepoRoot "config.yaml"
    if (-not (Test-Path $targetConfig)) {
        Copy-Item $payloadConfig -Destination $targetConfig -Force
        Report "  copied   config.yaml (local engine config from the payload)"
    } else {
        $same = (Get-FileHash $payloadConfig -Algorithm SHA256).Hash -eq
                (Get-FileHash $targetConfig -Algorithm SHA256).Hash
        if ($same) {
            Report "  ok       config.yaml (identical)"
        } else {
            Copy-Item $payloadConfig -Destination "$targetConfig.incoming" -Force
            Report "  CONFLICT config.yaml differs -> wrote config.yaml.incoming, kept local"
            Report "           (the payload's provider/header settings may be what this machine needs; diff before replacing)"
        }
    }
}

# ---- 5. Growth baseline ------------------------------------------------------
# The repo's growth/ directory is a published baseline: the L1 experiences and
# L3 role overrides of every machine that ran growth-export. Absorbing it is
# what makes a clone an upgrade rather than a restore - the payload carries one
# machine's state, the baseline carries everyone's. Safe to run always: the
# import is a union, so it cannot remove or overwrite local growth.
Report ""
Report "=== growth baseline ==="
$growthBaseline = Join-Path $RepoRoot "growth"
if ($SkipGrowthSync) {
    Report "  skipped (-SkipGrowthSync)"
} elseif (-not (Test-Path (Join-Path $growthBaseline "role_overrides.yaml"))) {
    Report ("  no baseline at {0} - nothing published yet, skipping" -f $growthBaseline)
} else {
    $forge = Get-Command forge-council -ErrorAction SilentlyContinue
    if ($DryRun) {
        Report "  DRY    would run: forge-council growth-import"
        $forge = $null
    }
    if (-not $forge) {
        Warn ("  forge-council is not on PATH - cannot absorb the growth baseline. " +
              "Run 'pip install -e .' first, then: forge-council growth-import")
    } else {
        $out = & $forge.Source growth-import 2>&1
        $code = $LASTEXITCODE
        $out | ForEach-Object { Report ("  " + $_) }
        if ($code -ne 0) {
            Warn ("  growth-import exited {0}. The restored data is intact (the import " +
                  "is additive); re-run 'forge-council growth-import' to see why." -f $code)
        }
    }
}

# ---- 6. Summary --------------------------------------------------------------
Report ""
if ($DryRun) {
    Report ("DRY RUN complete: {0} copy action(s) planned, nothing was written." -f $script:Planned.Count)
    foreach ($line in ($script:Planned | Select-Object -First 15)) { Report ("  " + $line) }
    if ($script:Planned.Count -gt 15) { Report ("  ... and {0} more" -f ($script:Planned.Count - 15)) }
    Report "Re-run without -DryRun to apply."
    exit 0
}
if ($script:Problems -gt 0) {
    Write-Warning ("Restore finished with {0} warning(s) - read them before continuing." -f $script:Problems)
} else {
    Report "Restore finished cleanly."
}
