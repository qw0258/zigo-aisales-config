from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from zigo_aisales_config.cli import build_parser, execute, load_manifest
from zigo_aisales_config.client import ZigoAiSalesClient


class _Response:
    status = 200

    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode()


def test_client_sends_bearer_token_without_putting_it_in_url() -> None:
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["authorization"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        return _Response({"ok": True})

    client = ZigoAiSalesClient(base_url="https://aisales.example/", token="zigo_at_secret", timeout_seconds=12)
    with patch("zigo_aisales_config.client.urlopen", fake_urlopen):
        assert client.capabilities() == {"ok": True}
    assert captured["url"] == "https://aisales.example/tenant/api/agent/v1/capabilities"
    assert "zigo_at_secret" not in captured["url"]
    assert captured["authorization"] == "Bearer zigo_at_secret"
    assert captured["timeout"] == 12


def test_load_manifest_accepts_raw_or_wrapped_json(tmp_path: Path) -> None:
    manifest = {"resource": "direct_prompt", "target": {"scope": "tenant"}, "spec": {}}
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps(manifest), encoding="utf-8")
    wrapped = tmp_path / "wrapped.json"
    wrapped.write_text(json.dumps({"manifest": manifest}), encoding="utf-8")
    assert load_manifest(raw) == manifest
    assert load_manifest(wrapped) == manifest


def test_run_requires_exact_confirmation_in_non_interactive_host(tmp_path: Path, monkeypatch) -> None:
    manifest_path = tmp_path / "change.json"
    manifest_path.write_text(
        json.dumps({"resource": "direct_prompt", "target": {"scope": "tenant"}, "spec": {}}),
        encoding="utf-8",
    )

    class FakeClient:
        def preview(self, manifest):
            return {"resource": manifest["resource"]}

        def plan(self, _manifest):
            return {"id": "plan_123"}

    args = build_parser().parse_args(["--base-url", "https://x", "--token", "zigo_at_x", "run", str(manifest_path)])
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    with pytest.raises(ValueError, match="explicit confirmation is required"):
        execute(args, FakeClient())
