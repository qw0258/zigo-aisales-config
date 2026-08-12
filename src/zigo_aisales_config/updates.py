from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import stat
import tempfile
import uuid
import zipfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Callable, Sequence
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from zigo_aisales_config import __version__


SKILL_NAME = "zigo-aisales-config"
LATEST_RELEASE_API = "https://api.github.com/repos/qw0258/zigo-aisales-config/releases/latest"
_RELEASE_DOWNLOAD_PREFIX = "https://github.com/qw0258/zigo-aisales-config/releases/download/"
_HOST_DIRS = {
    "codex": ".codex",
    "openclaw": ".openclaw",
    "codebuddy": ".codebuddy",
}
_STABLE_VERSION_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
_LOCAL_VERSION_RE = re.compile(
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:\.dev(0|[1-9][0-9]*))?$"
)
_CHECKSUM_RE = re.compile(r"^([0-9a-fA-F]{64})\s+\*?(.+?)\s*$")
_MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
_MAX_ARCHIVE_FILES = 256
_MAX_UNCOMPRESSED_BYTES = 20 * 1024 * 1024

Download = Callable[[str, float], bytes]


class UpdateError(RuntimeError):
    pass


@dataclass(frozen=True)
class UpdateResult:
    host: str
    target: str
    status: str
    current_version: str = ""
    available_version: str = ""
    backup_path: str = ""
    detail: str = ""
    restart_required: bool = False

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True)
class _Release:
    version: str
    checksums_url: str
    archive_url: str
    archive_name: str


def parse_stable_version(version: str) -> tuple[int, int, int]:
    match = _STABLE_VERSION_RE.fullmatch(str(version or ""))
    if not match:
        raise UpdateError(f"invalid stable version: {version!r}")
    return tuple(int(part) for part in match.groups())


def is_newer_stable_version(candidate: str, current: str) -> bool:
    candidate_parts = parse_stable_version(candidate)
    current_match = _LOCAL_VERSION_RE.fullmatch(str(current or ""))
    if not current_match:
        raise UpdateError(f"invalid installed version: {current!r}")
    current_parts = tuple(int(part) for part in current_match.groups()[:3])
    current_is_development = current_match.group(4) is not None
    return candidate_parts > current_parts or (
        candidate_parts == current_parts and current_is_development
    )


def package_supports_skill_version(candidate: str, package_version: str) -> bool:
    candidate_parts = parse_stable_version(candidate)
    package_match = _LOCAL_VERSION_RE.fullmatch(str(package_version or ""))
    if not package_match:
        raise UpdateError(f"invalid package version: {package_version!r}")
    package_parts = tuple(int(part) for part in package_match.groups()[:3])
    return candidate_parts <= package_parts


def update_installed_skills(
    *,
    host: str = "auto",
    home: Path | None = None,
    timeout: float = 3.0,
    download: Download | None = None,
) -> list[UpdateResult]:
    home_path = Path(home) if home is not None else Path.home()
    targets = _resolve_targets(host, home_path)
    if not targets:
        return []

    valid_targets: list[tuple[str, Path, str]] = []
    results: list[UpdateResult] = []
    for host_name, target in targets:
        if not target.is_dir():
            results.append(
                UpdateResult(
                    host=host_name,
                    target=str(target),
                    status="not_installed",
                    detail="installed Skill directory was not found",
                )
            )
            continue
        try:
            current_version = _read_installed_version(target)
            is_newer_stable_version("0.0.0", current_version)
        except UpdateError as exc:
            results.append(
                UpdateResult(
                    host=host_name,
                    target=str(target),
                    status="kept_current",
                    detail=str(exc),
                )
            )
            continue
        valid_targets.append((host_name, target, current_version))

    if not valid_targets:
        return _sort_results(results)

    downloader = download or _download_bytes
    try:
        release = _fetch_latest_release(downloader, timeout)
    except (OSError, UpdateError) as exc:
        results.extend(
            UpdateResult(
                host=host_name,
                target=str(target),
                status="kept_current",
                current_version=current_version,
                detail=f"update check failed; current Skill kept: {exc}",
            )
            for host_name, target, current_version in valid_targets
        )
        return _sort_results(results)

    if not package_supports_skill_version(release.version, __version__):
        results.extend(
            UpdateResult(
                host=host_name,
                target=str(target),
                status="kept_current",
                current_version=current_version,
                available_version=release.version,
                detail=(
                    f"Skill {release.version} requires CLI {release.version} or newer; "
                    f"upgrade the CLI first (installed: {__version__})"
                ),
            )
            for host_name, target, current_version in valid_targets
        )
        return _sort_results(results)

    pending: list[tuple[str, Path, str]] = []
    for host_name, target, current_version in valid_targets:
        if is_newer_stable_version(release.version, current_version):
            pending.append((host_name, target, current_version))
        else:
            results.append(
                UpdateResult(
                    host=host_name,
                    target=str(target),
                    status="up_to_date",
                    current_version=current_version,
                    available_version=release.version,
                )
            )
    if not pending:
        return _sort_results(results)

    try:
        checksums = downloader(release.checksums_url, timeout)
        expected_sha256 = _checksum_for(checksums, release.archive_name)
        archive = downloader(release.archive_url, timeout)
        actual_sha256 = hashlib.sha256(archive).hexdigest()
        if actual_sha256 != expected_sha256:
            raise UpdateError(
                f"Skill archive SHA256 mismatch: expected {expected_sha256}, got {actual_sha256}"
            )
    except (OSError, UpdateError) as exc:
        results.extend(
            UpdateResult(
                host=host_name,
                target=str(target),
                status="kept_current",
                current_version=current_version,
                available_version=release.version,
                detail=f"update download failed; current Skill kept: {exc}",
            )
            for host_name, target, current_version in pending
        )
        return _sort_results(results)

    for host_name, target, current_version in pending:
        try:
            backup = _install_archive(archive, release.version, target)
            results.append(
                UpdateResult(
                    host=host_name,
                    target=str(target),
                    status="updated",
                    current_version=current_version,
                    available_version=release.version,
                    backup_path=str(backup) if backup else "",
                    detail="updated Skill will be loaded by the next session",
                    restart_required=True,
                )
            )
        except (OSError, UpdateError, zipfile.BadZipFile) as exc:
            results.append(
                UpdateResult(
                    host=host_name,
                    target=str(target),
                    status="kept_current",
                    current_version=current_version,
                    available_version=release.version,
                    detail=f"update install failed; current Skill kept: {exc}",
                )
            )
    return _sort_results(results)


