<#
End-to-end tests for the migration scripts: pack -> payload -> restore -> verify,
against synthetic fixtures in %TEMP%. No framework required:

    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\test-migration.ps1

Exit code 0 = every assertion passed, 1 = at least one failed (details printed).
Use -KeepFixtures to leave the fixture tree behind for inspection.

Why this exists: the three scripts are the only path that carries unrecoverable
data between machines, and until 2026-10-02 nothing executed them. Every bug fixed
since (payload scope, the memory re-key, a warning that threw instead of warning, a
JSON field name typo in the manifest) was found by running them by hand.

Session fixtures are real SQLite stores built through forge_council.store, because
restore merges by session id now - a fixture with a fake .db file could not tell a
working merge from a broken one.

Deliberately NOT covered: the growth-baseline step of restore-migration.ps1. It
runs `forge-council growth-import` against the REAL data root, which tests must
never write to (docs/data-hygiene.md R1), so the harness always passes
-SkipGrowthSync. The real deployment exercises it.

Keep this file pure ASCII - Windows PowerShell 5.1 reads .ps1 as the system ANSI
codepage, and non-ASCII breaks string literals at parse time.
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [switch]$KeepFixtures
)

$ErrorActionPreference = "Stop"
if (-not $RepoRoot) { $RepoRoot = Split-Path -Parent $PSScriptRoot }

# A run that dies mid-flight cannot reach the cleanup at the bottom of this file,
# so its fixture stays behind - deliberately, it is the evidence. But it must say
# so, or it becomes invisible litter (12 of these were found in %TEMP% on 2026-10-04,
# from two days of debugging this harness).
$script:FixturePath = ""
trap {
    # Out-String, not just .Exception.Message: a trap suppresses PowerShell's own
    # error display, and without the position a crash is much harder to place.
    Write-Host ($_ | Out-String).Trim()
    if ($script:FixturePath -and (Test-Path $script:FixturePath)) {
        Write-Host ("CRASH - fixture kept for inspection: " + $script:FixturePath)
    }
    exit 1
}

. (Join-Path $PSScriptRoot "lib\payload-common.ps1")
. (Join-Path $PSScriptRoot "lib\secret-patterns.ps1")

$script:Passed = 0
$script:Failed = 0

function Assert {
    param([string]$Name, [bool]$Ok, [string]$Detail = "")
    if ($Ok) { $script:Passed++; Write-Host ("  PASS  " + $Name) }
    else { $script:Failed++; Write-Host ("  FAIL  " + $Name + "   " + $Detail) }
}

function Section { param([string]$Title) Write-Host ""; Write-Host ("== " + $Title + " ==") }

function Invoke-RealScript {
    param([string]$Path, [string[]]$ScriptArgs)
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = (& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $Path @ScriptArgs 2>&1 | Out-String)
        $script:LastExitCode = $LASTEXITCODE
        return $out
    } finally {
        $ErrorActionPreference = $previous
    }
}

# Build a real project store (db + sessions/*.md) through the engine's own store, so
# the fixture is what a live machine actually produces.
function New-FixtureStore {
    param([string]$DataHome, [string]$Project, [string[]]$Sessions)
    $builder = @'
import sys
from pathlib import Path
from forge_council.engine import CouncilEngine
from forge_council.models import AgentRole, DiscussionRound
from forge_council.store import DiscussionStore

# Each session spec is "<id>|<topic>"; an empty id means "generate one". A shared
# id is how a fixture says "this machine and the payload have the SAME session" -
# the merge is by id, so a matching topic is not the same thing.
data_home, project = Path(sys.argv[1]), sys.argv[2]
specs = [a.split("|", 1) for a in sys.argv[3:]]
project_dir = data_home / "projects" / project
project_dir.mkdir(parents=True, exist_ok=True)
store = DiscussionStore(db_path=project_dir / "forge_council.db")
engine = CouncilEngine()
ids = []
for session_id, topic in specs:
    session = engine.build_session(topic, [AgentRole.ARCHITECT])
    if session_id:
        session.id = session_id
    member_id = session.members[0].id
    session.rounds.append(DiscussionRound(round_number=1, responses={member_id: topic + " response"}))
    session.synthesis = topic + " synthesis"
    store.save(session)
    ids.append(session.id)
(project_dir / ".project-marker").write_text("project=" + project + "\n", encoding="utf-8")
print(",".join(ids))
'@
    $ids = ($builder | python - $DataHome $Project @Sessions | Out-String).Trim()
    return $ids -split ","
}

function Get-SessionIds {
    param([string]$ProjectDir)
    $probe = @'
import sqlite3, sys
con = sqlite3.connect("file:" + sys.argv[1] + "?mode=ro", uri=True)
print(",".join(sorted(r[0] for r in con.execute("select id from discussions"))))
con.close()
'@
    return (($probe | python - (Join-Path $ProjectDir "forge_council.db") | Out-String).Trim()) -split ","
}

