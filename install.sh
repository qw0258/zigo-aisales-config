#!/usr/bin/env bash
set -uo pipefail

base_url="https://v.aixiaoguan.net"
token=""
stage="environment"
temporary_dir=""
installed=false
configured=false

json_error() {
  local reason="$1"
  local remediation="$2"
  INSTALL_STAGE="$stage" INSTALL_REASON="$reason" INSTALL_REMEDIATION="$remediation" \
    INSTALL_INSTALLED="$installed" INSTALL_CONFIGURED="$configured" \
    "$python" - <<'PY'
import json
import os

print(json.dumps({
    "installed": os.environ["INSTALL_INSTALLED"] == "true",
    "configured": os.environ["INSTALL_CONFIGURED"] == "true",
    "stage": os.environ["INSTALL_STAGE"],
    "reason": os.environ["INSTALL_REASON"],
    "remediation": os.environ["INSTALL_REMEDIATION"],
}, ensure_ascii=False))
PY
}

fail() {
  json_error "$1" "$2"
  exit 1
}

cleanup() {
  if [ -n "$temporary_dir" ] && [ -d "$temporary_dir" ]; then
    rm -rf -- "$temporary_dir"
  fi
}
trap cleanup EXIT

while [ "$#" -gt 0 ]; do
  case "$1" in
    --base-url)
      [ "$#" -ge 2 ] || { echo '{"installed":false,"configured":false,"stage":"arguments","reason":"--base-url 缺少值","remediation":"同时传入服务地址和 Token"}'; exit 1; }
      base_url="$2"
      shift 2
      ;;
    --token)
      [ "$#" -ge 2 ] || { echo '{"installed":false,"configured":false,"stage":"arguments","reason":"--token 缺少值","remediation":"传入后台创建的 Agent Token"}'; exit 1; }
      token="$2"
      shift 2
      ;;
    *)
      echo '{"installed":false,"configured":false,"stage":"arguments","reason":"存在不支持的参数","remediation":"仅使用 --base-url 和 --token"}'
      exit 1
      ;;
  esac
done

[ -n "$token" ] || { echo '{"installed":false,"configured":false,"stage":"arguments","reason":"缺少 Agent Token","remediation":"使用 --token 传入后台创建的 Token"}'; exit 1; }

python=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 10))' >/dev/null 2>&1; then
    python="$(command -v "$candidate")"
    break
  fi
done
[ -n "$python" ] || { echo '{"installed":false,"configured":false,"stage":"environment","reason":"未找到 Python 3.10+","remediation":"请先安装或启用 Agent 自带的 Python 3.10+"}'; exit 1; }
"$python" -m pip --version >/dev/null 2>&1 || fail "当前 Python 缺少 pip" "请为该 Python 启用 pip 后重试"

temporary_dir="$(mktemp -d)" || fail "无法创建临时目录" "请检查当前用户的临时目录权限"
wheel="$temporary_dir/zigo-aisales-config.whl"

stage="download"
INSTALL_WHEEL="$wheel" "$python" - <<'PY' || fail "无法下载最新 CLI Release" "请确认可以访问 GitHub Releases 后重试"
import json
import os
import re
from urllib.request import Request, urlopen

api = "https://api.github.com/repos/qw0258/zigo-aisales-config/releases/latest"
request = Request(api, headers={"Accept": "application/vnd.github+json", "User-Agent": "zigo-aisales-installer"})
with urlopen(request, timeout=30) as response:
    release = json.load(response)
assets = [asset for asset in release.get("assets", []) if re.fullmatch(r"zigo_aisales_config-.+-py3-none-any\.whl", str(asset.get("name", "")))]
if len(assets) != 1:
    raise RuntimeError("latest release must contain exactly one universal wheel")
download = Request(assets[0]["browser_download_url"], headers={"User-Agent": "zigo-aisales-installer"})
with urlopen(download, timeout=60) as response, open(os.environ["INSTALL_WHEEL"], "wb") as output:
    output.write(response.read())
PY

stage="install"
"$python" -m pip install --user --upgrade "$wheel" >/dev/null 2>&1 || fail "CLI 安装失败" "请检查当前用户的 pip 安装权限后重试"

cli_path="$($python - <<'PY'
import os
import site

name = "zigo-aisales.exe" if os.name == "nt" else "zigo-aisales"
print(os.path.join(site.getuserbase(), "Scripts" if os.name == "nt" else "bin", name))
PY
)"
[ -x "$cli_path" ] || fail "安装后未找到 CLI" "请检查 Python 用户脚本目录是否可写"
version="$($python -c "from importlib.metadata import version; print(version('zigo-aisales-config'))")" || fail "无法读取安装版本" "请重新执行安装器"
installed=true

stage="configure"
"$cli_path" --base-url "$base_url" configure --token "$token" >/dev/null 2>&1 || fail "凭据配置失败" "请确认服务地址和 Agent Token 有效"
configured=true

stage="capabilities"
capabilities_file="$temporary_dir/capabilities.json"
"$cli_path" capabilities >"$capabilities_file" 2>/dev/null || fail "capabilities 验收失败" "请确认服务可访问且 Token 包含 config:read 权限"

stage="accounts"
accounts_file="$temporary_dir/accounts.json"
"$cli_path" accounts >"$accounts_file" 2>/dev/null || fail "accounts 验收失败" "请确认 Token 所属租户存在可见账号"

stage="skill"
"$cli_path" skill-update --host auto >/dev/null 2>&1 || true

INSTALL_CLI_PATH="$cli_path" INSTALL_VERSION="$version" INSTALL_ACCOUNTS="$accounts_file" "$python" - <<'PY'
import json
import os

with open(os.environ["INSTALL_ACCOUNTS"], encoding="utf-8") as stream:
    accounts = json.load(stream)
items = accounts.get("items", []) if isinstance(accounts, dict) else []
print(json.dumps({
    "installed": True,
    "configured": True,
    "version": os.environ["INSTALL_VERSION"],
    "cli_path": os.environ["INSTALL_CLI_PATH"],
    "capabilities_ok": True,
    "accounts_ok": True,
    "account_count": len(items) if isinstance(items, list) else 0,
}, ensure_ascii=False))
PY