def update_command_payload(
    *,
    host: str = "auto",
    home: Path | None = None,
    timeout: float = 3.0,
    download: Download | None = None,
) -> dict[str, object]:
    results = update_installed_skills(
        host=host,
        home=home,
        timeout=timeout,
        download=download,
    )
    return {
        "package_version": __version__,
        "results": [result.to_dict() for result in results],
        "restart_required": any(result.restart_required for result in results),
        "session_note": (
            "已加载的 Skill 不会在当前会话热替换；更新成功后从下次新会话生效。"
            if any(result.restart_required for result in results)
            else ""
        ),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="zigo-aisales skill-update")
    parser.add_argument("--host", choices=["auto", *_HOST_DIRS], default="auto")
    parser.add_argument("--timeout", type=float, default=3.0)
    args = parser.parse_args(argv)
    print(json.dumps(update_command_payload(host=args.host, timeout=args.timeout), ensure_ascii=False))
    return 0


def _resolve_targets(host: str, home: Path) -> list[tuple[str, Path]]:
    normalized = str(host or "").lower()
    if normalized != "auto" and normalized not in _HOST_DIRS:
        raise ValueError(f"unsupported host: {host}")
    names = list(_HOST_DIRS) if normalized == "auto" else [normalized]
    targets = [
        (name, home / _HOST_DIRS[name] / "skills" / SKILL_NAME)
        for name in names
    ]
    if normalized == "auto":
        targets = [(name, target) for name, target in targets if target.is_dir()]
    return targets


def _read_installed_version(target: Path) -> str:
    version_path = target / "VERSION"
    try:
        version = version_path.read_text(encoding="utf-8").strip()
    except OSError as exc:
        raise UpdateError(f"cannot read installed Skill VERSION: {exc}") from exc
    if not version:
        raise UpdateError("installed Skill VERSION is empty")
    return version