# A minimal but REAL growth store: merging deletes an experience row from it when a
# session is pruned (data-hygiene R5), which a text file standing in for a database
# cannot show.
function New-FixtureGrowthDb {
    param([string]$Path, [string]$SessionId = "")
    # "-" rather than "": PowerShell drops an empty-string argument, and python then
    # reads a missing argv[2] instead of an empty one.
    $sessionArg = if ($SessionId) { $SessionId } else { "-" }
    $builder = @'
import os, sqlite3, sys
path, session_id = sys.argv[1], sys.argv[2]
os.makedirs(os.path.dirname(path), exist_ok=True)
con = sqlite3.connect(path)
con.execute("create table if not exists experiences (id text primary key, session_id text, role text)")
con.execute("delete from experiences")
if session_id != "-":
    con.execute("insert into experiences values ('e1', ?, 'SystemArchitect')", (session_id,))
con.commit()
con.close()
'@
    $builder | python - $Path $sessionArg | Out-Null
}

$Fixture = Join-Path $env:TEMP ("fc-migration-test-" + $PID)
$script:FixturePath = $Fixture

# Sweep what crashed runs left behind, so they cannot accumulate. Never a live one:
# a concurrent run's fixture is minutes old, and only day-old orphans are touched.
Get-ChildItem -Path $env:TEMP -Directory -Filter "fc-migration-test-*" -ErrorAction SilentlyContinue |
    Where-Object { $_.LastWriteTime -lt (Get-Date).AddHours(-24) } |
    ForEach-Object {
        Write-Host ("sweeping stale fixture: " + $_.FullName)
        Remove-Item $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
    }

$Repo = Join-Path $Fixture "forge-council"
$Payload = Join-Path $Repo "migration"
$Slug = Get-ProjectSlug $Repo
$Key = Get-ProjectName $Repo
$Pack = Join-Path $PSScriptRoot "pack-migration.ps1"
$Restore = Join-Path $PSScriptRoot "restore-migration.ps1"
$Verify = Join-Path $PSScriptRoot "verify-deployment.ps1"
$savedProfile = $env:USERPROFILE

$PayloadData = Join-Path $Payload "forge-council"
$PayloadProjects = Join-Path $PayloadData "projects"
$PayloadProjectA = Join-Path $PayloadProjects "alpha"
$PayloadProjectB = Join-Path $PayloadProjects "beta"

function Write-FixtureManifest {
    param([string]$Scope)
    $m = $Payload
    $db = (Get-FileHash (Join-Path $m "forge-council\growth\experiences.db") -Algorithm SHA256).Hash
    $ov = (Get-FileHash (Join-Path $m "forge-council\growth\role_overrides.yaml") -Algorithm SHA256).Hash
    Set-Content -Path (Join-Path $m "MANIFEST.txt") -Encoding UTF8 -Value @(
        "ForgeCouncil migration payload", "Packed:  2026-10-02 00:00:00", "Host:    FIXTURE", "Source:  C:\Users\somebody", "",
        "Memory scope:  $Scope", "  memory dir: $Key", "",
        "TOTAL             11 file(s)         110 bytes", "",
        "Per-project payload (session .md count must match the audit baseline):",
        "Critical file hashes (SHA256) - verify after restore:",
        "  growth\experiences.db            $db", "  growth\role_overrides.yaml        $ov", "",
        "Credential scan hits: 0")
}

