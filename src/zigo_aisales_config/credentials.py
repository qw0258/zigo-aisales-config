from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
from pathlib import Path


def credentials_path() -> Path:
    if os.name == "nt":
        root = Path(os.getenv("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
    return root / "zigo-aisales" / "credentials.json"


def load_credentials() -> dict[str, str]:
    path = credentials_path()
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取已保存凭据；请重新运行 zigo-aisales configure（文件：{path}）") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"已保存凭据格式无效；请重新运行 zigo-aisales configure（文件：{path}）")
    return {
        "base_url": str(payload.get("base_url") or "").strip(),
        "agent_token": str(payload.get("agent_token") or "").strip(),
    }


def save_credentials(*, base_url: str, agent_token: str) -> Path:
    path = credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _best_effort_chmod(path.parent, 0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".credentials-", dir=path.parent)
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(
                {"agent_token": agent_token, "base_url": base_url},
                stream,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            stream.write("\n")
        _enforce_private_file(temporary_path)
        os.replace(temporary_path, path)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise
    return path


def _best_effort_chmod(path: Path, mode: int) -> None:
    try:
        os.chmod(path, mode)
    except OSError:
        # Windows 权限由用户配置目录 ACL 负责；POSIX 主机仍会严格设置模式位。
        if os.name != "nt":
            raise


def _enforce_private_file(path: Path) -> None:
    os.chmod(path, 0o600)
    if os.name != "nt" and stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise OSError("当前配置目录不支持 0600 私有权限；请改用用户本地配置目录或环境变量")
