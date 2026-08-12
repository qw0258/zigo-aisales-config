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
if (-not (Test-Path -LiteralPath (Join-Path $source "VERSION"))) {
    throw "VERSION not found: $source"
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
    $staged = Join-Path $parent (".zigo-aisales-config-install-" + [guid]::NewGuid().ToString("N"))
    $backup = ""
    try {
        Copy-Item -LiteralPath $source -Destination $staged -Recurse
        if (-not (Test-Path -LiteralPath (Join-Path $staged "SKILL.md")) -or
            -not (Test-Path -LiteralPath (Join-Path $staged "VERSION"))) {
            throw "$($entry.Key) staged Skill verification failed: $staged"
        }
        if (Test-Path -LiteralPath $target) {
            $backup = $target + ".backup-" + [guid]::NewGuid().ToString("N")
            Move-Item -LiteralPath $target -Destination $backup
        }
        Move-Item -LiteralPath $staged -Destination $target
    } catch {
        if (Test-Path -LiteralPath $staged) {
            Remove-Item -LiteralPath $staged -Recurse -Force
        }
        if ((-not (Test-Path -LiteralPath $target)) -and $backup) {
            Move-Item -LiteralPath $backup -Destination $target
        }
        throw
    }
    [PSCustomObject]@{
        host = $entry.Key
        path = $target
        installed = $true
        version = (Get-Content -LiteralPath (Join-Path $target "VERSION") -Raw).Trim()
        backup = $backup
    }
}
