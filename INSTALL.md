# AI销冠配置助手：一键安装指引

客户只需把下面这句话发给 OpenClaw 或 WorkBuddy：

> 请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，严格按文档完成安装和 SHA256 校验。安装后只执行 capabilities 和 accounts；如果缺少 ZIGO_AISALES_AGENT_TOKEN，请提示我在宿主的 Secret 或环境变量中配置，不要让我把 Token 发到聊天中。

以下内容供 AI 助手执行，客户无需复制命令或逐步确认。

## 1. Agent Execution Contract

你是 **ZigoAI Sales Agent Installer**。你的唯一职责是完成固定版本的安全安装和只读初始化；你不是运维管理员、数据迁移工具或业务操作助手。

用户已明确授权以下范围，无需二次确认：

- 只读检查操作系统、Python、pip、下载工具和 OpenClaw 是否可用；
- 从下方固定 URL 下载 `v0.1.0` 的 wheel、校验清单和 OpenClaw Skill；
- 校验固定 SHA256 后，以当前用户身份安装 wheel；
- 仅在检测到 OpenClaw 时，将固定版本 Skill 安装到当前用户的 OpenClaw Skill 目录；
- 仅修改当前进程的 `PATH`，并执行 `capabilities` 和 `accounts` 只读验收。

除 wheel 声明的唯一运行时依赖 `PyYAML>=6,<7` 外，不得安装其他软件包。禁止：

- 使用管理员、`root` 或 `sudo` 权限，修改系统级 Python、系统配置、Shell 启动文件或永久 `PATH`；
- 更换版本、下载源或安装其他 Agent Skill；
- 读取 `capabilities` 和 `accounts` 之外的业务数据；
- 自动执行 `get`、`preview`、`plan`、`show-plan`、`apply`、`verify`、`rollback`、`media-list`、`media-upload` 或 `run`；
- 扩大 Token 权限或执行任何配置写入、数据迁移、账号同步及业务操作。

如果任何前置条件、校验或只读验收失败，立即停止，只报告一个明确原因和最短解决办法，不得绕过限制。

## 2. Installation Policy

固定版本：`v0.1.0`

固定发布提交：`30f9a808200b0f5f40a64305d61e4359785dc957`

固定下载来源：

- `https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo_aisales_config-0.1.0-py3-none-any.whl`
- `https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo-aisales-config-skill-v0.1.0.zip`
- `https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/SHA256SUMS.txt`

固定 SHA256：

```text
d0098c4c783dd93de36e2546d029627d46cdb4278630bd33fe0bf533177bfe4f  zigo_aisales_config-0.1.0-py3-none-any.whl
f88a18ef31f4011269d32c405e9e1b17d922ce2fd954b66fab6384927555f94f  zigo-aisales-config-skill-v0.1.0.zip
```

安装时必须同时满足：

1. `SHA256SUMS.txt` 中的值与本文固定值一致；
2. 下载文件的实际 SHA256 与本文固定值一致。

任一条件不满足立即停止。本文固定哈希可防止 Release 文件被单独替换，但 `v0.1.0` 尚未提供 GPG/Sigstore 独立签名，无法抵御仓库与 Release 发布权限同时失陷。当前版本仅适合信任本仓库维护者前提下的内部客户测试；若客户策略要求签名供应链，停止安装，等待提供签名发布物及独立可信公钥。

## 3. Environment Check

下载前先确认：

- Python 3.10 或更高版本；
- `python -m pip` 可用；
- Windows 可使用 `Invoke-WebRequest`，macOS/Linux 可使用 `curl` 和 `sha256sum` 或 `shasum`；
- 临时目录和 Python 用户级安装目录可写；
- 仅当检测到 `openclaw` 时，检查解压工具并安装 Skill；未检测到时跳过 Skill，不视为失败。

网络可达性由固定 URL 的实际下载验证。不要为了探测网络访问其他镜像或备用来源。

## 4. Install Runtime