function New-Fixture {
    if (Test-Path $Fixture) { Remove-Item $Fixture -Recurse -Force }
    $h = Join-Path $Payload "claude-home"
    foreach ($p in @("$h\projects\$Key\memory\nested", "$h\projects\D--ProgramData-Projects-Quant\memory",
                     "$h\projects\C--Users-BenH--cc-connect\memory", "$h\skills\Cu4Oo2k3",
                     "$h\skills\council", "$h\skills\pdf", "$h\skills/vision")) {
        New-Item -ItemType Directory -Force -Path $p | Out-Null
    }
    Set-Content -Path "$h\projects\$Key\memory\MEMORY.md" -Value "# local memory"
    Set-Content -Path "$h\projects\$Key\memory\nested\deep.md" -Value "# deep fact"
    Set-Content -Path "$h\projects\D--ProgramData-Projects-Quant\memory\MEMORY.md" -Value "# foreign memory"
    Set-Content -Path "$h\projects\C--Users-BenH--cc-connect\memory\MEMORY.md" -Value "# foreign memory"
    Set-Content -Path "$h\skills\Cu4Oo2k3\SKILL.md" -Value "---`nname: DeveloperCouncil`n---"
    Set-Content -Path "$h\skills\council\SKILL.md" -Value "---`nname: council`n---"
    Set-Content -Path "$h\skills\pdf\SKILL.md" -Value "---`nname: pdf`n---"
    Set-Content -Path "$h\skills/vision\SKILL.md" -Value "---`nname: vision`n---"
    Set-Content -Path "$h\CLAUDE.md" -Value "fake-claude-md"

    New-FixtureGrowthDb -Path (Join-Path $PayloadData "growth\experiences.db")
    Set-Content -Path (Join-Path $PayloadData "growth\role_overrides.yaml") -Value "fake-overrides"
    # Real stores: alpha carries two sessions - the first with an id this machine
    # also has, the second new to it - and beta carries one it has never seen.
    $script:SharedId = "aaaa11112222"
    $script:AlphaIds = New-FixtureStore -DataHome $PayloadData -Project "alpha" `
                                       -Sessions @("$($script:SharedId)|Alpha one", "|Alpha two")
    $script:BetaIds = New-FixtureStore -DataHome $PayloadData -Project "beta" -Sessions @("|Beta one")
    Write-FixtureManifest "this-project"
    git init -q $Repo 2>&1 | Out-Null
}

function New-FakeUserProfile {
    $profile = Join-Path $Fixture ("profile-" + [guid]::NewGuid().ToString("N").Substring(0, 6))
    New-Item -ItemType Directory -Force -Path (Join-Path $profile ".forge-council\growth") | Out-Null
    Set-Content -Path (Join-Path $profile ".forge-council\growth\experiences.db") -Value "db"
    Set-Content -Path (Join-Path $profile ".forge-council\growth\role_overrides.yaml") -Value "ov"
    return $profile
}

Write-Host ""
Write-Host "ForgeCouncil migration script tests"
Write-Host ("fixtures: {0}" -f $Fixture)
New-Fixture

# -- 1. restore merges sessions by id -----------------------------------------
Section "restore merges sessions by id (union by default)"
$home1 = Join-Path $Fixture "home1"
$data1 = Join-Path $Fixture "data1"
# This machine already has alpha's FIRST session and no beta at all.
New-FixtureGrowthDb -Path (Join-Path $data1 "growth\experiences.db")
# This machine has alpha's shared session PLUS one the source no longer carries (the
# tombstone case -Prune exists for), and a whole project the payload has never heard
# of (which prune must not touch: packing from a machine that lacks a project is not
# a statement that the project was deleted).
$script:LocalOnlyId = "bbbb33334444"
$null = New-FixtureStore -DataHome $data1 -Project "alpha" `
                         -Sessions @("$($script:SharedId)|Alpha one", "$($script:LocalOnlyId)|Local only")
New-FixtureGrowthDb -Path (Join-Path $data1 "growth\experiences.db") -SessionId $script:LocalOnlyId
$null = New-FixtureStore -DataHome $data1 -Project "delta" -Sessions @("|Delta local project")
$out = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $home1, "-DataHome", $data1, "-SkipGrowthSync")

Assert "reports the merge" ($out -match "merged: \+2 session\(s\), 1 already here")
Assert "kept the sessions that were already here" ($out -match "alpha added 1 session\(s\), 1 already present")
$alphaNow = Get-SessionIds -ProjectDir (Join-Path $data1 "projects\alpha")
Assert "alpha holds the shared, the added and the local-only session" (
    $alphaNow.Count -eq 3) ($alphaNow -join ",")
Assert "beta was created" (Test-Path (Join-Path $data1 "projects\beta\forge_council.db"))
Assert "beta holds its session" ((Get-SessionIds -ProjectDir (Join-Path $data1 "projects\beta")).Count -eq 1)
Assert "the shared session is one row, not two" (
    @($alphaNow | Where-Object { $_ -eq $script:SharedId }).Count -eq 1)
Assert "a transcript was placed for the added session" (
    (Get-ChildItem (Join-Path $data1 "projects\alpha\sessions") -File).Count -eq 3)
Assert "placements reported" ($out -match "transcript\(s\) placed")
Assert "a local-only project is reported, not silently kept" ($out -match "delta: not in the payload")
Assert "own memory re-keyed to this machine's slug" (
    Test-Path (Join-Path $home1 "projects\$Slug\memory\MEMORY.md"))
Assert "nested memory subdir carried" (Test-Path (Join-Path $home1 "projects\$Slug\memory\nested\deep.md"))
Assert "foreign memory skipped" (-not (Test-Path (Join-Path $home1 "projects\D--ProgramData-Projects-Quant")))
# Nothing is essential any more (2026-10-03): the one that was (vision) is held by the
# workstation repo and mounted by its own bootstrap, so the payload only carries and
# offers - restore installs nothing by default.
Assert "no skill is installed by default" (-not (Test-Path (Join-Path $home1 "skills/vision\SKILL.md")))
Assert "an install-on-demand skill is NOT installed by default" (-not (Test-Path (Join-Path $home1 "skills\pdf")))
Assert "and the payload says it is still available" ($out -match "left in the payload")
Assert "hashed council skill copy NOT restored" (-not (Test-Path (Join-Path $home1 "skills\Cu4Oo2k3")))
Assert "canonical council skill name NOT restored" (-not (Test-Path (Join-Path $home1 "skills\council")))
Assert "says the data dir was merged, not overwritten" ($out -match "merging by session id \(nothing is removed\)")
Assert "verified both growth hashes" (($out -match "ok  growth\\experiences.db") -and ($out -match "ok  growth\\role_overrides.yaml"))

