param(
    [string]$BaseUrl = "https://v.aixiaoguan.net",
    [Parameter(Mandatory = $true)]
    [string]$Token
)

$ErrorActionPreference = "Stop"
$stage = "environment"
$temporaryDirectory = $null
$installed = $false
$configured = $false

function Write-InstallFailure {
    param([string]$Reason, [string]$Remediation)
    $safeReason = if ($Token) { $Reason.Replace($Token, "<redacted>") } else { $Reason }
    [PSCustomObject]@{
        installed = $installed
        configured = $configured
        stage = $stage
        reason = $safeReason
        remediation = $Remediation
    } | ConvertTo-Json -Compress
}

try {
    $python = $null
    foreach ($candidate in @("py", "python", "python3")) {
        if (-not (Get-Command $candidate -ErrorAction SilentlyContinue)) { continue }
        $prefix = if ($candidate -eq "py") { @("-3") } else { @() }
        & $candidate @prefix -c "import sys; raise SystemExit(sys.version_info < (3, 10))" 2>$null
        if ($LASTEXITCODE -eq 0) {
            $python = (& $candidate @prefix -c "import sys; print(sys.executable)").Trim()
            break
        }
    }
    if (-not $python) { throw "未找到 Python 3.10+" }
    & $python -m pip --version *> $null
    if ($LASTEXITCODE -ne 0) { throw "当前 Python 缺少 pip" }

    $temporaryDirectory = Join-Path ([IO.Path]::GetTempPath()) ("zigo-aisales-install-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Path $temporaryDirectory | Out-Null
    $wheel = Join-Path $temporaryDirectory "zigo-aisales-config.whl"

    $stage = "download"
    $headers = @{ Accept = "application/vnd.github+json"; "User-Agent" = "zigo-aisales-installer" }
    $release = Invoke-RestMethod -Uri "https://api.github.com/repos/qw0258/zigo-aisales-config/releases/latest" -Headers $headers
    $assets = @($release.assets | Where-Object { $_.name -match '^zigo_aisales_config-.+-py3-none-any\.whl$' })
    if ($assets.Count -ne 1) { throw "最新 Release 必须包含且只能包含一个通用 wheel" }
    Invoke-WebRequest -Uri $assets[0].browser_download_url -Headers @{ "User-Agent" = "zigo-aisales-installer" } -OutFile $wheel

    $stage = "install"
    & $python -m pip install --user --upgrade $wheel *> $null
    if ($LASTEXITCODE -ne 0) { throw "CLI 安装失败" }
    $userBase = (& $python -m site --user-base).Trim()
    $cliPath = Join-Path (Join-Path $userBase "Scripts") "zigo-aisales.exe"
    if (-not (Test-Path -LiteralPath $cliPath -PathType Leaf)) { throw "安装后未找到 CLI：$cliPath" }
    $version = (& $python -c "from importlib.metadata import version; print(version('zigo-aisales-config'))").Trim()
    $installed = $true

    $stage = "configure"
    & $cliPath --base-url $BaseUrl configure --token $Token *> $null
    if ($LASTEXITCODE -ne 0) { throw "凭据配置失败；请确认服务地址和 Agent Token 有效" }
    $configured = $true

    $stage = "capabilities"
    $capabilitiesText = (& $cliPath capabilities 2>$null | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "capabilities 验收失败；请确认服务可访问且 Token 包含 config:read 权限" }
    $null = $capabilitiesText | ConvertFrom-Json

    $stage = "accounts"
    $accountsText = (& $cliPath accounts 2>$null | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "accounts 验收失败；请确认 Token 所属租户存在可见账号" }
    $accounts = $accountsText | ConvertFrom-Json

    $stage = "skill"
    & $cliPath skill-update --host auto *> $null

    $items = @($accounts.items)
    [PSCustomObject]@{
        installed = $true
        configured = $true
        version = $version
        cli_path = $cliPath
        capabilities_ok = $true
        accounts_ok = $true
        account_count = $items.Count
    } | ConvertTo-Json -Compress
} catch {
    $remediation = switch ($stage) {
        "environment" { "请先安装或启用 Agent 自带的 Python 3.10+ 和 pip" }
        "download" { "请确认可以访问 GitHub Releases 后重试" }
        "install" { "请检查当前用户的 pip 安装权限后重试" }
        "configure" { "请确认服务地址和 Agent Token 有效" }
        "capabilities" { "请确认服务可访问且 Token 包含 config:read 权限" }
        "accounts" { "请确认 Token 所属租户存在可见账号" }
        default { "请根据失败阶段检查环境后重试" }
    }
    Write-InstallFailure -Reason $_.Exception.Message -Remediation $remediation
    exit 1
} finally {
    if ($temporaryDirectory -and (Test-Path -LiteralPath $temporaryDirectory)) {
        Remove-Item -LiteralPath $temporaryDirectory -Recurse -Force -ErrorAction SilentlyContinue
    }
}
