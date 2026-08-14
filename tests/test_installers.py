from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_shell_installer_has_valid_syntax() -> None:
    subprocess.run(["bash", "-n", str(ROOT / "install.sh")], check=True)


def test_shell_installer_reports_missing_python_as_json(tmp_path: Path) -> None:
    bash = shutil.which("bash")
    assert bash
    result = subprocess.run(
        [bash, str(ROOT / "install.sh"), "--token", "zigo_at_not_used"],
        env={"PATH": str(tmp_path)},
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 1
    assert '"stage":"environment"' in result.stdout
    assert "zigo_at_not_used" not in result.stdout
    assert "zigo_at_not_used" not in result.stderr


def test_installers_use_latest_release_absolute_cli_and_readonly_acceptance() -> None:
    shell = (ROOT / "install.sh").read_text(encoding="utf-8")
    powershell = (ROOT / "install.ps1").read_text(encoding="utf-8")

    for content in (shell, powershell):
        assert "releases/latest" in content
        assert "configure" in content and "--token" in content
        assert "capabilities" in content
        assert "accounts" in content
        assert "cli_path" in content
        assert "skill-update" in content
        assert "SHA256" not in content
        assert "apply" not in content
        assert "verify" not in content

    assert "site.getuserbase()" in shell
    assert "python -m site --user-base" not in shell
    assert "-m site --user-base" in powershell


def test_installer_files_are_executable_on_posix() -> None:
    if os.name != "nt":
        assert os.access(ROOT / "install.sh", os.X_OK)