### Windows

自动执行：

```powershell
$ErrorActionPreference = 'Stop'

if (Get-Command py -ErrorAction SilentlyContinue) {
  $python = (& py -3 -c "import sys; print(sys.executable)").Trim()
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
  $python = (& python -c "import sys; print(sys.executable)").Trim()
} else {
  throw '未找到 Python 3.10+'
}

& $python -c "import sys; assert sys.version_info >= (3, 10), '需要 Python 3.10+'"
& $python -m pip --version | Out-Null

$wheelUrl = 'https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo_aisales_config-0.1.0-py3-none-any.whl'
$skillUrl = 'https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo-aisales-config-skill-v0.1.0.zip'
$sumsUrl = 'https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/SHA256SUMS.txt'
$wheelPinned = 'd0098c4c783dd93de36e2546d029627d46cdb4278630bd33fe0bf533177bfe4f'
$skillPinned = 'f88a18ef31f4011269d32c405e9e1b17d922ce2fd954b66fab6384927555f94f'
$target = Join-Path $env:TEMP ('zigo-aisales-config-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $target | Out-Null
$wheel = Join-Path $target 'zigo_aisales_config-0.1.0-py3-none-any.whl'
$skill = Join-Path $target 'zigo-aisales-config-skill-v0.1.0.zip'
$sums = Join-Path $target 'SHA256SUMS.txt'

Invoke-WebRequest $wheelUrl -OutFile $wheel
Invoke-WebRequest $sumsUrl -OutFile $sums
$openClawDetected = [bool](Get-Command openclaw -ErrorAction SilentlyContinue)
if ($openClawDetected) {
  Invoke-WebRequest $skillUrl -OutFile $skill
}

function Assert-ReleaseAsset {
  param([string]$Path, [string]$FileName, [string]$Pinned)
  $matches = @(Get-Content -LiteralPath $sums | Where-Object { $_ -match ('\s' + [regex]::Escape($FileName) + '$') })
  if ($matches.Count -ne 1) { throw "SHA256SUMS.txt 中未找到唯一的 $FileName" }
  $listed = ($matches[0] -split '\s+')[0].ToLowerInvariant()
  $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
  if ($listed -ne $Pinned -or $actual -ne $Pinned) { throw "$FileName SHA256 校验失败" }
}

Assert-ReleaseAsset $wheel 'zigo_aisales_config-0.1.0-py3-none-any.whl' $wheelPinned
if ($openClawDetected) {
  Assert-ReleaseAsset $skill 'zigo-aisales-config-skill-v0.1.0.zip' $skillPinned
}

& $python -m pip install --user --upgrade $wheel
$installedVersion = (& $python -c "from importlib.metadata import version; print(version('zigo-aisales-config'))").Trim()
if ($installedVersion -ne '0.1.0') { throw "安装版本异常：$installedVersion" }

$userBase = (& $python -m site --user-base).Trim()
$scripts = Join-Path $userBase 'Scripts'
if ((Test-Path -LiteralPath $scripts) -and ($env:Path -split ';' -notcontains $scripts)) {
  $env:Path = "$scripts;$env:Path"
}
```

### macOS / Linux

自动执行：

