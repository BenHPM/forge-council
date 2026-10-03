<#
Packs ~/.forge-council plus the non-repo parts of ~/.claude into <repo>\migration
so they can travel to another machine through git.
Run on the machine that currently HOLDS the data.

SCOPE: a payload is a *snapshot*, and a restore re-materialises whatever it holds,
so every default here is deliberately narrow - it carries THIS project's persistent
memory, and never a copy of the seven council skills (those arrive by git). Widen
with -AllProjectMemory only when this machine is the single source of truth for
every project's memory. The scope is written into MANIFEST.txt, and
verify-deployment.ps1 asserts against it. See docs/deployment.md section 5.

Keep this file pure ASCII - Windows PowerShell 5.1 reads .ps1 as the system ANSI
codepage, and non-ASCII breaks string literals at parse time.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [string]$ClaudeHome,
    # Carry EVERY project's memory (default: only this project's -- see the scope note
    # in the Claude-home section further down for why the default is deliberately narrow).
    [switch]$AllProjectMemory
)

$ErrorActionPreference = "Stop"
if (-not $RepoRoot) { $RepoRoot = Split-Path -Parent $PSScriptRoot }
if (-not $ClaudeHome) { $ClaudeHome = Join-Path $env:USERPROFILE ".claude" }
$Destination = Join-Path $RepoRoot "migration"

# Council-skill detection and the "is this our project?" predicate are shared with
# restore-migration.ps1 and verify-deployment.ps1 -- see that file for why the
# payload scope must be defined in exactly one place.
. (Join-Path $PSScriptRoot "lib\payload-common.ps1")
# Credential patterns are shared with verify-deployment.ps1; each one carries a
# sample it must match, asserted before any scan is trusted.
. (Join-Path $PSScriptRoot "lib\secret-patterns.ps1")

# Never migrate secrets. A key in git history is forever: deleting the file
# later does not remove it, so this class of file must be excluded at pack time.
$secretFiles = @(".env", ".env.local", ".env.production", ".env.development", ".env.test")

# SQLite sidecars are transient: -wal holds uncommitted pages and -shm is a
# shared-memory index, both rebuilt on the next open. Shipping a stale pair can
# only confuse a restore, and they churn on every read, so they are excluded.
$transientDbFiles = @("*.db-shm", "*.db-wal", "*.db-journal")

# Backups written beside a live file (growth-import's role_overrides.yaml.bak-*,
# the cleanup script's db backups) are local safety nets, not payload.
$transientBackups = @("*.bak-*")

# Byte-caches are never payload: they rebuild on import, they embed the absolute
# source path, and running pytest anywhere under a skill drops one beside it.
# (migration/ is force-included by .gitignore, so anything that lands here gets
# committed whether it belongs or not.)
$transientCaches = @("*.pyc", "*.pyo")
$transientCacheDirs = @("__pycache__")

function Copy-Tree {
    param([string]$Source, [string]$Target, [string[]]$ExcludeFiles, [string[]]$ExcludeDirs)
    New-Item -ItemType Directory -Path $Target -Force | Out-Null
    $xf = $transientCaches
    if ($ExcludeFiles) { $xf = $xf + $ExcludeFiles }
    $xd = $transientCacheDirs
    if ($ExcludeDirs) { $xd = $xd + $ExcludeDirs }
    robocopy $Source $Target /E /COPY:DAT /R:2 /W:1 /NFL /NDL /NP /XD $xd /XF $xf | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy failed (exit $LASTEXITCODE): $Source" }
}

# ---- ForgeCouncil data -------------------------------------------------------
$dataRoot = Join-Path $env:USERPROFILE ".forge-council"
if (-not (Test-Path $dataRoot)) {
    throw "Not found: $dataRoot - nothing to migrate. Is this really the machine holding the data?"
}

# robocopy /E merges and never removes, so packing over an existing payload
# silently keeps every file a previous run put there - including data that has
# since been cleaned up at the source. Purge the two payload subtrees first so
# the payload mirrors the source rather than accumulating history. MANIFEST.txt
# and README.md sit at the payload root and are untouched.
foreach ($sub in @("forge-council", "claude-home", "config.yaml")) {
    $p = Join-Path $Destination $sub
    if (Test-Path $p) {
        Write-Host "Purging stale payload: $sub"
        Remove-Item -Path $p -Recurse -Force
    }
}

