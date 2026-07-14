from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Sequence

from zigo_aisales_config.client import ApiError, ZigoAiSalesClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zigo-aisales-config", description="Zigo AI销冠配置管家")
    parser.add_argument("--base-url", default=os.getenv("ZIGO_AISALES_BASE_URL", ""))
    parser.add_argument("--token", default=os.getenv("ZIGO_AISALES_AGENT_TOKEN", ""))
    parser.add_argument("--timeout", type=float, default=30.0)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("capabilities")
    subparsers.add_parser("accounts")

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
    apply_parser.add_argument("--idempotency-key", default="")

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
    run_parser.add_argument("--idempotency-key", default="")
    return parser


def load_manifest(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read manifest {path}: {exc}") from exc
    if isinstance(payload, dict) and isinstance(payload.get("manifest"), dict):
        payload = payload["manifest"]
    if not isinstance(payload, dict):
        raise ValueError("manifest file must contain a JSON object")
    return payload


def emit(payload: Any, *, stream: Any = sys.stdout) -> None:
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
        return client.apply(
            args.plan_id,
            confirmation=args.confirm,
            idempotency_key=args.idempotency_key or f"cli-{uuid.uuid4().hex}",
        )
    if args.command == "verify":
        return client.verify(args.change_id)
    if args.command == "rollback":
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
            idempotency_key=args.idempotency_key or f"cli-{uuid.uuid4().hex}",
        )
        change_id = str(change.get("id") or "")
        verification = client.verify(change_id)
        return {"preview": preview, "plan": plan, "change": change, "verification": verification}
    raise ValueError(f"unsupported command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        client = ZigoAiSalesClient(base_url=args.base_url, token=args.token, timeout_seconds=args.timeout)
        emit(execute(args, client))
        return 0
    except ApiError as exc:
        emit({"error": "api_error", "status": exc.status, "detail": exc.detail}, stream=sys.stderr)
        return 2
    except (OSError, ValueError) as exc:
        emit({"error": "input_error", "detail": str(exc)}, stream=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
