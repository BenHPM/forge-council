<#
End-to-end tests for the migration scripts: pack -> payload -> restore -> verify,
against synthetic fixtures in %TEMP%. No framework required:

    powershell -NoProfile -ExecutionPolicy Bypass -File scripts\test-migration.ps1

Exit code 0 = every assertion passed, 1 = at least one failed (details printed).
Use -KeepFixtures to leave the fixture tree behind for inspection.

Why this exists: the three scripts are the only path that carries unrecoverable
data between machines, and until 2026-10-02 nothing executed them. Every bug fixed
since (payload scope, the memory re-key, a warning that threw instead of warning)
was found by running them by hand.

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

. (Join-Path $PSScriptRoot "lib\payload-common.ps1")
. (Join-Path $PSScriptRoot "lib\secret-patterns.ps1")

$script:Passed = 0
$script:Failed = 0
$script:Section = ""

function Assert {
    param([string]$Name, [bool]$Ok, [string]$Detail = "")
    if ($Ok) { $script:Passed++; Write-Host ("  PASS  " + $Name) }
    else { $script:Failed++; Write-Host ("  FAIL  " + $Name + "   " + $Detail) }
}

function Section { param([string]$Title) $script:Section = $Title; Write-Host ""; Write-Host ("== " + $Title + " ==") }

# Run one of the real scripts in a child process and capture everything it says.
#
# The preference is relaxed for the duration: a child that writes to stderr (a
# warning, or a deliberate integrity failure) surfaces as a NativeCommandError, and
# with ErrorActionPreference = "Stop" that aborts THIS harness instead of being
# captured as the output under test. Assertions look at the text; failures are
# asserted, not inherited.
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

$Fixture = Join-Path $env:TEMP ("fc-migration-test-" + $PID)
$Repo = Join-Path $Fixture "forge-council"          # synthetic repo root; its leaf names the key
$Payload = Join-Path $Repo "migration"
$Slug = Get-ProjectSlug $Repo
$Key = Get-ProjectName $Repo
$Pack = Join-Path $PSScriptRoot "pack-migration.ps1"
$Restore = Join-Path $PSScriptRoot "restore-migration.ps1"
$Verify = Join-Path $PSScriptRoot "verify-deployment.ps1"
$savedProfile = $env:USERPROFILE

function New-Fixture {
    # A payload with: this project's memory (keyed by project name), three foreign
    # project dirs, two council-skill copies (hashed + canonical), one local skill.
    if (Test-Path $Fixture) { Remove-Item $Fixture -Recurse -Force }
    $h = Join-Path $Payload "claude-home"
    foreach ($p in @("$h\projects\$Key\memory\nested", "$h\projects\D--ProgramData-Projects-Quant\memory",
                     "$h\projects\D--ProgramData-Projects-HOS-Ralph\memory", "$h\projects\C--Users-BenH--cc-connect\memory",
                     "$h\skills\Cu4Oo2k3", "$h\skills\council", "$h\skills\pdf",
                     (Join-Path $Repo "migration\forge-council\growth"))) {
        New-Item -ItemType Directory -Force -Path $p | Out-Null
    }
    Set-Content -Path "$h\projects\$Key\memory\MEMORY.md" -Value "# local memory"
    Set-Content -Path "$h\projects\$Key\memory\nested\deep.md" -Value "# deep fact"
    foreach ($p in @("D--ProgramData-Projects-Quant", "D--ProgramData-Projects-HOS-Ralph")) {
        Set-Content -Path "$h\projects\$p\memory\MEMORY.md" -Value "# foreign memory"
    }
    Set-Content -Path "$h\projects\C--Users-BenH--cc-connect\memory\MEMORY.md" -Value "# foreign memory"
    Set-Content -Path "$h\skills\Cu4Oo2k3\SKILL.md" -Value "---`nname: DeveloperCouncil`n---"
    Set-Content -Path "$h\skills\council\SKILL.md" -Value "---`nname: council`n---"
    Set-Content -Path "$h\skills\pdf\SKILL.md" -Value "---`nname: pdf`n---"
    Set-Content -Path "$h\CLAUDE.md" -Value "fake-claude-md"
    Set-Content -Path (Join-Path $Payload "forge-council\growth\experiences.db") -Value "fake-db"
    Set-Content -Path (Join-Path $Payload "forge-council\growth\role_overrides.yaml") -Value "fake-overrides"
    Write-FixtureManifest "this-project"
    git init -q $Repo 2>&1 | Out-Null      # pack checks .gitignore against the payload
}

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