Write-Host "Packing ForgeCouncil data..."
# reports/*.md are the same session rendered again (cli._save_report) - 1.2 MB of
# the 12.5 MB session layer, duplicating sessions/*.md in another layout. They are
# dropped and regenerated on demand with `forge-council report --id <id>`.
Copy-Tree -Source $dataRoot -Target (Join-Path $Destination "forge-council") `
          -ExcludeFiles ($transientDbFiles + $transientBackups) -ExcludeDirs @("reports")

# VACUUM every database copy. Three reasons, all of which have bitten:
#   1. a store in WAL mode keeps committed pages in <db>-wal until a checkpoint,
#      and the sidecars are deliberately not payload - so a plain file copy can
#      ship a .db that is missing its newest sessions;
#   2. freed pages are never returned by default (auto_vacuum=0), so a session
#      deleted at the source stayed in the file and travelled anyway - 2.0 MB of
#      the 7.2 MB of stores was deleted-but-still-there;
#   3. VACUUM rewrites the file compactly, which is most of the size win.
Write-Host "Vacuuming payload databases..."
$vacuumProbe = @'
import glob, os, sqlite3, sys
total_before = total_after = 0
for db in sorted(glob.glob(sys.argv[1], recursive=True)):
    before = os.path.getsize(db)
    try:
        con = sqlite3.connect(db)
        con.execute("vacuum")
        con.close()
    except sqlite3.Error as exc:
        print("  !! {}: {}".format(db, exc))
        continue
    after = os.path.getsize(db)
    total_before += before
    total_after += after
    if before != after:
        print("  {:<24} {:>8.0f} KB -> {:>8.0f} KB".format(
            os.path.basename(os.path.dirname(db)), before / 1024, after / 1024))
print("  reclaimed {:.1f} MB".format((total_before - total_after) / 1024 / 1024))
'@
$vacuumProbe | python - (Join-Path $Destination "forge-council\*.db")
$vacuumProbe | python - (Join-Path $Destination "forge-council\*\*.db")

foreach ($f in @("growth\experiences.db", "growth\role_overrides.yaml")) {
    $p = Join-Path $Destination "forge-council\$f"
    if (Test-Path $p) {
        Write-Host ("  ok  {0}  ({1:N0} bytes)" -f $f, (Get-Item $p).Length)
    } else {
        Write-Warning ("MISSING after copy: {0} - the growth loop would lose its input" -f $f)
    }
}

# ---- Repair markers IN THE PAYLOAD ------------------------------------------
# .project-marker records the project origin. When that origin is a filesystem
# path and the restoring machine sits at a different path, the engine's
# collision detection reads it as a DIFFERENT project and redirects the data
# directory to <name>-<hash8>/, so the restored history looks empty even though
# the files are right there. Dropping the origin line takes the engine's
# legacy-marker path instead, which re-keys the marker in place and leaves the
# data where it is.
Write-Host "Stripping origin= from payload .project-marker files..."
$markerCount = 0
$projectsDir = Join-Path $Destination "forge-council\projects"
if (Test-Path $projectsDir) {
    Get-ChildItem -Path $projectsDir -Directory | Sort-Object Name | ForEach-Object {
        if ($_.Name -match "-[0-9a-f]{8}$") {
            Write-Warning ("Hash-suffixed project dir: {0} - verify this is not the real history" -f $_.Name)
        }
        $marker = Join-Path $_.FullName ".project-marker"
        if (-not (Test-Path $marker)) { return }
        $lines = Get-Content -Path $marker -Encoding UTF8
        $kept = $lines | Where-Object { -not $_.StartsWith("origin=") }
        if ($kept.Count -ne $lines.Count) {
            Set-Content -Path $marker -Value $kept -Encoding UTF8
            $markerCount++
            Write-Host ("  stripped  {0}" -f $_.Name)
        }
    }
}
Write-Host ("  {0} marker(s) changed" -f $markerCount)

# ---- Claude home extras ------------------------------------------------------
# The memory scope is recorded in MANIFEST.txt so the payload states its own scope:
# restore-migration.ps1 reports it, verify-deployment.ps1 asserts against it, and a
# reader can tell a wide payload from a narrow one without running anything. That is
# what makes "the payload only carries this project" a checkable claim.
$memoryScope = if ($AllProjectMemory) { "all-projects" } else { "this-project" }
# Skills that live in some repo and are mounted by link: recorded, never copied.
$script:LinkedSkills = New-Object System.Collections.Generic.List[string]
# Skills left behind because a public source can restore them (see Get-RecoverableSkills).
$script:ReinstallableSkills = New-Object System.Collections.Generic.List[string]
$memoryDirs = New-Object System.Collections.Generic.List[string]

if (-not (Test-Path $ClaudeHome)) {
    Write-Warning "Not found (skipping): $ClaudeHome"
} else {
    Write-Host "Packing Claude home extras..."
    $packed = Join-Path $Destination "claude-home"
    New-Item -ItemType Directory -Path $packed -Force | Out-Null

    foreach ($f in @("CLAUDE.md", "play-sound.ps1", "settings.json")) {
        $src = Join-Path $ClaudeHome $f
        if (Test-Path $src) {
            Copy-Item $src -Destination $packed -Force
            Write-Host ("  ok  {0}" -f $f)
        } else {
            Write-Warning ("Not found (skipping): {0}" -f $src)
        }
    }

    Get-ChildItem -Path $ClaudeHome -Filter "*.mp3" -File -ErrorAction SilentlyContinue | ForEach-Object {
        Copy-Item $_.FullName -Destination $packed -Force
        Write-Host ("  ok  {0}" -f $_.Name)
    }

    $skillsSrc = Join-Path $ClaudeHome "skills"
    if (Test-Path $skillsSrc) {
        # Carry only what cannot be reinstalled. Reading the machine-level table (rather
        # than copying it) is what makes the payload's own claim true: without this, a
        # pack on a machine that keeps its public skills installed re-carries them and
        # silently undoes the trim (2026-10-03 caught exactly that).
        # If the table cannot be read, carry everything and SAY so: for a carrier, the
        # safe direction is not dropping data.
        $infraDoc = Get-InfraSkillsDoc $RepoRoot
        $recoverable = Get-RecoverableSkills $infraDoc
        if (-not $recoverable.Ok) {
            Write-Warning ("Cannot read the recoverability table ({0}). Carrying every skill to be safe." -f $recoverable.Reason)
        }
        Get-ChildItem -Path $skillsSrc -Directory |
            Where-Object { $councilSkills -notcontains $_.Name -and
                           -not (Test-CouncilSkill $_.FullName) } |
            ForEach-Object {
                # A junctioned skill belongs to another repo (2026-10-03: four Quant
                # skills are junctions into D:\Projects\Quant\.claude\skills). robocopy
                # follows the link and copies the target's files, so carrying it would
                # ship a STALE COPY: on the new machine it materialises as a real
                # directory, and the repo link can then never be made (link-skills
                # refuses to replace a real directory). Re-linking is the restore.
                $item = Get-Item $_.FullName -Force
                if ($item.LinkType -in @("Junction", "SymbolicLink")) {
                    $script:LinkedSkills.Add(("{0} -> {1}" -f $_.Name, ($item.Target -join ",")))
                    Write-Host ("  --  skills\{0} is a link to another repo - not carried" -f $_.Name)
                    return
                }
                if ($recoverable.Ok -and (Test-RecoverableSkill $_.Name $recoverable.Patterns)) {
                    [void]$script:ReinstallableSkills.Add($_.Name)
                    Write-Host ("  --  skills\{0} is reinstallable from a public source - not carried" -f $_.Name)
                    return
                }
                Copy-Tree -Source $_.FullName -Target (Join-Path $packed "skills\$($_.Name)") -ExcludeFiles $secretFiles
                Write-Host ("  ok  skills\{0}" -f $_.Name)
            }
    }

    # memory/ only - the sibling .jsonl transcripts are gigabytes and are not payload.
    #
    # SCOPE: only THIS project's memory by default. Packing every project's memory is
    # how deleted memories come back from the dead: the payload is a *snapshot*, and
    # restore re-materialises whatever it holds -- so anything deleted after the last
    # pack returns on the next restore, on a machine that never had it. That happened
    # for real on 2026-10-02: 13 project memory dirs (12 of them other projects)
    # reappeared on the new machine after a restore, and the user had deleted them
    # on purpose.
    # Pass -AllProjectMemory only when this machine is the single source of truth for
    # every project's memory and you mean to carry all of them.
    #
    # KEY: this project's memory is stored under its NAME, not under the local
    # Claude Code directory name. The latter is derived from the absolute path
    # ("D--Projects-forge-council"), so it would be unrecognisable on a machine whose
    # path differs. The name key is path-independent, and only the own project's dir
    # is renamed this way: other projects' dirs (only present with -AllProjectMemory)
    # keep the name they have locally.
    $projSrc = Join-Path $ClaudeHome "projects"
    if (Test-Path $projSrc) {
        $ownKey = Get-ProjectName $RepoRoot
        if (-not $ownKey) {
            throw "Cannot derive a project key from RepoRoot '$RepoRoot' - refusing to pack memory under an empty name."
        }
        Get-ChildItem -Path $projSrc -Directory | ForEach-Object {
            $own = Test-OwnProjectDir $_.Name $RepoRoot
            if (-not $AllProjectMemory -and -not $own) { return }
            $mem = Join-Path $_.FullName "memory"
            if (-not (Test-Path $mem)) { return }
            $destName = if ($own) { $ownKey } else { $_.Name }
            if ($memoryDirs.Contains($destName)) {
                Write-Warning ("Second local dir for '{0}' ({1}) - merging, already packed" -f $destName, $_.Name)
            }
            Copy-Tree -Source $mem -Target (Join-Path $packed "projects\$destName\memory")
            if (-not $memoryDirs.Contains($destName)) { [void]$memoryDirs.Add($destName) }
        }
        foreach ($d in $memoryDirs) { Write-Host ("  ok  projects\{0}\memory" -f $d) }
        Write-Host ("  ok  projects\*/memory ({0} project(s), scope: {1})" -f
                    $memoryDirs.Count, $memoryScope)
        if ($memoryDirs.Count -eq 0) {
            if ($AllProjectMemory) {
                Write-Warning "No project with a memory dir found under $projSrc"
            } else {
                # Built in two steps on purpose: "Write-Warning (expr) + 'more'" binds the
                # '+' as a second argument and throws a ParameterBindingException instead
                # of ever printing (and with ErrorActionPreference Stop it aborts the
                # pack). This is the branch that fires when the project cannot be located,
                # so it has to work.
                $expect = "expected key '{0}', or this machine's slug '{1}'" -f $ownKey, (Get-ProjectSlug $RepoRoot)
                Write-Warning ("No memory dir for this project ({0})." -f $expect)
                Write-Warning "  -AllProjectMemory packs every project's memory instead."
            }
        }
    }
}

# ---- Repo-local engine config ------------------------------------------------
# config.yaml (gitignored) is part of THIS deployment, not of git: it holds the
# proxy URL and any extra request headers the selected provider needs. It is the
# one setting whose absence is invisible to every other check - 2026-10-02, a
# machine whose verify-deployment ran green failed every council call with
# HTTP 400 because cc-switch's provider wanted x-opencode-session.
$repoConfig = Join-Path $RepoRoot "config.yaml"
if (Test-Path $repoConfig) {
    Copy-Item $repoConfig -Destination (Join-Path $Destination "config.yaml") -Force
    Write-Host "  ok  config.yaml (local engine config)"
} else {
    Write-Host "  --  config.yaml: not present on this machine (nothing to carry)"
}

# ---- Credential scan ---------------------------------------------------------
# Review sessions embed the project context that was injected into them. A token
# pasted into a reviewed project's file ends up verbatim in the .db and the .md,
# and once pushed it is in git history for good.
#
# The pattern list lives in lib\secret-patterns.ps1, shared with
# verify-deployment.ps1, and every pattern carries a sample it must match. Prove
# the net can catch what it claims BEFORE trusting a clean scan - a pattern that
# silently matches nothing is indistinguishable from a payload with no secrets.
$brokenPatterns = Test-SecretPatterns
if ($brokenPatterns.Count -gt 0) {
    throw ("Credential patterns failed their own positive control: {0}. " -f ($brokenPatterns -join ", ") +
           "Fix scripts\lib\secret-patterns.ps1 before packing.")
}
Write-Host ("Credential patterns: {0}, each verified against a sample" -f $script:SecretPatterns.Count)

# Belt and braces: no env-style file survives into the payload, whatever its folder.
Get-ChildItem -Path $Destination -Recurse -File -Force |
    Where-Object { $secretFiles -contains $_.Name } | ForEach-Object {
        Write-Host ("  removed from payload: {0}" -f $_.FullName)
        Remove-Item $_.FullName -Force
    }

# Byte-cache directories, for the same reason: filtering the copy is not enough
# when the payload directory is reused or hand-edited.
Get-ChildItem -Path $Destination -Recurse -Directory -Force |
    Where-Object { $transientCacheDirs -contains $_.Name } | ForEach-Object {
        Write-Host ("  removed from payload (cache dir): {0}" -f $_.FullName)
        Remove-Item $_.FullName -Recurse -Force
    }

# Same for SQLite sidecars, local backups and byte-caches: an open read-only
# connection recreates the first at the source, so filtering the copy is not
# enough alone.
$localOnly = $transientDbFiles + $transientBackups + $transientCaches
Get-ChildItem -Path $Destination -Recurse -File -Force |
    Where-Object { $n = $_.Name; $localOnly | Where-Object { $n -like $_ } } | ForEach-Object {
        Write-Host ("  removed from payload (transient): {0}" -f $_.Name)
        Remove-Item $_.FullName -Force
    }

Write-Host "Scanning payload for credentials..."
$latin1 = [System.Text.Encoding]::GetEncoding(28591)   # byte-preserving, safe on SQLite
$hits = 0
$scanned = 0
Get-ChildItem -Path $Destination -Recurse -File -Force | ForEach-Object {
    if ($_.Length -gt 64MB) { return }
    $text = [System.IO.File]::ReadAllText($_.FullName, $latin1)
    $scanned++
    foreach ($name in (Get-SecretHits $text)) {
        $hits++
        Write-Warning ("Possible secret [{0}] in {1}" -f $name, $_.FullName)
    }
}
Write-Host ("  scanned {0} file(s), {1} hit(s)" -f $scanned, $hits)

# ---- Manifest ----------------------------------------------------------------
Write-Host "Writing MANIFEST.txt..."
$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("ForgeCouncil migration payload")
$lines.Add("Packed:  " + (Get-Date -Format "yyyy-MM-dd HH:mm:ss"))
$lines.Add("Host:    " + $env:COMPUTERNAME)
$lines.Add("Source:  " + $env:USERPROFILE)
$lines.Add("")

$lines.Add("Owner:         BenHPM/forge-council (the payload carrier; this is machine-level data)")
$lines.Add("Infra docs:    BenHPM/workstation (skills inventory, carry list, machine setup)")
$lines.Add("Memory scope:  " + $memoryScope)
$essentialNote = if ($essentialSkills.Count -gt 0) {
    "essential=" + ($essentialSkills -join ",") + " (installed by default)" } else {
    "none installed by default" }
$lines.Add("Skills:        " + $essentialNote + "; the rest are install-on-demand")
$lines.Add("               carried: only skills with no public source - the recoverability")
$lines.Add("               table (which skill comes back from where) is BenHPM/workstation skills.md")
$lines.Add(("Not carried:   {0} skill(s) reinstallable from public sources (see the recoverability " -f $script:ReinstallableSkills.Count))
$lines.Add("               table in BenHPM/workstation skills.md); reports/*.md (derived - 'forge-council report --id <id>')")
$lines.Add("               skills that are links into another repo (re-link them there instead)")
foreach ($linked in $script:LinkedSkills) { $lines.Add("  linked skill: " + $linked) }
$lines.Add("Databases:     vacuumed (WAL checkpointed; freed pages reclaimed)")
foreach ($d in $memoryDirs) { $lines.Add("  memory dir: " + $d) }
if ($memoryDirs.Count -eq 0) { $lines.Add("  memory dir: (none)") }
$lines.Add("")

$totalFiles = 0
$totalBytes = 0
Get-ChildItem -Path $Destination -Directory | Sort-Object Name | ForEach-Object {
    $files = Get-ChildItem -Path $_.FullName -Recurse -File -Force
    $bytes = ($files | Measure-Object -Property Length -Sum).Sum
    if (-not $bytes) { $bytes = 0 }
    $totalFiles += $files.Count
    $totalBytes += $bytes
    $lines.Add(("{0,-16} {1,6} file(s) {2,12:N0} bytes" -f $_.Name, $files.Count, $bytes))
}
$lines.Add("")
$lines.Add(("{0,-16} {1,6} file(s) {2,12:N0} bytes" -f "TOTAL", $totalFiles, $totalBytes))

$lines.Add("")
$lines.Add("Per-project payload (session .md count must match the audit baseline):")
$payloadProjects = Join-Path $Destination "forge-council\projects"
if (Test-Path $payloadProjects) {
    Get-ChildItem -Path $payloadProjects -Directory | Sort-Object Name | ForEach-Object {
        $db = Join-Path $_.FullName "forge_council.db"
        $dbSize = if (Test-Path $db) { (Get-Item $db).Length } else { 0 }
        $sess = Join-Path $_.FullName "sessions"
        $sessCount = if (Test-Path $sess) { (Get-ChildItem $sess -File).Count } else { 0 }
        $lines.Add(("  {0,-24} db {1,10:N0} bytes   sessions/ {2,4} md" -f $_.Name, $dbSize, $sessCount))
    }
}

$lines.Add("")
$lines.Add("Critical file hashes (SHA256) - verify after restore:")
foreach ($f in @("growth\experiences.db", "growth\role_overrides.yaml")) {
    $p = Join-Path $Destination "forge-council\$f"
    if (Test-Path $p) {
        $lines.Add(("  {0,-32} {1}" -f $f, (Get-FileHash -Path $p -Algorithm SHA256).Hash))
    }
}
$lines.Add("")
$lines.Add(("Credential scan hits: {0}" -f $hits))

Set-Content -Path (Join-Path $Destination "MANIFEST.txt") -Value $lines -Encoding UTF8
Write-Host ("  {0} file(s), {1:N0} bytes total" -f $totalFiles, $totalBytes)

# ---- gitignore check ---------------------------------------------------------
# A payload silently swallowed by .gitignore is exactly the failure this whole
# exercise exists to prevent, so check rather than assume.
Write-Host "Checking .gitignore against the payload..."
# Advisory check, and it must stay advisory: a native command that writes to stderr
# becomes a terminating error under ErrorActionPreference=Stop, which turned
# "RepoRoot is not a git work tree" into an aborted pack.
if (-not (Test-Path (Join-Path $RepoRoot ".git"))) {
    Write-Host "  --  not a git work tree - skipping the .gitignore check"
} else {
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $ignored = & git -C $RepoRoot status --porcelain --ignored -- migration 2>$null |
            Where-Object { $_ -like "!!*" }
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    if ($ignored) {
        Write-Warning "These payload paths are IGNORED and would NOT be committed:"
        $ignored | ForEach-Object { Write-Warning ("  " + $_) }
    } else {
        Write-Host "  ok  nothing under migration/ is ignored"
    }
}

Write-Host ""
Write-Host "Done. Payload: $Destination"
if ($hits -gt 0) {
    Write-Warning "Credential scan hit - payload rejected, nothing should be committed."
    exit 1
}
