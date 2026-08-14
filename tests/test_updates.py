from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from pathlib import Path

import pytest

from zigo_aisales_config import updates
from zigo_aisales_config import cli


def _skill_zip(version: str, *, extra: dict[str, bytes] | None = None) -> bytes:
    payload = io.BytesIO()
    files = {
        "zigo-aisales-config/SKILL.md": b"# updated skill\n",
        "zigo-aisales-config/VERSION": f"{version}\n".encode(),
    }
    files.update(extra or {})
    with zipfile.ZipFile(payload, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return payload.getvalue()


def _release_downloads(version: str, archive: bytes) -> dict[str, bytes]:
    filename = f"zigo-aisales-config-skill-v{version}.zip"
    asset_base = (
        "https://github.com/qw0258/zigo-aisales-config/"
        f"releases/download/v{version}"
    )
    checksum = hashlib.sha256(archive).hexdigest()
    release = {
        "tag_name": f"v{version}",
        "assets": [
            {"name": "SHA256SUMS.txt", "browser_download_url": f"{asset_base}/SHA256SUMS.txt"},
            {"name": filename, "browser_download_url": f"{asset_base}/{filename}"},
        ],
    }
    return {
        updates.LATEST_RELEASE_API: json.dumps(release).encode(),
        f"{asset_base}/SHA256SUMS.txt": f"{checksum}  {filename}\n".encode(),
        f"{asset_base}/{filename}": archive,
    }


def _downloader(payloads: dict[str, bytes], calls: list[str] | None = None):
    def download(url: str, timeout: float) -> bytes:
        del timeout
        if calls is not None:
            calls.append(url)
        return payloads[url]

    return download


def _installed_skill(home: Path, host: str, version: str) -> Path:
    target = home / f".{host}" / "skills" / "zigo-aisales-config"
    target.mkdir(parents=True)
    (target / "SKILL.md").write_text("# existing skill\n", encoding="utf-8")
    (target / "VERSION").write_text(f"{version}\n", encoding="utf-8")
    return target


def test_development_version_is_not_downgraded_to_latest_older_release(tmp_path: Path) -> None:
    target = _installed_skill(tmp_path, "codex", "0.2.0.dev0")
    calls: list[str] = []
    payloads = _release_downloads("0.1.0", _skill_zip("0.1.0"))

    results = updates.update_installed_skills(
        host="codex",
        home=tmp_path,
        download=_downloader(payloads, calls),
    )

    assert results[0].status == "up_to_date"
    assert target.joinpath("VERSION").read_text(encoding="utf-8").strip() == "0.2.0.dev0"
    assert calls == [updates.LATEST_RELEASE_API]


def test_newer_skill_waits_until_cli_is_upgraded(tmp_path: Path, monkeypatch) -> None:
    target = _installed_skill(tmp_path, "codex", "0.2.0")
    calls: list[str] = []
    payloads = _release_downloads("0.3.0", _skill_zip("0.3.0"))
    monkeypatch.setattr(updates, "__version__", "0.2.0")

    results = updates.update_installed_skills(
        host="codex",
        home=tmp_path,
        download=_downloader(payloads, calls),
    )

    assert results[0].status == "kept_current"
    assert "upgrade the CLI first" in results[0].detail
    assert target.joinpath("VERSION").read_text(encoding="utf-8").strip() == "0.2.0"
    assert calls == [updates.LATEST_RELEASE_API]


def test_checksum_failure_keeps_existing_skill(tmp_path: Path) -> None:
    target = _installed_skill(tmp_path, "openclaw", "0.1.0")
    archive = _skill_zip("0.2.0")
    payloads = _release_downloads("0.2.0", archive)
    archive_url = next(url for url in payloads if url.endswith(".zip"))
    payloads[archive_url] = archive + b"tampered"

    results = updates.update_installed_skills(
        host="openclaw",
        home=tmp_path,
        download=_downloader(payloads),
    )

    assert results[0].status == "kept_current"
    assert "SHA256" in results[0].detail
    assert target.joinpath("SKILL.md").read_text(encoding="utf-8") == "# existing skill\n"
    assert not list(target.parent.glob("zigo-aisales-config.backup-*"))


def test_zip_path_traversal_is_rejected_before_replacement(tmp_path: Path) -> None:
    target = _installed_skill(tmp_path, "codebuddy", "0.1.0")
    archive = _skill_zip("0.2.0", extra={"../escaped.txt": b"bad"})

    results = updates.update_installed_skills(
        host="codebuddy",
        home=tmp_path,
        download=_downloader(_release_downloads("0.2.0", archive)),
    )

    assert results[0].status == "kept_current"
    assert "unsafe ZIP path" in results[0].detail
    assert target.joinpath("SKILL.md").read_text(encoding="utf-8") == "# existing skill\n"
    assert not tmp_path.joinpath("escaped.txt").exists()


def test_unsupported_zip_compression_is_non_fatal(tmp_path: Path) -> None:
    target = _installed_skill(tmp_path, "codex", "0.1.0")
    archive = bytearray(_skill_zip("0.2.0"))
    local_header = archive.index(b"PK\x03\x04")
    central_header = archive.index(b"PK\x01\x02")
    archive[local_header + 8 : local_header + 10] = (99).to_bytes(2, "little")
    archive[central_header + 10 : central_header + 12] = (99).to_bytes(2, "little")
    damaged = bytes(archive)

    results = updates.update_installed_skills(
        host="codex",
        home=tmp_path,
        download=_downloader(_release_downloads("0.2.0", damaged)),
    )

    assert results[0].status == "kept_current"
    assert "archive" in results[0].detail
    assert target.joinpath("SKILL.md").read_text(encoding="utf-8") == "# existing skill\n"


def test_successful_update_atomically_replaces_skill_and_keeps_backup(tmp_path: Path) -> None:
    target = _installed_skill(tmp_path, "codex", "0.1.0")
    archive = _skill_zip("0.2.0")

    results = updates.update_installed_skills(
        host="codex",
        home=tmp_path,
        download=_downloader(_release_downloads("0.2.0", archive)),
    )

    result = results[0]
    assert result.status == "updated"
    assert result.current_version == "0.1.0"
    assert result.available_version == "0.2.0"
    assert result.restart_required is True
    assert target.joinpath("SKILL.md").read_text(encoding="utf-8") == "# updated skill\n"
    backup = Path(result.backup_path)
    assert backup.joinpath("SKILL.md").read_text(encoding="utf-8") == "# existing skill\n"


def test_auto_installs_skill_when_supported_host_root_exists(tmp_path: Path) -> None:
    tmp_path.joinpath(".codex").mkdir()
    archive = _skill_zip("0.2.0")

    results = updates.update_installed_skills(
        host="auto",
        home=tmp_path,
        download=_downloader(_release_downloads("0.2.0", archive)),
    )

    assert len(results) == 1
    assert results[0].host == "codex"
    assert results[0].status == "installed"
    assert results[0].current_version == "0.0.0"
    assert results[0].backup_path == ""
    assert tmp_path.joinpath(".codex/skills/zigo-aisales-config/SKILL.md").is_file()


def test_atomic_replace_failure_restores_existing_target(tmp_path: Path, monkeypatch) -> None:
    target = _installed_skill(tmp_path, "codex", "0.1.0")
    staged = tmp_path / ".staged-skill"
    staged.mkdir()
    staged.joinpath("SKILL.md").write_text("# replacement\n", encoding="utf-8")
    real_replace = os.replace
    calls = 0

    def fail_second_replace(source: Path, destination: Path) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("simulated replacement failure")
        real_replace(source, destination)

    monkeypatch.setattr(updates.os, "replace", fail_second_replace)

    with pytest.raises(updates.UpdateError, match="restored"):
        updates._atomic_replace(staged, target)

    assert target.joinpath("SKILL.md").read_text(encoding="utf-8") == "# existing skill\n"
    assert staged.joinpath("SKILL.md").read_text(encoding="utf-8") == "# replacement\n"


def test_remote_failure_is_non_fatal_and_keeps_all_existing_hosts(tmp_path: Path) -> None:
    codex = _installed_skill(tmp_path, "codex", "0.1.0")
    openclaw = _installed_skill(tmp_path, "openclaw", "0.1.0")

    def unavailable(url: str, timeout: float) -> bytes:
        del url, timeout
        raise OSError("offline")

    results = updates.update_installed_skills(host="auto", home=tmp_path, download=unavailable)

    assert [result.host for result in results] == ["codex", "openclaw"]
    assert {result.status for result in results} == {"kept_current"}
    assert codex.joinpath("SKILL.md").exists()
    assert openclaw.joinpath("SKILL.md").exists()


@pytest.mark.parametrize("version", ["1", "v1.2.3", "1.2", "1.2.3rc1", "01.2.3"])
def test_remote_version_requires_strict_semver(version: str) -> None:
    with pytest.raises(updates.UpdateError, match="version"):
        updates.parse_stable_version(version)


def test_skill_update_is_connected_to_cli_without_loading_credentials(monkeypatch, capsys) -> None:
    monkeypatch.setattr(
        cli,
        "update_command_payload",
        lambda **kwargs: {"host": kwargs["host"], "timeout": kwargs["timeout"]},
    )

    assert cli.main(["skill-update", "--host", "codebuddy", "--update-timeout", "1.5"]) == 0

    assert json.loads(capsys.readouterr().out) == {"host": "codebuddy", "timeout": 1.5}
