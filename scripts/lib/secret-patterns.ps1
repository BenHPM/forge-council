<#
Credential patterns shared by pack-migration.ps1 (which refuses to pack a payload
that contains a hit) and verify-deployment.ps1 (which re-checks the committed
payload).

Every entry carries a Sample that the pattern MUST match. Test-SecretPatterns runs
each pattern against its own sample, so a pattern that cannot catch the shape it
claims to catch fails loudly instead of silently passing a real key through. That
failure mode is not hypothetical: the previous list caught sk-ant-... but not
oc_sk_... (the provider this machine actually uses) nor ccs-... (the cc-switch
gateway token) - both real prefixes, neither matched, and nothing said so.

Samples are deliberately obvious fakes (x-runs and the documented EXAMPLE forms),
so this file does not trip GitHub's own secret scanning once pushed.

Keep this file pure ASCII - Windows PowerShell 5.1 reads .ps1 as the system ANSI
codepage, and non-ASCII breaks string literals at parse time.
#>

$script:SecretPatterns = @(
    @{ Name = "Anthropic/OpenAI-style key"; Rx = "sk-[A-Za-z0-9_\-]{20,}";
       Sample = ("sk-ant-api03-" + ("x" * 28)) },
    # The provider this machine runs on. A real token looks like oc_sk_<40 chars>
    # and matched NOTHING in the list before 2026-10-02.
    @{ Name = "OpenCode token";              Rx = "oc_sk_[A-Za-z0-9_\-]{20,}";
       Sample = ("oc_" + "sk_" + ("x" * 40)) },
    # cc-switch writes this into its own DB for its desktop gateway; it is the same
    # class of secret as a provider token and it lives in the same file.
    @{ Name = "cc-switch gateway token";     Rx = "ccs-[A-Za-z0-9_\-]{20,}";
       Sample = ("ccs-" + ("x" * 32)) },
    @{ Name = "GitHub token";                Rx = "gh[pousr]_[A-Za-z0-9]{20,}";
       Sample = ("ghp_" + ("x" * 36)) },
    @{ Name = "GitHub fine-grained PAT";     Rx = "github_pat_[A-Za-z0-9_]{20,}";
       Sample = ("github_pat_" + ("x" * 24)) },
    @{ Name = "AWS access key id";           Rx = "AKIA[0-9A-Z]{16}";
       Sample = ("AKIA" + "IOSFODNN7EXAMPLE") },
    @{ Name = "Slack token";                 Rx = "xox[baprs]-[A-Za-z0-9\-]{10,}";
       Sample = ("xoxb-" + ("x" * 12)) },
    @{ Name = "Google API key";              Rx = "AIza[0-9A-Za-z_\-]{30,}";
       Sample = ("AIza" + ("x" * 34)) },
    @{ Name = "Private key block";           Rx = "BEGIN [A-Z ]*PRIVATE KEY";
       Sample = "-----BEGIN RSA PRIVATE KEY-----" },
    @{ Name = "Authorization: Bearer";       Rx = "Bearer\s+[A-Za-z0-9_\-\.]{20,}";
       Sample = ("Bearer " + ("x" * 28)) }
)

# Returns the names of patterns that failed to match their own sample (empty = all
# good). Callers abort rather than scan with a broken net.
function Test-SecretPatterns {
    $broken = @()
    foreach ($p in $script:SecretPatterns) {
        if ($p.Sample -notmatch $p.Rx) { $broken += $p.Name }
    }
    return $broken
}

# Scan one file's text; returns the names of the patterns that matched.
function Get-SecretHits {
    param([string]$Text)
    $hits = @()
    foreach ($p in $script:SecretPatterns) {
        if ($Text -match $p.Rx) { $hits += $p.Name }
    }
    return $hits
}