Section "restore is idempotent"
$out2 = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $home1, "-DataHome", $data1, "-SkipGrowthSync")
Assert "second run adds nothing" ($out2 -match "merged: \+0 session\(s\)")
Assert "second run places no transcripts" ($out2 -match "0 transcript\(s\) placed")
Assert "still three sessions in alpha" ((Get-SessionIds -ProjectDir (Join-Path $data1 "projects\alpha")).Count -eq 3)

Section "restore -AllSkills installs the optional ones"
$homeAll = Join-Path $Fixture "homeAll"
$outAll = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $homeAll, "-DataHome", (Join-Path $Fixture "dataAll"),
                                      "-SkipGrowthSync", "-AllSkills")
Assert "the install-on-demand skill is installed" (Test-Path (Join-Path $homeAll "skills\pdf\SKILL.md"))
Assert "the other payload skill as well" (Test-Path (Join-Path $homeAll "skills/vision\SKILL.md"))
Assert "reports how many it installed" ($outAll -match "skills: 2 installed")
Assert "council skill copies are still refused" (-not (Test-Path (Join-Path $homeAll "skills\Cu4Oo2k3")))

Section "restore -Skill installs just the named one"
$homeOne = Join-Path $Fixture "homeOne"
$outOne = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $homeOne, "-DataHome", (Join-Path $Fixture "dataOne"),
                                      "-SkipGrowthSync", "-Skill", "pdf")
Assert "the named skill is installed" (Test-Path (Join-Path $homeOne "skills\pdf\SKILL.md"))
Assert "and nothing else" (-not (Test-Path (Join-Path $homeOne "skills/vision\SKILL.md")))

Section "restore -Prune lets the payload win (and takes experiences with it)"
$out3 = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $home1, "-DataHome", $data1,
                                     "-SkipGrowthSync", "-Prune")
Assert "reports the prune" ($out3 -match "pruned 1 session\(s\)")
Assert "names the pruned session" ($out3 -match $script:LocalOnlyId)
Assert "says the experiences went with it" ($out3 -match "1 experience\(s\) with them")
$alphaAfter = Get-SessionIds -ProjectDir (Join-Path $data1 "projects\alpha")
Assert "the local-only session is gone" (-not ($alphaAfter -contains $script:LocalOnlyId)) ($alphaAfter -join ",")
Assert "the sessions the payload carries are intact" (
    ($alphaAfter -contains $script:SharedId) -and ($alphaAfter -contains $script:AlphaIds[1]))
Assert "its transcript is gone too" (
    @(Get-ChildItem (Join-Path $data1 "projects\alpha\sessions") -File -ErrorAction SilentlyContinue |
      Where-Object { $_.Name -like "*_$($script:LocalOnlyId).md" }).Count -eq 0)
Assert "the project with no archive is kept" (
    Test-Path (Join-Path $data1 "projects\delta\forge_council.db"))
Assert "alpha is untouched by prune (it is in the payload)" ((Get-SessionIds -ProjectDir (Join-Path $data1 "projects\alpha")).Count -eq 2)

# -- 2. legacy payload shape and helper predicates ----------------------------
Section "payload scope helpers"
Assert "slug ignores a trailing separator" ((Get-ProjectSlug ($Repo + "\")) -eq $Slug)
Assert "key is path-independent" ((Get-ProjectName "D:\ProgramData\Projects\ForgeCouncil") -eq "ForgeCouncil")
Assert "own dir by key" (Test-OwnProjectDir $Key $Repo)
Assert "own dir by this machine's slug" (Test-OwnProjectDir $Slug $Repo)
Assert "another machine's path-derived name is NOT recognised" (
    -not (Test-OwnProjectDir "D--ProgramData-Projects-ForgeCouncil" $Repo))
$broken = Test-SecretPatterns
Assert ("all {0} credential patterns match their own sample" -f $script:SecretPatterns.Count) ($broken.Count -eq 0) ($broken -join ", ")

Section "legacy payload (own memory dir named after the packing machine's path)"
$ownPayloadDir = Join-Path $Payload "claude-home\projects\$Key"
Rename-Item $ownPayloadDir "D--ProgramData-Projects-ForgeCouncil"
$outLegacy = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "homeLegacy"),
                                         "-DataHome", (Join-Path $Fixture "dataLegacy"), "-SkipGrowthSync")
Rename-Item (Join-Path $Payload "claude-home\projects\D--ProgramData-Projects-ForgeCouncil") $Key
Assert "says nothing in the payload belongs to this project" ($outLegacy -match "nothing in the payload belongs to this project")
Assert "names the key it looked for" ($outLegacy -match "the key '$Key'")
Assert "explains the pre-2026-10-02 naming" ($outLegacy -match "packed before 2026-10-02 names that dir")
Assert "wrote no memory dir" (-not (Test-Path (Join-Path $Fixture "homeLegacy\projects\$Slug\memory\MEMORY.md")))

# -- 3. a payload that fails its integrity check writes nothing ---------------
Section "tampered payload is refused before anything is written"
Set-Content -Path (Join-Path $PayloadData "growth\experiences.db") -Value "TAMPERED"
$dataTamper = Join-Path $Fixture "dataTamper"
$outTamper = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "homeTamper"),
                                         "-DataHome", $dataTamper, "-SkipGrowthSync")