function New-FakeUserProfile {
    # pack reads the DATA root from USERPROFILE (no parameter), so the harness moves
    # the variable for the duration of a pack call and puts it back afterwards.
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

# -- 1. restore, default scope ------------------------------------------------
Section "restore, default scope"
$out = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "home1"),
                                   "-DataHome", (Join-Path $Fixture "data1"), "-SkipGrowthSync")
$ownMem = Join-Path $Fixture "home1\projects\$Slug\memory"
Assert "own memory re-keyed to this machine's slug" (Test-Path (Join-Path $ownMem "MEMORY.md")) $Slug
Assert "nested memory subdir carried" (Test-Path (Join-Path $ownMem "nested\deep.md"))
Assert "the payload key dir is not recreated" (-not (Test-Path (Join-Path $Fixture "home1\projects\$Key")))
Assert "foreign memory skipped" (-not (Test-Path (Join-Path $Fixture "home1\projects\D--ProgramData-Projects-Quant")))
Assert "foreign cc-connect memory skipped" (-not (Test-Path (Join-Path $Fixture "home1\projects\C--Users-BenH--cc-connect")))
Assert "local non-council skill restored" (Test-Path (Join-Path $Fixture "home1\skills\pdf\SKILL.md"))
Assert "hashed council skill copy NOT restored" (-not (Test-Path (Join-Path $Fixture "home1\skills\Cu4Oo2k3")))
Assert "canonical council skill name NOT restored" (-not (Test-Path (Join-Path $Fixture "home1\skills\council")))
Assert "reported the re-key" ($out -match "re-keyed $Key ->")
Assert "reported the foreign skip count" ($out -match "skipped 3 other project\(s\)")
Assert "warned that a this-project payload carries them" ($out -match "packed before the scope fix")
Assert "verified both growth hashes" (($out -match "ok  growth\\experiences.db") -and ($out -match "ok  growth\\role_overrides.yaml"))
Assert "refused the council skill copies it found" (($out -match "skills\\Cu4Oo2k3 is a copy of a repo-owned council skill") -and
                                                   ($out -match "skills\\council is a copy of a repo-owned council skill"))

# -- 2. helper predicates -----------------------------------------------------
Section "helper predicates"
Assert "slug ignores a trailing separator" ((Get-ProjectSlug ($Repo + "\")) -eq $Slug)
Assert "key is path-independent" ((Get-ProjectName "D:\ProgramData\Projects\ForgeCouncil") -eq "ForgeCouncil")
Assert "key of this fixture" ($Key -eq "forgecouncil") $Key
Assert "own dir by key" (Test-OwnProjectDir $Key $Repo)
Assert "own dir by this machine's slug" (Test-OwnProjectDir $Slug $Repo)
Assert "another machine's path-derived name is NOT recognised" (-not (Test-OwnProjectDir "D--ProgramData-Projects-ForgeCouncil" $Repo))
Assert "foreign project rejected" (-not (Test-OwnProjectDir "D--ProgramData-Projects-Quant" $Repo))
Assert "case-insensitive key match" (Test-OwnProjectDir "ForgeCouncil" $Repo)
$broken = Test-SecretPatterns
Assert ("all {0} credential patterns match their own sample" -f $script:SecretPatterns.Count) ($broken.Count -eq 0) ($broken -join ", ")

# -- 3. legacy payload (own dir named after the packing machine's path) -------
Section "legacy payload is refused, loudly"
$ownPayloadDir = Join-Path $Payload "claude-home\projects\$Key"
Rename-Item $ownPayloadDir "D--ProgramData-Projects-ForgeCouncil"
$outLegacy = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "homeLegacy"),
                                         "-DataHome", (Join-Path $Fixture "dataLegacy"), "-SkipGrowthSync")
Rename-Item (Join-Path $Payload "claude-home\projects\D--ProgramData-Projects-ForgeCouncil") $Key
Assert "says nothing in the payload belongs to this project" ($outLegacy -match "nothing in the payload belongs to this project")
Assert "names the key it looked for" ($outLegacy -match "the key '$Key'")
Assert "explains the pre-2026-10-02 naming" ($outLegacy -match "packed before 2026-10-02 names that dir")
Assert "wrote no memory dir" (-not (Test-Path (Join-Path $Fixture "homeLegacy\projects\$Slug\memory\MEMORY.md")))

# -- 4. restore is idempotent -------------------------------------------------
Section "restore is idempotent"
$before = (Get-ChildItem (Join-Path $Fixture "home1") -Recurse -File -Force | Measure-Object).Count
$out2 = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "home1"),
                                    "-DataHome", (Join-Path $Fixture "data1"), "-SkipGrowthSync", "-Force")
