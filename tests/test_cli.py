from __future__ import annotations

import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from zigo_aisales_config.cli import (
    EXIT_AUTH_ERROR,
    EXIT_CONFLICT,
    EXIT_VERIFICATION_FAILED,
    build_parser,
    execute,
    load_manifest,
    main,
)
from zigo_aisales_config.client import ApiError, ZigoAiSalesClient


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


def test_client_requires_https_except_for_local_acceptance() -> None:
    with pytest.raises(ValueError, match="must use HTTPS"):
        ZigoAiSalesClient(base_url="http://aisales.example", token="zigo_at_secret")
    with pytest.raises(ValueError, match="must not contain credentials"):
        ZigoAiSalesClient(base_url="https://user:password@aisales.example", token="zigo_at_secret")
    local = ZigoAiSalesClient(base_url="http://127.0.0.1:8000", token="zigo_at_secret")
    assert local.base_url == "http://127.0.0.1:8000"


def test_load_manifest_accepts_raw_or_wrapped_json(tmp_path: Path) -> None:
    manifest = {"resource": "direct_prompt", "target": {"scope": "tenant"}, "spec": {}}
    raw = tmp_path / "raw.json"
    raw.write_text(json.dumps(manifest), encoding="utf-8")
    wrapped = tmp_path / "wrapped.json"
    wrapped.write_text(json.dumps({"manifest": manifest}), encoding="utf-8")
    assert load_manifest(raw) == manifest
    assert load_manifest(wrapped) == manifest


def test_load_manifest_accepts_raw_or_wrapped_yaml(tmp_path: Path) -> None:
    manifest = {"resource": "direct_prompt", "target": {"scope": "tenant"}, "spec": {"enabled": False}}
    raw = tmp_path / "raw.yaml"
    raw.write_text("resource: direct_prompt\ntarget:\n  scope: tenant\nspec:\n  enabled: false\n", encoding="utf-8")
    wrapped = tmp_path / "wrapped.yml"
    wrapped.write_text(
        "manifest:\n  resource: direct_prompt\n  target:\n    scope: tenant\n  spec:\n    enabled: false\n",
        encoding="utf-8",
    )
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

    args = build_parser().parse_args(
        ["--base-url", "https://x", "run", str(manifest_path), "--idempotency-key", "test-run-1"]
    )
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    with pytest.raises(ValueError, match="explicit confirmation is required"):
        execute(args, FakeClient())


def test_token_is_environment_only(monkeypatch, capsys) -> None:
    parser = build_parser()
    assert parser.prog == "zigo-aisales"
    with pytest.raises(SystemExit):
        parser.parse_args(["--token", "zigo_at_forbidden", "capabilities"])

    monkeypatch.setenv("ZIGO_AISALES_AGENT_TOKEN", "zigo_at_environment")
    with patch("zigo_aisales_config.cli.ZigoAiSalesClient") as client_class:
        client_class.return_value.capabilities.return_value = {"ok": True}
        assert main(["--base-url", "https://x", "capabilities"]) == 0
    assert client_class.call_args.kwargs["token"] == "zigo_at_environment"
    assert "zigo_at_environment" not in capsys.readouterr().out


def test_base_url_uses_environment_or_explicit_non_sensitive_argument(monkeypatch) -> None:
    monkeypatch.setenv("ZIGO_AISALES_BASE_URL", "https://env.example")
    assert build_parser().parse_args(["capabilities"]).base_url == "https://env.example"
    assert (
        build_parser().parse_args(["--base-url", "https://explicit.example", "capabilities"]).base_url
        == "https://explicit.example"
    )
    with pytest.raises(SystemExit):
        build_parser().parse_args(["capabilities", "--yes"])


@pytest.mark.parametrize(
    "status, expected",
    [(401, EXIT_AUTH_ERROR), (403, EXIT_AUTH_ERROR), (409, EXIT_CONFLICT)],
)
def test_main_returns_actionable_api_exit_codes(status: int, expected: int, monkeypatch, capsys) -> None:
    monkeypatch.setenv("ZIGO_AISALES_AGENT_TOKEN", "zigo_at_environment")
    with patch("zigo_aisales_config.cli.ZigoAiSalesClient") as client_class:
        client_class.return_value.capabilities.side_effect = ApiError(status=status, detail="request failed")
        assert main(["--base-url", "https://x", "capabilities"]) == expected
    assert f'"status": {status}' in capsys.readouterr().err


def test_verify_mismatch_has_dedicated_exit_code(monkeypatch, capsys) -> None:
    monkeypatch.setenv("ZIGO_AISALES_AGENT_TOKEN", "zigo_at_environment")
    with patch("zigo_aisales_config.cli.ZigoAiSalesClient") as client_class:
        client_class.return_value.verify.return_value = {"change_id": "chg_1", "matches": False}
        assert main(["--base-url", "https://x", "verify", "chg_1"]) == EXIT_VERIFICATION_FAILED
    assert '"matches": false' in capsys.readouterr().out


def test_api_error_redacts_tokens_and_sensitive_inputs(monkeypatch, capsys) -> None:
    monkeypatch.setenv("ZIGO_AISALES_AGENT_TOKEN", "zigo_at_environment")
    detail = {"message": "bad zigo_at_leaked", "input": {"webhook_secret": "top-secret"}}
    with patch("zigo_aisales_config.cli.ZigoAiSalesClient") as client_class:
        client_class.return_value.capabilities.side_effect = ApiError(status=400, detail=detail)
        assert main(["--base-url", "https://x", "capabilities"]) == 1
    error = capsys.readouterr().err
    assert "zigo_at_leaked" not in error
    assert "top-secret" not in error
    assert "<redacted>" in error


def test_apply_and_rollback_require_exact_confirmation() -> None:
    class FakeClient:
        def apply(self, *_args, **_kwargs):
            raise AssertionError("invalid confirmation must fail before the API call")

        def rollback(self, *_args, **_kwargs):
            raise AssertionError("invalid confirmation must fail before the API call")

    apply_args = build_parser().parse_args(
        ["apply", "plan_1", "--confirm", "yes", "--idempotency-key", "task-1"]
    )
    with pytest.raises(ValueError, match="APPLY plan_1"):
        execute(apply_args, FakeClient())

    rollback_args = build_parser().parse_args(["rollback", "chg_1", "--confirm", "yes"])
    with pytest.raises(ValueError, match="ROLLBACK chg_1"):
        execute(rollback_args, FakeClient())
