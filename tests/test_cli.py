from __future__ import annotations

import io
import json
import os
import stat
import tempfile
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


@pytest.fixture
def private_config_root() -> Path:
    parent = "/tmp" if os.name != "nt" else None
    with tempfile.TemporaryDirectory(prefix="zigo-credentials-test-", dir=parent) as temporary_directory:
        yield Path(temporary_directory)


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


def test_configure_saves_stdin_token_privately_without_echo(monkeypatch, private_config_root: Path, capsys) -> None:
    token = "zigo_at_chat_secret"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(private_config_root))
    monkeypatch.delenv("ZIGO_AISALES_BASE_URL", raising=False)
    monkeypatch.delenv("ZIGO_AISALES_AGENT_TOKEN", raising=False)
    monkeypatch.setattr("sys.stdin", io.StringIO(f"{token}\n"))

    assert main(["--base-url", "https://aisales.example/", "configure", "--token-stdin"]) == 0

    output = capsys.readouterr().out
    assert token not in output
    assert "zigo_at_***" in output
    assert "zigo-aisales capabilities" in output
    assert "zigo-aisales accounts" in output
    credentials_file = private_config_root / "zigo-aisales" / "credentials.json"
    assert json.loads(credentials_file.read_text(encoding="utf-8")) == {
        "agent_token": token,
        "base_url": "https://aisales.example",
    }
    if os.name != "nt":
        assert stat.S_IMODE(credentials_file.stat().st_mode) == 0o600
        assert stat.S_IMODE(credentials_file.parent.stat().st_mode) == 0o700


def test_configure_saves_argument_token_without_echo(monkeypatch, private_config_root: Path, capsys) -> None:
    token = "zigo_at_one_click_secret"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(private_config_root))

    assert main(["--base-url", "https://aisales.example/", "configure", "--token", token]) == 0

    captured = capsys.readouterr()
    assert token not in captured.out
    assert token not in captured.err
    assert json.loads(
        (private_config_root / "zigo-aisales" / "credentials.json").read_text(encoding="utf-8")
    ) == {"agent_token": token, "base_url": "https://aisales.example"}


def test_configure_rejects_invalid_argument_token_without_echo(
    monkeypatch, private_config_root: Path, capsys
) -> None:
    token = "invalid_one_click_secret"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(private_config_root))

    assert main(["--base-url", "https://aisales.example", "configure", "--token", token]) == 2

    captured = capsys.readouterr()
    assert token not in captured.out
    assert token not in captured.err
    assert not (private_config_root / "zigo-aisales" / "credentials.json").exists()


def test_configure_token_sources_are_mutually_exclusive() -> None:
    with pytest.raises(SystemExit):
        build_parser().parse_args(
            ["--base-url", "https://aisales.example", "configure", "--token", "zigo_at_x", "--token-stdin"]
        )


def test_configure_uses_hidden_prompt_for_manual_input(
    monkeypatch, private_config_root: Path, capsys
) -> None:
    token = "zigo_at_manual_secret"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(private_config_root))
    monkeypatch.delenv("ZIGO_AISALES_AGENT_TOKEN", raising=False)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    with patch("zigo_aisales_config.cli.getpass.getpass", return_value=token) as prompt:
        assert main(["--base-url", "https://aisales.example", "configure"]) == 0

    prompt.assert_called_once()
    assert token not in capsys.readouterr().out
    saved = json.loads(
        (private_config_root / "zigo-aisales" / "credentials.json").read_text(encoding="utf-8")
    )
    assert saved["agent_token"] == token


def test_commands_load_saved_credentials_and_environment_takes_priority(
    monkeypatch, private_config_root: Path, capsys
) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(private_config_root))
    monkeypatch.delenv("ZIGO_AISALES_BASE_URL", raising=False)
    monkeypatch.delenv("ZIGO_AISALES_AGENT_TOKEN", raising=False)
    monkeypatch.setattr("sys.stdin", io.StringIO("zigo_at_saved\n"))
    assert main(["--base-url", "https://saved.example", "configure", "--token-stdin"]) == 0
    capsys.readouterr()

    with patch("zigo_aisales_config.cli.ZigoAiSalesClient") as client_class:
        client_class.return_value.capabilities.return_value = {"ok": True}
        assert main(["capabilities"]) == 0
    assert client_class.call_args.kwargs["base_url"] == "https://saved.example"
    assert client_class.call_args.kwargs["token"] == "zigo_at_saved"

    monkeypatch.setenv("ZIGO_AISALES_BASE_URL", "https://environment.example")
    monkeypatch.setenv("ZIGO_AISALES_AGENT_TOKEN", "zigo_at_environment")
    with patch("zigo_aisales_config.cli.ZigoAiSalesClient") as client_class:
        client_class.return_value.accounts.return_value = {"items": []}
        assert main(["accounts"]) == 0
    assert client_class.call_args.kwargs["base_url"] == "https://environment.example"
    assert client_class.call_args.kwargs["token"] == "zigo_at_environment"


def test_configure_refuses_echoing_tty_for_token_stdin(monkeypatch, tmp_path: Path, capsys) -> None:
    class InteractiveInput(io.StringIO):
        def isatty(self) -> bool:
            return True

    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr("sys.stdin", InteractiveInput("zigo_at_must_not_echo\n"))
    assert main(["--base-url", "https://aisales.example", "configure", "--token-stdin"]) == 2
    error = capsys.readouterr().err
    assert "移除 --token-stdin" in error
    assert "zigo_at_must_not_echo" not in error
    assert not (tmp_path / "zigo-aisales" / "credentials.json").exists()


def test_skill_update_does_not_require_api_credentials(capsys) -> None:
    payload = {"package_version": "0.2.0", "results": [], "restart_required": False}
    with patch("zigo_aisales_config.cli.update_command_payload", return_value=payload) as update:
        assert main(["skill-update", "--host", "codex", "--update-timeout", "1.5"]) == 0

    update.assert_called_once_with(host="codex", timeout=1.5)
    assert json.loads(capsys.readouterr().out) == payload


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