$after = (Get-ChildItem (Join-Path $Fixture "home1") -Recurse -File -Force | Measure-Object).Count
Assert "second run adds no files" ($before -eq $after) "$before -> $after"
Assert "second run copies 0 memory files" ($out2 -match "memory: 0 file\(s\) copied")

# -- 5. -AllProjectMemory widens ----------------------------------------------
Section "-AllProjectMemory widens, default does not"
$out3 = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "home3"),
                                    "-DataHome", (Join-Path $Fixture "data3"), "-SkipGrowthSync", "-AllProjectMemory")
Assert "foreign memory restored under its own name" (Test-Path (Join-Path $Fixture "home3\projects\D--ProgramData-Projects-Quant\memory\MEMORY.md"))
Assert "own memory still re-keyed" (Test-Path (Join-Path $Fixture "home3\projects\$Slug\memory\MEMORY.md"))
Assert "no skip report when widening" (-not ($out3 -match "skipped \d+ other"))

# -- 6. a payload that fails its integrity check writes nothing ---------------
Section "tampered payload is refused before anything is written"
Set-Content -Path (Join-Path $Payload "forge-council\growth\experiences.db") -Value "TAMPERED"
$homeTamper = Join-Path $Fixture "homeTamper"
$outTamper = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $homeTamper,
                                         "-DataHome", (Join-Path $Fixture "dataTamper"), "-SkipGrowthSync")
Assert "reports the hash mismatch" ($outTamper -match "HASH MISMATCH")
Assert "refuses to continue" ($outTamper -match "failed its integrity check")
Assert "wrote no memory" (-not (Test-Path (Join-Path $homeTamper "projects")))
Assert "wrote no data" (-not (Test-Path (Join-Path $Fixture "dataTamper")))
Set-Content -Path (Join-Path $Payload "forge-council\growth\experiences.db") -Value "fake-db"
Write-FixtureManifest "this-project"

# -- 7. pack: scope, keying, config.yaml, skill filtering ---------------------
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
Set-Content -Path (Join-Path $home4 "CLAUDE.md") -Value "# global"
Set-Content -Path (Join-Path $Repo "config.yaml") -Value "proxy_headers:`n  x-fixture-session: `"{uuid}`"`n"

$env:USERPROFILE = New-FakeUserProfile
$out4 = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
$packedNames = @(Get-ChildItem (Join-Path $Payload "claude-home\projects") -Directory | ForEach-Object { $_.Name })
Assert "payload carries exactly one project dir" ($packedNames.Count -eq 1) ($packedNames -join ",")
Assert "keyed by project name, not by the local slug" ($packedNames[0] -eq $Key) ($packedNames -join ",")
Assert "foreign memory not packed" (-not ($packedNames -contains "D--ProgramData-Projects-Quant"))
Assert "council skill copy not packed" (-not (Test-Path (Join-Path $Payload "claude-home\skills\Cu4Oo2k3")))
Assert "non-council skill packed" (Test-Path (Join-Path $Payload "claude-home\skills\pdf\SKILL.md"))
Assert "config.yaml carried" (Test-Path (Join-Path $Payload "config.yaml"))
Assert "credential patterns are proven before the scan" ($out4 -match "Credential patterns: \d+, each verified against a sample")
$man = Get-Content (Join-Path $Payload "MANIFEST.txt") -Encoding UTF8
Assert "manifest declares this-project scope" ([bool]($man -match "^Memory scope:\s+this-project"))
Assert "manifest records the key" ([bool]($man -match "memory dir: $Key"))

