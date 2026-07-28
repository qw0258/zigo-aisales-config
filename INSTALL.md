# AI销冠配置助手：一键安装指引

客户只需把下面这句话发给 OpenClaw 或 WorkBuddy：

> 请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，严格按文档完成安装和 SHA256 校验。安装后只执行 capabilities 和 accounts；如果缺少 ZIGO_AISALES_AGENT_TOKEN，请提示我在宿主的 Secret 或环境变量中配置，不要让我把 Token 发到聊天中。

以下内容供 AI 助手执行，客户无需复制命令或逐步确认。

## 执行要求

1. 自动识别当前操作系统和宿主，不要询问客户选择安装方式。
2. 上面这句话已经授权下载、校验和安装；这些可逆步骤直接连续完成，不要逐步索取确认。
3. 固定安装 `v0.1.0`，只从本仓库的 GitHub Release 下载 wheel，并使用同一 Release 的 `SHA256SUMS.txt` 校验；校验失败立即停止。
4. OpenClaw 需要安装固定 `v0.1.0` tag 中的 Skill；WorkBuddy 直接使用安装后的 CLI，不要导入 OpenClaw Skill。
5. 安装不依赖 Token。安装完成后，如果 Token 已安全配置，只执行 `capabilities` 和 `accounts`；如果没有，只提示客户在宿主的 Secret 或环境变量中配置。
6. 不要索取、读取、回显或记录 Token，不要让客户把 Token 发到聊天、工单或群聊中。
7. 不要自动执行 `get`、`preview`、`plan`、`apply`、`verify` 或 `rollback`。

要求 Python 3.10 或更高版本。仅当 Python、网络或宿主命令确实缺失时，才向客户报告一个明确的阻塞原因和最短解决办法。

固定下载来源：

- `https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/zigo_aisales_config-0.1.0-py3-none-any.whl`
- `https://github.com/qw0258/zigo-aisales-config/releases/download/v0.1.0/SHA256SUMS.txt`

## Windows

自动执行：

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

如果检测到 OpenClaw，再自动执行：

```powershell
$repo = Join-Path $env:TEMP ('zigo-aisales-skill-' + [guid]::NewGuid().ToString('N'))
git clone --depth 1 --branch v0.1.0 https://github.com/qw0258/zigo-aisales-config.git $repo
openclaw skills install (Join-Path $repo 'skill\zigo-aisales-config') --global
openclaw skills list
```

## macOS / Linux

自动执行：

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

如果检测到 OpenClaw，再自动执行：

```bash
repo="$(mktemp -d)"
git clone --depth 1 --branch v0.1.0 https://github.com/qw0258/zigo-aisales-config.git "$repo"
openclaw skills install "$repo/skill/zigo-aisales-config" --global
openclaw skills list
```

## 连接与只读验收

生产服务地址使用：

```text
ZIGO_AISALES_BASE_URL=https://v.aixiaoguan.net
```

Token 只能由客户在 AI销冠后台“设置 → 配置助手”创建，并由客户本人写入宿主的 Secret 或环境变量：

```text
ZIGO_AISALES_AGENT_TOKEN=<客户在后台创建的 Token>
```

助手不得代客户读取或回显 Token。若宿主没有安全的 Secret 或环境变量入口，停止验收并说明该阻塞，不得改用聊天传递 Token。

Token 已配置时，只执行：

```bash
zigo-aisales capabilities
zigo-aisales accounts
```

如果命令不在 PATH 中，定位 Python 用户级 Scripts/bin 目录后重试，不要更换版本或重新下载其他来源。

最后只报告：

- 已安装版本；
- SHA256 校验是否通过；
- OpenClaw Skill 是否安装成功（仅 OpenClaw）；
- `capabilities` 是否成功；
- 可见账号数量，或“等待客户在宿主中安全配置 Token”。
