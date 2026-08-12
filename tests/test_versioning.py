from __future__ import annotations

import json
import tomllib
from pathlib import Path

from zigo_aisales_config import __version__
from zigo_aisales_config import client as client_module
from zigo_aisales_config.client import ZigoAiSalesClient


ROOT = Path(__file__).resolve().parents[1]


class _Response:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self) -> bytes:
        return b"{}"


def test_package_metadata_and_skill_share_release_version() -> None:
    project = tomllib.loads(ROOT.joinpath("pyproject.toml").read_text(encoding="utf-8"))["project"]
    skill = ROOT.joinpath("skill/zigo-aisales-config/SKILL.md").read_text(encoding="utf-8")
    skill_version = ROOT.joinpath("skill/zigo-aisales-config/VERSION").read_text(encoding="utf-8").strip()
    skill_metadata = json.loads(next(line.removeprefix("metadata: ") for line in skill.splitlines() if line.startswith("metadata: ")))

    assert __version__ == "0.2.0"
    assert skill_version == __version__
    assert skill_metadata["version"] == __version__
    assert "version" not in project
    assert "version" in project["dynamic"]


def test_http_user_agent_uses_package_version(monkeypatch) -> None:
    seen = {}

    def fake_urlopen(request, timeout):
        del timeout
        seen["user_agent"] = request.get_header("User-agent")
        return _Response()

    monkeypatch.setattr(client_module, "urlopen", fake_urlopen)
    client = ZigoAiSalesClient(base_url="https://example.test", token="zigo_at_test")

    client.capabilities()

    assert seen["user_agent"] == f"zigo-aisales/{__version__}"