Assert "reports the hash mismatch" ($outTamper -match "HASH MISMATCH")
Assert "refuses to continue" ($outTamper -match "failed its integrity check")
Assert "wrote no session data" (-not (Test-Path (Join-Path $dataTamper "projects")))
Assert "exits non-zero" ($script:LastExitCode -ne 0) ("exit=" + $script:LastExitCode)
Set-Content -Path (Join-Path $PayloadData "growth\experiences.db") -Value "fake-db"
Write-FixtureManifest "this-project"

# -- 4. pack ------------------------------------------------------------------
Section "pack, default scope"
$home4 = Join-Path $Fixture "home4"
foreach ($p in @("projects\$Slug\memory", "projects\D--ProgramData-Projects-Quant\memory",
                 "projects\C--Users-BenH--cc-connect\memory", "skills\Cu4Oo2k3", "skills\pdf")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $home4 $p) | Out-Null
}
Set-Content -Path (Join-Path $home4 "projects\$Slug\memory\MEMORY.md") -Value "# mine"
Set-Content -Path (Join-Path $home4 "projects\D--ProgramData-Projects-Quant\memory\MEMORY.md") -Value "# quant"
Set-Content -Path (Join-Path $home4 "projects\C--Users-BenH--cc-connect\memory\MEMORY.md") -Value "# cc"
Set-Content -Path (Join-Path $home4 "skills\Cu4Oo2k3\SKILL.md") -Value "---`nname: DeveloperCouncil`n---"
Set-Content -Path (Join-Path $home4 "skills\pdf\SKILL.md") -Value "---`nname: pdf`n---"
New-Item -ItemType Directory -Force -Path (Join-Path $home4 "skills/vision") | Out-Null
Set-Content -Path (Join-Path $home4 "skills/vision/SKILL.md") -Value "---`nname: vision`n---"
Set-Content -Path (Join-Path $home4 "CLAUDE.md") -Value "# global"
Set-Content -Path (Join-Path $Repo "config.yaml") -Value "proxy_headers:`n  x-fixture-session: `"{uuid}`"`n"

$env:USERPROFILE = New-FakeUserProfile
$out4 = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
$packedNames = @(Get-ChildItem (Join-Path $Payload "claude-home\projects") -Directory | ForEach-Object { $_.Name })
Assert "payload carries exactly one memory dir" ($packedNames.Count -eq 1) ($packedNames -join ",")
Assert "keyed by project name, not by the local slug" ($packedNames[0] -eq $Key) ($packedNames -join ",")
Assert "foreign memory not packed" (-not ($packedNames -contains "D--ProgramData-Projects-Quant"))
Assert "council skill copy not packed" (-not (Test-Path (Join-Path $Payload "claude-home\skills\Cu4Oo2k3")))
Assert "non-council skill packed" (Test-Path (Join-Path $Payload "claude-home\skills\pdf\SKILL.md"))
Assert "config.yaml carried" (Test-Path (Join-Path $Payload "config.yaml"))
Assert "credential patterns are proven before the scan" ($out4 -match "Credential patterns: \d+, each verified against a sample")
Assert "reports are NOT carried (derived)" (-not (Test-Path (Join-Path $PayloadData "projects\alpha\reports")))
$man = Get-Content (Join-Path $Payload "MANIFEST.txt") -Encoding UTF8
Assert "manifest declares this-project scope" ([bool]($man -match "^Memory scope:\s+this-project"))
Assert "manifest says reports are not carried" ([bool]($man -match "reports/\*\.md \(derived"))
Assert "manifest records that databases were vacuumed" ([bool]($man -match "vacuumed"))