$env:USERPROFILE = New-FakeUserProfile
$out4b = Invoke-RealScript $Pack @("-RepoRoot", ($Repo + "\"), "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
$namesB = @(Get-ChildItem (Join-Path $Payload "claude-home\projects") -Directory | ForEach-Object { $_.Name })
Assert "trailing separator on -RepoRoot still packs this project" (($namesB.Count -eq 1) -and ($namesB[0] -eq $Key)) ($namesB -join ",")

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
Assert "manifest still declares a scope" ([bool]($man4c -match "^Memory scope:\s+this-project"))
Assert "manifest records that nothing was packed" ([bool]($man4c -match "memory dir: \(none\)"))

# -- 8. pack refuses to carry a credential -----------------------------------
Section "pack refuses a payload containing a credential"
$planted = "oc_" + "sk_" + ("a" * 40)
Set-Content -Path (Join-Path $home4 "projects\$Slug\memory\MEMORY.md") -Value ("pasted token: " + $planted)
$env:USERPROFILE = New-FakeUserProfile
$out5 = Invoke-RealScript $Pack @("-RepoRoot", $Repo, "-ClaudeHome", $home4)
$env:USERPROFILE = $savedProfile
Assert "recognises the token shape this machine's provider uses" ($out5 -match "Possible secret \[OpenCode token\]")
Assert "rejects the payload" ($out5 -match "Credential scan hit - payload rejected")
Set-Content -Path (Join-Path $home4 "projects\$Slug\memory\MEMORY.md") -Value "# mine"

# -- 9. restore places config.yaml, never overwrites a local one -------------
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
                                      "-DataHome", (Join-Path $Fixture "data6"), "-SkipGrowthSync", "-Force")
Assert "kept the local config.yaml" ((Get-Content (Join-Path $Repo "config.yaml") -Raw) -match "x-local-only")
Assert "payload version landed as .incoming" (Test-Path (Join-Path $Repo "config.yaml.incoming"))
Assert "reported the conflict" ($out6b -match "CONFLICT config.yaml differs")
Remove-Item (Join-Path $Repo "config.yaml.incoming") -Force

# -- 10. -DryRun: a plan, and not one byte written --------------------------
Section "restore -DryRun writes nothing"
$dryHome = Join-Path $Fixture "homeDry"
$dryData = Join-Path $Fixture "dataDry"
Remove-Item (Join-Path $Repo "config.yaml") -Force      # so placing it is part of the plan
$outDry = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", $dryHome,
                                       "-DataHome", $dryData, "-SkipGrowthSync", "-DryRun")
Assert "announces the dry run" ($outDry -match "DRY RUN")
Assert "plans the data tree copy" ($outDry -match "copy tree")
Assert "plans the memory copy" ($outDry -match "copy  .*memory")
Assert "plans to place config.yaml" ($outDry -match "config\.yaml")
Assert "says nothing was written" ($outDry -match "nothing was written")
Assert "created no claude home" (-not (Test-Path $dryHome))
Assert "created no data home" (-not (Test-Path $dryData))
Assert "placed no config.yaml" (-not (Test-Path (Join-Path $Repo "config.yaml")))
Assert "exited clean" ($script:LastExitCode -eq 0) ("exit=" + $script:LastExitCode)
Copy-Item (Join-Path $Payload "config.yaml") (Join-Path $Repo "config.yaml") -Force

Section "restore -DryRun still refuses a bad payload"
Set-Content -Path (Join-Path $Payload "forge-council\growth\experiences.db") -Value "TAMPERED"
$outDryBad = Invoke-RealScript $Restore @("-RepoRoot", $Repo, "-ClaudeHome", (Join-Path $Fixture "homeDryBad"),
                                          "-DataHome", (Join-Path $Fixture "dataDryBad"), "-SkipGrowthSync", "-DryRun")
Assert "reports the mismatch before any plan" ($outDryBad -match "HASH MISMATCH")
Assert "refuses" ($outDryBad -match "failed its integrity check")
Set-Content -Path (Join-Path $Payload "forge-council\growth\experiences.db") -Value "fake-db"
Write-FixtureManifest "this-project"

# -- 11. verify: scope, credentials, config ----------------------------------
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
# Flatten before matching: the Check writer wraps long details at console width,
# so a multi-word fragment can arrive split across two lines.
Assert "says how to fix it" (($out9 -replace "\s+", " ") -match "restore-migration\.ps1")
Copy-Item (Join-Path $Payload "config.yaml") (Join-Path $Repo "config.yaml") -Force

# -- summary -----------------------------------------------------------------
Write-Host ""
if (-not $KeepFixtures -and (Test-Path $Fixture)) { Remove-Item $Fixture -Recurse -Force }
Write-Host ("RESULT: {0} passed, {1} failed" -f $script:Passed, $script:Failed)
if ($script:Failed -gt 0) { exit 1 }
exit 0