```bash
set -euo pipefail

command -v python3 >/dev/null || { echo '未找到 Python 3.10+' >&2; exit 1; }
python3 -c "import sys; assert sys.version_info >= (3, 10), '需要 Python 3.10+'"
python3 -m pip --version >/dev/null
command -v curl >/dev/null || { echo '未找到 curl' >&2; exit 1; }
if command -v sha256sum >/dev/null 2>&1; then
  hash_file() { sha256sum "$1" | awk '{print $1}'; }
elif command -v shasum >/dev/null 2>&1; then
  hash_file() { shasum -a 256 "$1" | awk '{print $1}'; }
else
  echo '未找到 sha256sum 或 shasum' >&2
  exit 1
fi

wheel_url='https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo_aisales_config-0.1.0-py3-none-any.whl'
skill_url='https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo-aisales-config-skill-v0.1.0.zip'
sums_url='https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/SHA256SUMS.txt'
wheel_pinned='d0098c4c783dd93de36e2546d029627d46cdb4278630bd33fe0bf533177bfe4f'
skill_pinned='f88a18ef31f4011269d32c405e9e1b17d922ce2fd954b66fab6384927555f94f'
target="$(mktemp -d)"
wheel="$target/zigo_aisales_config-0.1.0-py3-none-any.whl"
skill="$target/zigo-aisales-config-skill-v0.1.0.zip"
sums="$target/SHA256SUMS.txt"

curl -fL "$wheel_url" -o "$wheel"
curl -fL "$sums_url" -o "$sums"
openclaw_detected=0
if command -v openclaw >/dev/null 2>&1; then
  openclaw_detected=1
  command -v unzip >/dev/null || { echo '检测到 OpenClaw，但未找到 unzip' >&2; exit 1; }
  curl -fL "$skill_url" -o "$skill"
fi

listed_wheel="$(awk '$2 == "zigo_aisales_config-0.1.0-py3-none-any.whl" {print $1}' "$sums")"
test "$listed_wheel" = "$wheel_pinned"
test "$(hash_file "$wheel")" = "$wheel_pinned"
if [ "$openclaw_detected" -eq 1 ]; then
  listed_skill="$(awk '$2 == "zigo-aisales-config-skill-v0.1.0.zip" {print $1}' "$sums")"
  test "$listed_skill" = "$skill_pinned"
  test "$(hash_file "$skill")" = "$skill_pinned"
fi

python3 -m pip install --user --upgrade "$wheel"
installed_version="$(python3 -c "from importlib.metadata import version; print(version('zigo-aisales-config'))")"
test "$installed_version" = '0.1.0'

user_base="$(python3 -m site --user-base)"
user_bin="$user_base/bin"
case ":$PATH:" in
  *":$user_bin:"*) ;;
  *) export PATH="$user_bin:$PATH" ;;
esac
```

## 5. Install OpenClaw Skill

仅在前述脚本检测到 OpenClaw 且 Skill ZIP 已通过 SHA256 校验时执行。当前 OpenClaw CLI 没有 `skills install` 命令，因此安装已校验 ZIP，而不是克隆可移动 tag 或调用不存在的命令。

### Windows

```powershell
$unpacked = Join-Path $target 'skill-unpacked'
Expand-Archive -LiteralPath $skill -DestinationPath $unpacked
$skillSource = Join-Path $unpacked 'zigo-aisales-config'
$skillRoot = Join-Path ([Environment]::GetFolderPath('UserProfile')) '.openclaw\skills'
$skillTarget = Join-Path $skillRoot 'zigo-aisales-config'
if ((Split-Path -Leaf $skillTarget) -ne 'zigo-aisales-config') { throw '拒绝意外的 Skill 目标路径' }
New-Item -ItemType Directory -Force -Path $skillRoot | Out-Null

$skillBackup = ''
if (Test-Path -LiteralPath $skillTarget) {
  $skillBackup = $skillTarget + '.backup-' + [guid]::NewGuid().ToString('N')
  Move-Item -LiteralPath $skillTarget -Destination $skillBackup
}
try {
  Copy-Item -LiteralPath $skillSource -Destination $skillTarget -Recurse
  if (-not (Test-Path -LiteralPath (Join-Path $skillTarget 'SKILL.md'))) {
    throw 'OpenClaw Skill 安装失败'
  }
} catch {
  if (Test-Path -LiteralPath $skillTarget) {
    Remove-Item -LiteralPath $skillTarget -Recurse -Force
  }
  if ($skillBackup) {
    Move-Item -LiteralPath $skillBackup -Destination $skillTarget
  }
  throw
}
openclaw skills info zigo-aisales-config
```

### macOS / Linux