$env:USERPROFILE = New-FakeUserProfile
$out4b = Invoke-RealScript $Pack @("-RepoRoot", ($Repo + "\"), "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
$namesB = @(Get-ChildItem (Join-Path $Payload "claude-home\projects") -Directory | ForEach-Object { $_.Name })
Assert "trailing separator on -RepoRoot still packs this project" (($namesB.Count -eq 1) -and ($namesB[0] -eq $Key)) ($namesB -join ",")

Section "pack leaves a junctioned skill alone"
# A skill mounted from another repo must not be carried: robocopy follows the link
# and copies the target, and the copy lands on a new machine as a real directory -
# after which the repo link can never be made.
$linkedTarget = Join-Path $Fixture "quant-skills/quant-only"
New-Item -ItemType Directory -Force -Path $linkedTarget | Out-Null
Set-Content -Path (Join-Path $linkedTarget "SKILL.md") -Value "---`nname: quant-only`n---"
$linkedPath = Join-Path $home4 "skills/quant-only"
if (Test-Path $linkedPath) { Remove-Item $linkedPath -Recurse -Force }
New-Item -ItemType Junction -Path $linkedPath -Target $linkedTarget | Out-Null

$env:USERPROFILE = New-FakeUserProfile
$out4d = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
$man4d = Get-Content (Join-Path $Payload "MANIFEST.txt") -Encoding UTF8
Assert "does not carry the link's target" (-not (Test-Path (Join-Path $Payload "claude-home/skills/quant-only")))
Assert "says why" ($out4d -match "quant-only is a link to another repo - not carried")
Assert "records it in the manifest" ([bool]($man4d -match "linked skill: quant-only"))
# -like, not -match: a backslash in a .NET regex is an escape (\p needs {X})
Assert "the payload still lists what it did carry" ($out4d -like "*skills\pdf*")

Section "pack when this project has no memory dir"
$homeNoMem = Join-Path $Fixture "homeNoMem"
New-Item -ItemType Directory -Force -Path (Join-Path $homeNoMem "projects\D--ProgramData-Projects-Quant\memory") | Out-Null
Set-Content -Path (Join-Path $homeNoMem "projects\D--ProgramData-Projects-Quant\memory\MEMORY.md") -Value "# quant"
$env:USERPROFILE = New-FakeUserProfile
$out4c = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $homeNoMem)
$env:USERPROFILE = $savedProfile
$man4c = Get-Content (Join-Path $Payload "MANIFEST.txt") -Encoding UTF8
Assert "warns instead of throwing" ($out4c -match "No memory dir for this project")
Assert "names the expected key" ($out4c -match "expected key '$Key'")
Assert "pack still completes" ($out4c -match "Done\. Payload:")
Assert "manifest records that nothing was packed" ([bool]($man4c -match "memory dir: \(none\)"))

Section "pack leaves a reinstallable skill behind"
# The carrier's other half: it must not carry what a public source can restore, or the
# payload's own claim ("only skills with no public source") would be false. Which is
# which comes from the machine-level table, read not copied; if that table is missing,
# pack carries everything and says so (for a carrier, the safe direction is not dropping).
$packDocDir = Join-Path $Fixture "workstation"
New-Item -ItemType Directory -Force -Path $packDocDir | Out-Null
$bt = [char]0x60
$packHeading = -join [char[]](0x88C5, 0x56DE, 0x6765)
Set-Content -Path (Join-Path $packDocDir "skills.md") -Encoding UTF8 -Value @(
    "# skills", "", ("## " + $packHeading), "",
    "| group | count | now | source | command |",
    "|-------|-------|-----|--------|---------|",
    ("| " + $bt + "pdf" + $bt + " | 1 | here | github.com/anthropics/skills | npx -y skills add anthropics/skills -y -g |"))
$env:USERPROFILE = New-FakeUserProfile
$outSkip = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
$manSkip = Get-Content (Join-Path $Payload "MANIFEST.txt") -Encoding UTF8
Assert "does not carry a reinstallable skill" (-not (Test-Path (Join-Path $Payload "claude-home/skills/pdf")))
Assert "says why" ($outSkip -like "*skills\pdf is reinstallable from a public source - not carried*")
Assert "carries the one with no source" (Test-Path (Join-Path $Payload "claude-home/skills/vision/SKILL.md"))
Assert "records the count in the manifest" ([bool]($manSkip -match "Not carried:\s+1 skill\(s\) reinstallable"))

# ...and when the table cannot be read, everything is carried, loudly.
Remove-Item -Path $packDocDir -Recurse -Force
$env:USERPROFILE = New-FakeUserProfile
$outNoDoc = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
Assert "warns that it cannot tell" ($outNoDoc -match "Cannot read the recoverability table")
Assert "carries everything instead of guessing" (Test-Path (Join-Path $Payload "claude-home/skills/pdf/SKILL.md"))

Section "pack refuses a payload containing a credential"
$planted = "oc_" + "sk_" + ("a" * 40)
Set-Content -Path (Join-Path $home4 "projects\$Slug\memory\MEMORY.md") -Value ("pasted token: " + $planted)
$env:USERPROFILE = New-FakeUserProfile
$out5 = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
Assert "recognises the token shape this machine's provider uses" ($out5 -match "Possible secret \[OpenCode token\]")
Assert "rejects the payload" ($out5 -match "Credential scan hit - payload rejected")
Set-Content -Path (Join-Path $home4 "projects\$Slug\memory\MEMORY.md") -Value "# mine"

Section "restore and config.yaml"
$env:USERPROFILE = New-FakeUserProfile
Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4) | Out-Null
$env:USERPROFILE = $savedProfile
Remove-Item (Join-Path $Repo "config.yaml") -Force
$out6 = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "home6"),
                                    "-DataHome", (Join-Path $Fixture "data6"), "-SkipGrowthSync")
