from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Sequence

import yaml

from zigo_aisales_config.client import ApiError, ZigoAiSalesClient
from zigo_aisales_config.credentials import load_credentials, save_credentials
from zigo_aisales_config.updates import update_command_payload


EXIT_API_ERROR = 1
EXIT_INPUT_ERROR = 2
EXIT_AUTH_ERROR = 3
EXIT_CONFLICT = 4
EXIT_VERIFICATION_FAILED = 5
SENSITIVE_ERROR_KEY_PARTS = ("api_key", "authorization", "password", "secret", "token", "webhook_url")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zigo-aisales", description="Zigo AI销冠配置管家")
    parser.add_argument("--base-url", default=os.getenv("ZIGO_AISALES_BASE_URL", ""))
    parser.add_argument("--timeout", type=float, default=30.0)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("capabilities")
    subparsers.add_parser("accounts")
    configure_parser = subparsers.add_parser("configure")
    token_source = configure_parser.add_mutually_exclusive_group()
    token_source.add_argument("--token-stdin", action="store_true")
    token_source.add_argument("--token", default="")
    update_parser = subparsers.add_parser("skill-update")
    update_parser.add_argument("--host", choices=["auto", "codex", "openclaw", "codebuddy"], default="auto")
    update_parser.add_argument("--update-timeout", type=float, default=3.0)

    get_parser = subparsers.add_parser("get")
    get_parser.add_argument("resource")
    get_parser.add_argument("--scope", choices=["tenant", "account"], default="tenant")
    get_parser.add_argument("--account-id", type=int, default=0)
    get_parser.add_argument("--channel-type", choices=["wecom", "gewe"], default="")
    get_parser.add_argument("--template-key", default="")

    for command in ("preview", "plan"):
        command_parser = subparsers.add_parser(command)
        command_parser.add_argument("manifest", type=Path)

    show_plan = subparsers.add_parser("show-plan")
    show_plan.add_argument("plan_id")

    apply_parser = subparsers.add_parser("apply")
    apply_parser.add_argument("plan_id")
    apply_parser.add_argument("--confirm", required=True)
    apply_parser.add_argument("--idempotency-key", required=True)

    verify_parser = subparsers.add_parser("verify")
    verify_parser.add_argument("change_id")

    rollback_parser = subparsers.add_parser("rollback")
    rollback_parser.add_argument("change_id")
    rollback_parser.add_argument("--confirm", required=True)
    rollback_parser.add_argument("--reason", default="")

    subparsers.add_parser("media-list")
    upload_parser = subparsers.add_parser("media-upload")
    upload_parser.add_argument("file", type=Path)
    upload_parser.add_argument("--confirm", required=True)

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("manifest", type=Path)
    run_parser.add_argument("--confirm", default="")
    run_parser.add_argument("--idempotency-key", required=True)
    return parser


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"cannot read manifest {path}: {exc}") from exc
    try:
        if Path(path).suffix.lower() == ".json":
            payload = json.loads(text)
        else:
            payload = yaml.safe_load(text)
    except (json.JSONDecodeError, yaml.YAMLError) as exc:
        raise ValueError(f"cannot parse manifest {path}: invalid JSON or YAML") from exc
    if isinstance(payload, dict) and isinstance(payload.get("manifest"), dict):
        payload = payload["manifest"]
    if not isinstance(payload, dict):
        raise ValueError("manifest file must contain a JSON or YAML object")
    return payload


def emit(payload: Any, *, stream: Any | None = None) -> None:
    stream = stream or sys.stdout
    json.dump(payload, stream, ensure_ascii=False, indent=2, sort_keys=True)
    stream.write("\n")