def _fetch_latest_release(download: Download, timeout: float) -> _Release:
    try:
        payload = json.loads(download(LATEST_RELEASE_API, timeout).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UpdateError("latest Release metadata is not valid JSON") from exc
    if not isinstance(payload, dict):
        raise UpdateError("latest Release metadata must be an object")
    tag = payload.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise UpdateError("latest Release tag must use vX.Y.Z")
    version = tag[1:]
    parse_stable_version(version)
    archive_name = f"{SKILL_NAME}-skill-v{version}.zip"
    checksums_url = _unique_asset_url(payload, "SHA256SUMS.txt", version)
    archive_url = _unique_asset_url(payload, archive_name, version)
    return _Release(version, checksums_url, archive_url, archive_name)


def _unique_asset_url(payload: dict[str, object], name: str, version: str) -> str:
    assets = payload.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("latest Release assets must be a list")
    matches = [asset for asset in assets if isinstance(asset, dict) and asset.get("name") == name]
    if len(matches) != 1:
        raise UpdateError(f"latest Release must contain exactly one {name}")
    url = matches[0].get("browser_download_url")
    expected_prefix = f"{_RELEASE_DOWNLOAD_PREFIX}v{version}/"
    if not isinstance(url, str) or not url.startswith(expected_prefix):
        raise UpdateError(f"unexpected download URL for {name}")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "github.com":
        raise UpdateError(f"download URL for {name} must use GitHub HTTPS")
    return url


def _checksum_for(payload: bytes, filename: str) -> str:
    try:
        lines = payload.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise UpdateError("SHA256SUMS.txt is not UTF-8") from exc
    matches: list[str] = []
    for line in lines:
        match = _CHECKSUM_RE.fullmatch(line)
        if match and match.group(2) == filename:
            matches.append(match.group(1).lower())
    if len(matches) != 1:
        raise UpdateError(f"SHA256SUMS.txt must contain exactly one checksum for {filename}")
    return matches[0]


def _install_archive(archive: bytes, version: str, target: Path) -> Path | None:
    target_parent = target.parent
    target_parent.mkdir(parents=True, exist_ok=True)
    staging_root = Path(tempfile.mkdtemp(prefix=f".{SKILL_NAME}-update-", dir=target_parent))
    try:
        try:
            staged_skill = _safe_extract_skill(archive, staging_root)
        except (
            zipfile.BadZipFile,
            zipfile.LargeZipFile,
            RuntimeError,
            NotImplementedError,
            EOFError,
        ) as exc:
            raise UpdateError(f"cannot extract Skill archive: {exc}") from exc
        staged_version = _read_installed_version(staged_skill)
        if staged_version != version:
            raise UpdateError(
                f"Skill VERSION {staged_version!r} does not match Release version {version!r}"
            )
        if not staged_skill.joinpath("SKILL.md").is_file():
            raise UpdateError("Skill archive does not contain SKILL.md")
        return _atomic_replace(staged_skill, target)
    finally:
        shutil.rmtree(staging_root, ignore_errors=True)


def _safe_extract_skill(archive: bytes, staging_root: Path) -> Path:
    total_size = 0
    seen: set[str] = set()
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        members = source.infolist()
        if len(members) > _MAX_ARCHIVE_FILES:
            raise UpdateError("Skill archive contains too many files")
        for member in members:
            name = member.filename
            if "\\" in name:
                raise UpdateError(f"unsafe ZIP path: {name}")
            path = PurePosixPath(name)
            if path.is_absolute() or ".." in path.parts or not path.parts:
                raise UpdateError(f"unsafe ZIP path: {name}")
            if path.parts[0] != SKILL_NAME:
                raise UpdateError(f"unexpected ZIP root: {name}")
            normalized = path.as_posix().rstrip("/")
            if normalized in seen:
                raise UpdateError(f"duplicate ZIP path: {name}")
            seen.add(normalized)
            mode = member.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise UpdateError(f"symbolic links are not allowed in Skill archive: {name}")
            total_size += member.file_size
            if total_size > _MAX_UNCOMPRESSED_BYTES:
                raise UpdateError("Skill archive is too large after extraction")
            destination = staging_root.joinpath(*path.parts)
            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
                continue
            destination.parent.mkdir(parents=True, exist_ok=True)
            with source.open(member) as input_file, destination.open("xb") as output_file:
                shutil.copyfileobj(input_file, output_file)
    return staging_root / SKILL_NAME


def _atomic_replace(staged_skill: Path, target: Path) -> Path | None:
    backup: Path | None = None
    if target.exists():
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        backup = target.with_name(f"{target.name}.backup-{timestamp}-{uuid.uuid4().hex[:8]}")
        os.replace(target, backup)
    try:
        os.replace(staged_skill, target)
    except OSError as exc:
        if backup is not None:
            try:
                os.replace(backup, target)
            except OSError as restore_exc:
                raise UpdateError(
                    f"Skill replacement failed and automatic restore failed; backup remains at {backup}: "
                    f"{restore_exc}"
                ) from exc
            raise UpdateError(f"Skill replacement failed; existing Skill restored: {exc}") from exc
        raise UpdateError(f"Skill replacement failed before installation: {exc}") from exc
    return backup


def _download_bytes(url: str, timeout: float) -> bytes:
    request = Request(
        url,
        headers={
            "Accept": "application/vnd.github+json" if url == LATEST_RELEASE_API else "application/octet-stream",
            "User-Agent": f"zigo-aisales/{__version__}",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        payload = response.read(_MAX_DOWNLOAD_BYTES + 1)
    if len(payload) > _MAX_DOWNLOAD_BYTES:
        raise UpdateError("update download exceeds size limit")
    return payload


def _sort_results(results: list[UpdateResult]) -> list[UpdateResult]:
    order = {name: index for index, name in enumerate(_HOST_DIRS)}
    return sorted(results, key=lambda result: order[result.host])


if __name__ == "__main__":
    raise SystemExit(main())