Assert "placed config.yaml where there was none" (Test-Path (Join-Path $Repo "config.yaml"))
Assert "said so" ($out6 -match "copied   config.yaml")

Set-Content -Path (Join-Path $Repo "config.yaml") -Value "proxy_headers:`n  x-local-only: local`n"
$out6b = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "home6"),
                                      "-DataHome", (Join-Path $Fixture "data6"), "-SkipGrowthSync")
Assert "kept the local config.yaml" ((Get-Content (Join-Path $Repo "config.yaml") -Raw) -match "x-local-only")
Assert "payload version landed as .incoming" (Test-Path (Join-Path $Repo "config.yaml.incoming"))
Assert "reported the conflict" ($out6b -match "CONFLICT config.yaml differs")
Remove-Item (Join-Path $Repo "config.yaml.incoming") -Force

# -- 5. -DryRun ---------------------------------------------------------------
Section "restore -DryRun writes nothing"
# The pack sections above rebuilt the payload from a stub profile, so put real
# project stores back before testing the plan.
$null = New-FixtureStore -DataHome $PayloadData -Project "alpha" -Sessions @("$($script:SharedId)|Alpha one", "|Alpha two")
$null = New-FixtureStore -DataHome $PayloadData -Project "beta" -Sessions @("|Beta one")
$dryHome = Join-Path $Fixture "homeDry"
$dryData = Join-Path $Fixture "dataDry"
Remove-Item (Join-Path $Repo "config.yaml") -Force
$outDry = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $dryHome,
                                       "-DataHome", $dryData, "-SkipGrowthSync", "-DryRun")
Assert "announces the dry run" ($outDry -match "DRY RUN")
Assert "plans the session merge" ($outDry -match "would add")
Assert "plans the memory copy" ($outDry -match "copy  .*memory")
Assert "plans to place config.yaml" ($outDry -match "config\.yaml")
Assert "says nothing was written" ($outDry -match "nothing was written")
Assert "created no claude home" (-not (Test-Path $dryHome))
Assert "created no data home" (-not (Test-Path $dryData))
Assert "placed no config.yaml" (-not (Test-Path (Join-Path $Repo "config.yaml")))
Assert "exited clean" ($script:LastExitCode -eq 0) ("exit=" + $script:LastExitCode)
Copy-Item (Join-Path $Payload "config.yaml") (Join-Path $Repo "config.yaml") -Force

Section "restore -DryRun still refuses a bad payload"
Set-Content -Path (Join-Path $PayloadData "growth\experiences.db") -Value "TAMPERED"
$outDryBad = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "homeDryBad"),
                                          "-DataHome", (Join-Path $Fixture "dataDryBad"), "-SkipGrowthSync", "-DryRun")
Assert "reports the mismatch before any plan" ($outDryBad -match "HASH MISMATCH")
Assert "refuses" ($outDryBad -match "failed its integrity check")
Set-Content -Path (Join-Path $PayloadData "growth\experiences.db") -Value "fake-db"
Write-FixtureManifest "this-project"

# -- 6. verify ----------------------------------------------------------------
Section "verify against a clean, narrow payload"
$out7 = Invoke-RealScript $Verify @("-RepoRoot", $Repo, "-ClaudeHome", $home4,
                                    "-DataHome", (Join-Path $Fixture "profileData"))
Assert "memory scope passes" ($out7 -match "PASS\s+memory scope")
Assert "recognised as this project" ($out7 -match "PASS\s+payload carries this project")
Assert "no council skill copies" ($out7 -match "PASS\s+no council skill copies in payload")
Assert "no credentials reported" ($out7 -match "PASS\s+no credentials in payload")

Section "verify catches a planted credential in the payload"
Set-Content -Path (Join-Path $Payload "claude-home\skills\pdf\SKILL.md") -Value ("pasted: " + $planted)
$out8 = Invoke-RealScript $Verify @("-RepoRoot", $Repo, "-ClaudeHome", $home4, "-DataHome", (Join-Path $Fixture "profileData"))
Assert "fails the credential check" ($out8 -match "FAIL\s+no credentials in payload")
Assert "names the shape it found" ($out8 -match "OpenCode token")
Set-Content -Path (Join-Path $Payload "claude-home\skills\pdf\SKILL.md") -Value "---`nname: pdf`n---"

Section "verify catches a missing config.yaml"
Remove-Item (Join-Path $Repo "config.yaml") -Force
$out9 = Invoke-RealScript $Verify @("-RepoRoot", $Repo, "-ClaudeHome", $home4, "-DataHome", (Join-Path $Fixture "profileData"))
Assert "fails when the payload carries one and the repo has none" ($out9 -match "FAIL\s+repo config \(config\.yaml\)")
Assert "says how to fix it" (($out9 -replace "\s+", " ") -match "restore-migration\.ps1")
Copy-Item (Join-Path $Payload "config.yaml") (Join-Path $Repo "config.yaml") -Force