def execute(args: argparse.Namespace, client: ZigoAiSalesClient) -> dict[str, Any]:
    if args.command == "capabilities":
        return client.capabilities()
    if args.command == "accounts":
        return client.accounts()
    if args.command == "get":
        return client.get_config(
            args.resource,
            scope=args.scope,
            account_id=args.account_id,
            channel_type=args.channel_type,
            template_key=args.template_key,
        )
    if args.command == "preview":
        return client.preview(load_manifest(args.manifest))
    if args.command == "plan":
        return client.plan(load_manifest(args.manifest))
    if args.command == "show-plan":
        return client.get_plan(args.plan_id)
    if args.command == "apply":
        required = f"APPLY {args.plan_id}"
        if args.confirm != required:
            raise ValueError(f"confirmation must equal: {required}")
        return client.apply(
            args.plan_id,
            confirmation=args.confirm,
            idempotency_key=args.idempotency_key,
        )
    if args.command == "verify":
        return client.verify(args.change_id)
    if args.command == "rollback":
        required = f"ROLLBACK {args.change_id}"
        if args.confirm != required:
            raise ValueError(f"confirmation must equal: {required}")
        return client.rollback(args.change_id, confirmation=args.confirm, reason=args.reason)
    if args.command == "media-list":
        return client.list_media_assets()
    if args.command == "media-upload":
        return client.upload_media_asset(args.file, confirmation=args.confirm)
    if args.command == "run":
        manifest = load_manifest(args.manifest)
        preview = client.preview(manifest)
        emit({"stage": "preview", "result": preview}, stream=sys.stderr)
        plan = client.plan(manifest)
        emit({"stage": "plan", "result": plan}, stream=sys.stderr)
        plan_id = str(plan.get("id") or "")
        required = f"APPLY {plan_id}"
        confirmation = str(args.confirm or "")
        if not confirmation:
            if not sys.stdin.isatty():
                raise ValueError(f"explicit confirmation is required: --confirm \"{required}\"")
            confirmation = input(f"输入 {required} 继续：").strip()
        if confirmation != required:
            raise ValueError(f"confirmation must equal: {required}")
        change = client.apply(
            plan_id,
            confirmation=confirmation,
            idempotency_key=args.idempotency_key,
        )
        change_id = str(change.get("id") or "")
        verification = client.verify(change_id)
        return {"preview": preview, "plan": plan, "change": change, "verification": verification}
    raise ValueError(f"unsupported command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "configure":
            emit(_configure(args))
            return 0
        if args.command == "skill-update":
            emit(update_command_payload(host=args.host, timeout=args.update_timeout))
            return 0
        base_url, token = _resolve_credentials(args.base_url)
        client = ZigoAiSalesClient(
            base_url=base_url,
            token=token,
            timeout_seconds=args.timeout,
        )
        result = execute(args, client)
        emit(result)
        if _verification_failed(args.command, result):
            return EXIT_VERIFICATION_FAILED
        return 0
    except ApiError as exc:
        emit(
            {"error": "api_error", "status": exc.status, "detail": _sanitize_error_detail(exc.detail)},
            stream=sys.stderr,
        )
        if exc.status in {401, 403}:
            return EXIT_AUTH_ERROR
        if exc.status == 409:
            return EXIT_CONFLICT
        return EXIT_API_ERROR
    except (OSError, ValueError) as exc:
        emit({"error": "input_error", "detail": str(exc)}, stream=sys.stderr)
        return EXIT_INPUT_ERROR


def _configure(args: argparse.Namespace) -> dict[str, Any]:
    base_url = str(args.base_url or "").strip()
    if not base_url:
        base_url = load_credentials().get("base_url", "")
    if not base_url:
        raise ValueError("缺少服务地址；请用 --base-url https://你的服务地址 重新运行 configure")

    if args.token:
        token = str(args.token).strip()
    elif args.token_stdin:
        if sys.stdin.isatty():
            raise ValueError("--token-stdin 仅用于非交互标准输入；人工输入请移除 --token-stdin 使用无回显提示")
        token = sys.stdin.readline().strip()
    else:
        if not sys.stdin.isatty():
            raise ValueError("当前不是交互终端；Agent 配置请使用 --token-stdin，人工配置请在终端运行 configure")
        token = getpass.getpass("Agent Token（输入不回显）：").strip()
    if not token.startswith("zigo_at_"):
        raise ValueError("Agent Token 无效：必须以 zigo_at_ 开头；请重新运行 configure")

    validated = ZigoAiSalesClient(base_url=base_url, token=token, timeout_seconds=args.timeout)
    path = save_credentials(base_url=validated.base_url, agent_token=token)
    return {
        "configured": True,
        "base_url": validated.base_url,
        "credentials_file": str(path),
        "token": "zigo_at_***",
        "next_steps": ["zigo-aisales capabilities", "zigo-aisales accounts"],
    }


def _resolve_credentials(base_url: str) -> tuple[str, str]:
    effective_base_url = str(base_url or "").strip()
    token = str(os.getenv("ZIGO_AISALES_AGENT_TOKEN", "") or "").strip()
    if not effective_base_url or not token:
        saved = load_credentials()
        effective_base_url = effective_base_url or saved.get("base_url", "")
        token = token or saved.get("agent_token", "")
    if not effective_base_url:
        raise ValueError("缺少服务地址；请运行 zigo-aisales --base-url https://你的服务地址 configure")
    if not token:
        raise ValueError("缺少 Agent Token；请运行 zigo-aisales configure 安全保存，或设置 ZIGO_AISALES_AGENT_TOKEN")
    return effective_base_url, token


def _verification_failed(command: str, payload: dict[str, Any]) -> bool:
    if str(payload.get("status") or "") in {"verification_failed", "rollback_verification_failed"}:
        return True
    verification = payload.get("verification")
    if command == "verify":
        verification = payload
    return isinstance(verification, dict) and verification.get("matches") is False


def _sanitize_error_detail(value: Any, *, depth: int = 0) -> Any:
    if depth >= 5:
        return "<truncated>"
    if isinstance(value, dict):
        return {
            str(key): "<redacted>"
            if _is_sensitive_error_key(str(key))
            else _sanitize_error_detail(item, depth=depth + 1)
            for key, item in list(value.items())[:20]
        }
    if isinstance(value, list):
        return [_sanitize_error_detail(item, depth=depth + 1) for item in value[:20]]
    if isinstance(value, str):
        redacted = re.sub(r"zigo_at_[A-Za-z0-9_-]+", "<redacted>", value)
        redacted = re.sub(r"(?i)Bearer\s+\S+", "Bearer <redacted>", redacted)
        return redacted[:500]
    return value


def _is_sensitive_error_key(key: str) -> bool:
    normalized = key.lower()
    return normalized == "input" or any(part in normalized for part in SENSITIVE_ERROR_KEY_PARTS)


if __name__ == "__main__":
    raise SystemExit(main())