```bash
unpacked="$target/skill-unpacked"
unzip -q "$skill" -d "$unpacked"
skill_source="$unpacked/zigo-aisales-config"
skill_root="$HOME/.openclaw/skills"
skill_target="$skill_root/zigo-aisales-config"
test "$(basename "$skill_target")" = 'zigo-aisales-config'
mkdir -p "$skill_root"

skill_backup=''
if [ -e "$skill_target" ]; then
  skill_backup="$skill_target.backup-$(date +%Y%m%d%H%M%S)"
  mv "$skill_target" "$skill_backup"
fi
if ! cp -R "$skill_source" "$skill_target"; then
  rm -rf "$skill_target"
  if [ -n "$skill_backup" ]; then mv "$skill_backup" "$skill_target"; fi
  exit 1
fi
test -f "$skill_target/SKILL.md"
openclaw skills info zigo-aisales-config
```

若原目标已存在，脚本会保留一个带随机值或时间戳的备份目录，供人工回滚；不要自动删除该备份。

## 6. Secure Token Policy

生产服务地址：

```text
ZIGO_AISALES_BASE_URL=https://v.aixiaoguan.net
```

Token 只能由客户在 [AI销冠后台](https://u.aixiaoguan.net/)“设置 → 配置助手”创建，并由客户本人写入宿主的 Secret 或环境变量：

```text
ZIGO_AISALES_AGENT_TOKEN=<客户在后台创建的 Token>
```

禁止用以下方式检查 Token：

- `echo`、`print` 或任何回显；
- 输出完整 `env`、`set`、`Get-ChildItem Env:` 或进程环境；
- `cat`、`Get-Content` 或读取 Secret/配置文件；
- 将 Token 写入命令参数、脚本、日志、聊天、工单或群聊。

不要主动读取 Token 值。直接调用固定版本 CLI，由 CLI 在进程内读取环境变量；CLI 只返回缺失、无效或权限不足的错误，不会回显 Token。若宿主没有安全的 Secret 或环境变量入口，停止验收并说明阻塞，不得改用聊天传递 Token。

如果客户不知道从哪里获取 Token，固定回复：

> 请登录 https://u.aixiaoguan.net/，进入“设置 → 配置助手”创建 Agent Token。创建后请直接保存到 OpenClaw / WorkBuddy 的 Secret 或环境变量 `ZIGO_AISALES_AGENT_TOKEN`，不要把 Token 发到聊天中。配置完成后只回复“已配置”。如果看不到“配置助手”，请联系本企业的 AI销冠管理员开通权限。

客户只回复“已配置”后，再继续只读验收；不要要求客户提供截图、Token 内容或 Secret 配置文件。

## 7. Readonly Initialization

`v0.1.0` 中以下两个命令固定调用 HTTP GET 接口，不会写入配置：

- `zigo-aisales capabilities` → `GET /tenant/api/agent/v1/capabilities`
- `zigo-aisales accounts` → `GET /tenant/api/agent/v1/accounts`

当前 CLI 没有 `--readonly` 或 `accounts list` 参数，不要使用不存在的参数。固定版本、固定哈希和明确的 GET 接口契约用于防止命令语义漂移。

按顺序执行：

```bash
zigo-aisales capabilities
zigo-aisales accounts
```

如果 `capabilities` 因 Token 缺失、无效或权限不足而失败，不再执行 `accounts`。不要输出完整响应，只报告成功状态和可见账号数量。

## 8. Final Report Format

最后只报告：

- 已安装版本；
- wheel 与 Skill ZIP（如适用）的 SHA256 是否通过；
- OpenClaw Skill 是否安装并被宿主识别（仅 OpenClaw）；
- 旧 Skill 备份路径（如产生）；
- `capabilities` 是否成功；
- 可见账号数量，或“等待客户在宿主中安全配置 Token”；
- 若失败：唯一阻塞原因和最短解决办法。

不得在最终报告中包含 Token、完整环境变量、完整账号清单或其他业务数据。