Section "verify catches a SQLite sidecar in the payload"
$sidecarPath = "$PayloadData/projects/alpha/forge_council.db-wal"
Set-Content -Path $sidecarPath -Value "leftover"
$out11 = Invoke-RealScript $Verify @("-RepoRoot", $Repo, "-ClaudeHome", $home4, "-DataHome", (Join-Path $Fixture "profileData"))
Assert "fails the sidecar check" ($out11 -match "FAIL\s+no SQLite sidecars in payload")
Assert "names the file to delete" ($out11 -match "forge_council.db-wal")
Remove-Item -Path $sidecarPath -Force

Section "verify tells recoverable from irrecoverable (policy-aware)"
# The payload carries only the skills with no public source, so "local but not in the
# payload" is the design. The authority on what can be reinstalled is the machine-level
# table in <projects>/workstation/skills.md - read, not copied. Three cases, because the
# degradation path matters as much as the decision.
$docHeading = -join [char[]](0x88C5, 0x56DE, 0x6765)     # the real doc's heading word, built from code points: this file stays ASCII
$docDir = Join-Path $Fixture "workstation"
New-Item -ItemType Directory -Force -Path $docDir | Out-Null
$docPath = Join-Path $docDir "skills.md"
$lateSkill = Join-Path $home4 "skills/added-after-pack"
New-Item -ItemType Directory -Force -Path $lateSkill | Out-Null
Set-Content -Path (Join-Path $lateSkill "SKILL.md") -Value "---`nname: added-after-pack`n---"

# (a) the table names it -> reinstallable, no warning
# Backticks are built from a code point: inside a PowerShell double-quoted string a
# backtick starts an escape sequence, and "`a" is BEL - the row arrived corrupted.
$bt = [char]0x60
Set-Content -Path $docPath -Encoding UTF8 -Value @(
    "# skills", "", ("## " + $docHeading), "",
    "| group | count | now | source | command |",
    "|-------|-------|-----|--------|---------|",
    ("| " + $bt + "added-*" + $bt + " | 1 | here | github.com/example/added | npx -y skills add example/added -y -g |"))
$out12 = Invoke-RealScript $Verify @("-RepoRoot", $Repo, "-ClaudeHome", $home4, "-DataHome", (Join-Path $Fixture "profileData"))
$flat12 = $out12 -replace "\s+", " "
Assert "reports the payload skill inventory" ($flat12 -match "payload skill inventory")
Assert "counts it as reinstallable" ($flat12 -match "local skills not in the payload\s+\d+ - \d+ reinstallable from public sources")
Assert "does not warn about a recoverable skill" ($flat12 -match "PASS irrecoverable skills not in the payload")

# (b) the table does not name it -> that is the warning worth having
Set-Content -Path $docPath -Encoding UTF8 -Value @(
    "# skills", "", ("## " + $docHeading), "",
    "| group | count | now | source | command |",
    "|-------|-------|-----|--------|---------|",
    ("| " + $bt + "docx" + $bt + " | 1 | here | github.com/anthropics/skills | npx -y skills add anthropics/skills -y -g |"))
$out13 = Invoke-RealScript $Verify @("-RepoRoot", $Repo, "-ClaudeHome", $home4, "-DataHome", (Join-Path $Fixture "profileData"))
$flat13 = $out13 -replace "\s+", " "
Assert "warns when nothing can restore it" ($flat13 -match "WARN irrecoverable skills not in the payload")
Assert "names the skill" ($flat13 -match "added-after-pack")
Assert "says what to do" ($flat13 -match "pack them")
# (the fixture "repo" has no engine.py, so this run's exit code is 1 regardless - what
# matters is that the at-risk line is a WARN, which the assertion above establishes)

# (c) no table at all -> say so, do not guess
Remove-Item -Path $docPath -Force
$out14 = Invoke-RealScript $Verify @("-RepoRoot", $Repo, "-ClaudeHome", $home4, "-DataHome", (Join-Path $Fixture "profileData"))
$flat14 = $out14 -replace "\s+", " "
Assert "degrades loudly when the table is missing" ($flat14 -match "cannot verify recoverability")
Assert "names the authority it could not read" ($flat14 -match "skills.md")

Remove-Item -Path $lateSkill -Recurse -Force
Remove-Item -Path $docDir -Recurse -Force

Section "verify reports uncalibrated work and reclaimable space"
# The hygiene probe reads this MACHINE's stores (not the fixture's), so the wording
# is what matters here: the L2 queue and the reclaimable pages are reported.
Assert "reports the L2 queue" (($out9 -replace "\s+", " ") -match "L2 queue empty")
Assert "reports reclaimable space" (($out9 -replace "\s+", " ") -match "reclaimable")

# -- summary -----------------------------------------------------------------
Write-Host ""
if ($KeepFixtures) { Write-Host ("fixture kept: " + $Fixture) }
elseif (Test-Path $Fixture) { Remove-Item $Fixture -Recurse -Force }
Write-Host ("RESULT: {0} passed, {1} failed" -f $script:Passed, $script:Failed)
if ($script:Failed -gt 0) { exit 1 }
exit 0
