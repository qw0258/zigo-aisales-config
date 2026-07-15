param(
    [ValidateSet("All", "Codex", "OpenClaw", "CodeBuddy")]
    [string]$HostName = "All"
)

$ErrorActionPreference = "Stop"
$source = Join-Path $PSScriptRoot "..\skill\zigo-aisales-config"
$source = (Resolve-Path -LiteralPath $source).Path
if (-not (Test-Path -LiteralPath (Join-Path $source "SKILL.md"))) {
    throw "SKILL.md not found: $source"
}

$targets = @{}
if ($HostName -in @("All", "Codex")) {
    $targets["Codex"] = Join-Path $HOME ".codex\skills\zigo-aisales-config"
}
if ($HostName -in @("All", "OpenClaw")) {
    $targets["OpenClaw"] = Join-Path $HOME ".openclaw\skills\zigo-aisales-config"
}
if ($HostName -in @("All", "CodeBuddy")) {
    $targets["CodeBuddy"] = Join-Path $HOME ".codebuddy\skills\zigo-aisales-config"
}

foreach ($entry in $targets.GetEnumerator()) {
    $target = [IO.Path]::GetFullPath($entry.Value)
    $parent = Split-Path -Parent $target
    if ((Split-Path -Leaf $target) -ne "zigo-aisales-config") {
        throw "refusing unexpected skill target: $target"
    }
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    if (Test-Path -LiteralPath $target) {
        Remove-Item -LiteralPath $target -Recurse -Force
    }
    Copy-Item -LiteralPath $source -Destination $target -Recurse
    if (-not (Test-Path -LiteralPath (Join-Path $target "SKILL.md"))) {
        throw "$($entry.Key) skill installation failed: $target"
    }
    [PSCustomObject]@{
        host = $entry.Key
        path = $target
        installed = $true
    }
}
