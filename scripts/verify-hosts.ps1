param(
    [ValidateSet("All", "Codex", "OpenClaw", "CodeBuddy")]
    [string]$HostName = "All",
    [switch]$RequireRuntime
)

$ErrorActionPreference = "Stop"
$sourceSkill = Join-Path $PSScriptRoot "..\skill\zigo-aisales-config\SKILL.md"
$sourceSkill = (Resolve-Path -LiteralPath $sourceSkill).Path
$sourceHash = (Get-FileHash -LiteralPath $sourceSkill -Algorithm SHA256).Hash

$hosts = @()
if ($HostName -in @("All", "Codex")) {
    $hosts += [PSCustomObject]@{
        name = "Codex"
        target = Join-Path $HOME ".codex\skills\zigo-aisales-config\SKILL.md"
        commands = @("codex")
    }
}
if ($HostName -in @("All", "OpenClaw")) {
    $hosts += [PSCustomObject]@{
        name = "OpenClaw"
        target = Join-Path $HOME ".openclaw\skills\zigo-aisales-config\SKILL.md"
        commands = @("openclaw")
    }
}
if ($HostName -in @("All", "CodeBuddy")) {
    $hosts += [PSCustomObject]@{
        name = "CodeBuddy/WorkBuddy"
        target = Join-Path $HOME ".codebuddy\skills\zigo-aisales-config\SKILL.md"
        commands = @("codebuddy", "workbuddy")
    }
}

$results = foreach ($hostEntry in $hosts) {
    $installed = Test-Path -LiteralPath $hostEntry.target
    $hashMatches = $false
    if ($installed) {
        $hashMatches = (Get-FileHash -LiteralPath $hostEntry.target -Algorithm SHA256).Hash -eq $sourceHash
    }

    $runtimeCommand = $null
    foreach ($candidate in $hostEntry.commands) {
        $runtimeCommand = Get-Command $candidate -ErrorAction SilentlyContinue
        if ($runtimeCommand) {
            break
        }
    }

    $runtimeVerified = $false
    $runtimeEvidence = if ($runtimeCommand) { "host command found" } else { "host command not installed" }
    if ($hostEntry.name -eq "OpenClaw" -and $runtimeCommand) {
        $output = & $runtimeCommand.Source skills info zigo-aisales-config 2>&1 | Out-String
        $runtimeVerified = $LASTEXITCODE -eq 0 -and $output -match "Ready"
        $runtimeEvidence = if ($runtimeVerified) { "openclaw skills info: Ready" } else { "openclaw did not report Ready" }
    }

    [PSCustomObject]@{
        host = $hostEntry.name
        installed = $installed
        hash_matches = $hashMatches
        runtime_present = [bool]$runtimeCommand
        runtime_verified = $runtimeVerified
        evidence = $runtimeEvidence
        path = $hostEntry.target
    }
}

$results

$staticFailures = @($results | Where-Object { -not $_.installed -or -not $_.hash_matches })
if ($staticFailures.Count -gt 0) {
    throw "one or more skill installations failed static verification"
}
if ($RequireRuntime) {
    $runtimeFailures = @($results | Where-Object { -not $_.runtime_verified })
    if ($runtimeFailures.Count -gt 0) {
        throw "one or more hosts did not pass runtime skill discovery"
    }
}
