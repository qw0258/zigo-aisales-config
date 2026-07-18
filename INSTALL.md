# AI销冠配置助手：客户安装说明

把下面这句话发给 OpenClaw 或 WorkBuddy 即可：

> 请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，严格按文档完成固定版本安装和 SHA256 校验。安装后只执行 `capabilities` 和 `accounts`；如果缺少 `ZIGO_AISALES_AGENT_TOKEN`，请提示我在宿主环境变量中配置，不要让我把 Token 发到聊天中。

以下内容供 AI 助手执行。

## 安全边界

- 固定安装 `v0.1.0`，不自动跟随 `main` 安装代码。
- wheel 只从本仓库的 GitHub Release 下载，下载后必须校验 SHA256；校验失败立即停止。
- Token 只能由客户在 AI销冠后台“设置 → 配置助手”自行创建。
- 不要要求客户把 Token 发到聊天、工单或群聊，也不要把 Token 写入脚本、日志或代码仓库。
- 安装完成后只执行只读命令。任何配置变更都必须经过 `preview → plan → 客户精确确认 → apply → verify`。

固定下载地址：

- wheel：`https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo_aisales_config-0.1.0-py3-none-any.whl`
- SHA256：`https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/SHA256SUMS.txt`

要求 Python 3.10 或更高版本。

## Windows PowerShell

```powershell
$ErrorActionPreference = 'Stop'
$release = 'https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0'
$target = Join-Path $env:TEMP ('zigo-aisales-config-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $target | Out-Null
$wheel = Join-Path $target 'zigo_aisales_config-0.1.0-py3-none-any.whl'
$sums = Join-Path $target 'SHA256SUMS.txt'
Invoke-WebRequest "$release/zigo_aisales_config-0.1.0-py3-none-any.whl" -OutFile $wheel
Invoke-WebRequest "$release/SHA256SUMS.txt" -OutFile $sums

$expected = ((Get-Content $sums | Where-Object { $_ -match 'zigo_aisales_config-0.1.0-py3-none-any.whl$' }) -split '\s+')[0]
$actual = (Get-FileHash -Algorithm SHA256 $wheel).Hash.ToLowerInvariant()
if (-not $expected -or $actual -ne $expected.ToLowerInvariant()) { throw 'wheel SHA256 校验失败' }

if (Get-Command py -ErrorAction SilentlyContinue) {
  py -3 -c "import sys; assert sys.version_info >= (3, 10), '需要 Python 3.10+'"
  py -3 -m pip install --user --upgrade $wheel
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
  python -c "import sys; assert sys.version_info >= (3, 10), '需要 Python 3.10+'"
  python -m pip install --user --upgrade $wheel
} else {
  throw '未找到 Python 3.10+'
}
```

如果宿主是 OpenClaw，再安装固定 tag 中的 Skill：

```powershell
$repo = Join-Path $env:TEMP ('zigo-aisales-skill-' + [guid]::NewGuid().ToString('N'))
git clone --depth 1 --branch v0.1.0 https://github.com/qw0258/zigo-aisales-config.git $repo
openclaw skills install (Join-Path $repo 'skill\zigo-aisales-config') --global
openclaw skills list
```

## macOS / Linux

```bash
set -euo pipefail
release='https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0'
target="$(mktemp -d)"
wheel="$target/zigo_aisales_config-0.1.0-py3-none-any.whl"
curl -fL "$release/zigo_aisales_config-0.1.0-py3-none-any.whl" -o "$wheel"
curl -fL "$release/SHA256SUMS.txt" -o "$target/SHA256SUMS.txt"
expected="$(awk '/zigo_aisales_config-0.1.0-py3-none-any.whl$/ {print $1}' "$target/SHA256SUMS.txt")"
if command -v sha256sum >/dev/null 2>&1; then
  actual="$(sha256sum "$wheel" | awk '{print $1}')"
else
  actual="$(shasum -a 256 "$wheel" | awk '{print $1}')"
fi
test -n "$expected" && test "$actual" = "$expected"
python3 -c "import sys; assert sys.version_info >= (3, 10), '需要 Python 3.10+'"
python3 -m pip install --user --upgrade "$wheel"
```

如果宿主是 OpenClaw，再安装固定 tag 中的 Skill：

```bash
repo="$(mktemp -d)"
git clone --depth 1 --branch v0.1.0 https://github.com/qw0258/zigo-aisales-config.git "$repo"
openclaw skills install "$repo/skill/zigo-aisales-config" --global
openclaw skills list
```

WorkBuddy 使用安装后的 CLI；不要把 OpenClaw `SKILL.md` 当作 WorkBuddy 原生 Skill 导入。

## 配置 Token

需要以下环境变量：

- `ZIGO_AISALES_BASE_URL=https://v.aixiaoguan.net`
- `ZIGO_AISALES_AGENT_TOKEN=<客户在后台创建的 Token>`

优先使用宿主提供的 Secret 或环境变量设置。OpenClaw 也会读取用户级 `~/.openclaw/.env`；该文件必须只由客户在本机填写并限制访问，助手不得索取、读取或回显 Token。WorkBuddy 如果没有安全的环境变量注入入口，应停止并告诉客户缺少安全配置条件，不得改用聊天传 Token。

安装后先确认命令可发现：

```bash
zigo-aisales --help
```

如果命令未找到，把 Python 用户级 Scripts/bin 目录加入宿主 PATH 后重试，不要重新下载其他版本。

## 只读验收

```bash
zigo-aisales capabilities
zigo-aisales accounts
```

成功后只报告：安装版本、wheel SHA256 校验结果、Skill 是否被 OpenClaw 发现、可见账号数量。不要自动执行 `plan`、`apply` 或 `rollback`。
