from __future__ import annotations

import argparse
import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import uuid
from urllib.parse import unquote, urlparse
from urllib.request import urlopen

import uvicorn

from zigo_aisales_config.client import ZigoAiSalesClient


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local AiSales Agent API + CLI acceptance against a temporary DB")
    default_repo = Path(__file__).resolve().parents[2] / "AiSales"
    parser.add_argument("--aisales-repo", type=Path, default=default_repo)
    parser.add_argument(
        "--postgres",
        action="store_true",
        help="Use the local aisales_pg_test database from AISALES_TEST_POSTGRES_DSN",
    )
    args = parser.parse_args()
    repo = args.aisales_repo.resolve()
    if not (repo / "app" / "main.py").is_file():
        raise SystemExit(f"AiSales repository not found: {repo}")
    sys.path.insert(0, str(repo))

    from app.main import create_app
    from tests.conftest import build_test_settings

    postgres_target = _postgres_target_from_env() if args.postgres else None
    with tempfile.TemporaryDirectory(prefix="zigo-aisales-acceptance-") as tmp:
        settings = build_test_settings(Path(tmp))
        if postgres_target:
            dsn, schema = postgres_target
            settings = replace(settings, database_path=dsn, postgres_schema=schema)
        app = create_app(settings)
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        port = int(sock.getsockname()[1])
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="on"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        base_url = f"http://127.0.0.1:{port}"
        try:
            _wait_ready(base_url)
            services = app.state.services
            tenants = asyncio.run(services.tenant_repo.list_tenants())
            tenant_id = int(tenants[0]["id"])
            token_record, raw_token = asyncio.run(
                services.tenant_agent_token_repo.create_token(
                    tenant_id=tenant_id,
                    name="Local acceptance",
                    scopes=["config:read", "direct_prompt:write", "notification:write", "config:rollback"],
                    expires_in_days=1,
                )
            )
            assert token_record["tenant_id"] == tenant_id
            token_storage = asyncio.run(
                _token_storage(services, token_id=int(token_record["id"]))
            )
            assert token_storage["token_hash"] == hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            assert raw_token not in json.dumps(token_storage, ensure_ascii=False)
            client = ZigoAiSalesClient(base_url=base_url, token=raw_token)
            assert client.capabilities()["api_version"] == "zigo.aisales/v1"
            assert client.accounts()["items"]
            current = client.get_config("direct_prompt")
            manifest = {
                "api_version": "zigo.aisales/v1",
                "kind": "TenantConfigChange",
                "resource": "direct_prompt",
                "target": {"scope": "tenant"},
                "state": "present",
                "spec": {"enabled": not bool(current["config"]["enabled"])},
            }
            assert client.preview(manifest)["after"]["enabled"] is (not bool(current["config"]["enabled"]))
            plan = client.plan(manifest)
            plan_id = str(plan["id"])
            change = client.apply(
                plan_id,
                confirmation=f"APPLY {plan_id}",
                idempotency_key="local-acceptance-001",
            )
            assert change["status"] == "applied"
            assert client.verify(str(change["id"]))["matches"] is True
            rolled_back = client.rollback(
                str(change["id"]),
                confirmation=f"ROLLBACK {change['id']}",
                reason="local acceptance",
            )
            assert rolled_back["status"] == "rolled_back"
            notification_before = asyncio.run(
                services.multi_tenant_config_store.save_tenant_notification_config(
                    tenant_id,
                    {
                        "enabled": False,
                        "provider": "wecom",
                        "webhook_url": "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=local-acceptance",
                        "webhook_secret": "local-acceptance-secret",
                        "default_template": "",
                        "rules": [],
                    },
                )
            )
            notification_manifest = {
                "api_version": "zigo.aisales/v1",
                "kind": "TenantConfigChange",
                "resource": "notification_config",
                "target": {"scope": "tenant"},
                "state": "present",
                "spec": {"enabled": True},
            }
            notification_plan = client.plan(notification_manifest)
            notification_plan_id = str(notification_plan["id"])
            plan_storage = asyncio.run(
                _workflow_storage(services, table="tenant_agent_plans", record_id=notification_plan_id)
            )
            assert notification_before["webhook_url"] not in plan_storage
            assert notification_before["webhook_secret"] not in plan_storage
            notification_change = client.apply(
                notification_plan_id,
                confirmation=f"APPLY {notification_plan_id}",
                idempotency_key="local-acceptance-notification-001",
            )
            notification_change_id = str(notification_change["id"])
            change_storage = asyncio.run(
                _workflow_storage(services, table="tenant_agent_changes", record_id=notification_change_id)
            )
            assert notification_before["webhook_url"] not in change_storage
            assert notification_before["webhook_secret"] not in change_storage
            notification_current = asyncio.run(
                services.multi_tenant_config_store.get_tenant_notification_config(tenant_id)
            )
            asyncio.run(
                services.multi_tenant_config_store.save_tenant_notification_config(
                    tenant_id,
                    {**notification_current, "webhook_secret": "rotated-local-secret"},
                )
            )
            assert client.verify(notification_change_id)["matches"] is True
            notification_rollback = client.rollback(
                notification_change_id,
                confirmation=f"ROLLBACK {notification_change_id}",
                reason="local acceptance",
            )
            assert notification_rollback["status"] == "rolled_back"
            notification_after = asyncio.run(
                services.multi_tenant_config_store.get_tenant_notification_config(tenant_id)
            )
            assert notification_after["enabled"] is notification_before["enabled"]
            assert notification_after["webhook_secret"] == "rotated-local-secret"
            asyncio.run(_backdate_agent_workflow(services, plan_id=plan_id, change_id=str(change["id"])))
            asyncio.run(
                _backdate_agent_workflow(
                    services,
                    plan_id=notification_plan_id,
                    change_id=notification_change_id,
                )
            )
            retention = asyncio.run(services.tenant_agent_retention_service.cleanup(limit=10))
            assert retention["plans_deleted"] == 2
            assert retention["changes_deleted"] == 2
            print("LOCAL_ACCEPTANCE_OK")
            return 0
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()
            if postgres_target:
                asyncio.run(_drop_postgres_schema(*postgres_target))


def _postgres_target_from_env() -> tuple[str, str]:
    dsn = os.getenv("AISALES_TEST_POSTGRES_DSN", "").strip()
    if not dsn:
        raise SystemExit("AISALES_TEST_POSTGRES_DSN is required with --postgres")
    parsed = urlparse(dsn)
    database = unquote(parsed.path.lstrip("/"))
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise SystemExit("PostgreSQL test DSN must use postgres:// or postgresql://")
    if parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.port != 15432:
        raise SystemExit("Refusing PostgreSQL acceptance outside local port 15432")
    if database != "aisales_pg_test":
        raise SystemExit("Refusing PostgreSQL acceptance outside database aisales_pg_test")
    return dsn, f"zigo_agent_acceptance_{uuid.uuid4().hex[:12]}"


async def _drop_postgres_schema(dsn: str, schema: str) -> None:
    import asyncpg

    if not schema.startswith("zigo_agent_acceptance_"):
        raise RuntimeError("refusing to drop schema outside the acceptance namespace")
    connection = await asyncpg.connect(dsn)
    try:
        database = await connection.fetchval("SELECT current_database()")
        if database != "aisales_pg_test":
            raise RuntimeError("refusing to clean a non-test PostgreSQL database")
        await connection.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    finally:
        await connection.close()


async def _backdate_agent_workflow(services, *, plan_id: str, change_id: str) -> None:
    old = (datetime.now(timezone.utc) - timedelta(days=181)).isoformat()
    if services.database.is_postgres:
        async with services.database.pg_connect() as connection:
            await connection.execute(
                "UPDATE tenant_agent_changes SET updated_at = $1 WHERE id = $2",
                old,
                change_id,
            )
            await connection.execute(
                "UPDATE tenant_agent_plans SET updated_at = $1 WHERE id = $2",
                old,
                plan_id,
            )
        return
    async with services.database.connect() as connection:
        await connection.execute(
            "UPDATE tenant_agent_changes SET updated_at = ? WHERE id = ?",
            (old, change_id),
        )
        await connection.execute(
            "UPDATE tenant_agent_plans SET updated_at = ? WHERE id = ?",
            (old, plan_id),
        )
        await connection.commit()


async def _workflow_storage(services, *, table: str, record_id: str) -> str:
    columns = {
        "tenant_agent_plans": "manifest_json, result_json",
        "tenant_agent_changes": "before_snapshot_json, after_snapshot_json, error_message",
    }
    if table not in columns:
        raise ValueError(f"unsupported workflow table: {table}")
    if services.database.is_postgres:
        async with services.database.pg_connect() as connection:
            row = await connection.fetchrow(
                f"SELECT {columns[table]} FROM {table} WHERE id = $1",
                record_id,
            )
    else:
        async with services.database.connect() as connection:
            cursor = await connection.execute(
                f"SELECT {columns[table]} FROM {table} WHERE id = ?",
                (record_id,),
            )
            row = await cursor.fetchone()
    return json.dumps(dict(row), ensure_ascii=False, default=str) if row is not None else ""


async def _token_storage(services, *, token_id: int) -> dict:
    if services.database.is_postgres:
        async with services.database.pg_connect() as connection:
            row = await connection.fetchrow(
                "SELECT token_hash, name, scopes_json FROM tenant_agent_tokens WHERE id = $1",
                int(token_id),
            )
    else:
        async with services.database.connect() as connection:
            cursor = await connection.execute(
                "SELECT token_hash, name, scopes_json FROM tenant_agent_tokens WHERE id = ?",
                (int(token_id),),
            )
            row = await cursor.fetchone()
    return dict(row) if row is not None else {}


def _wait_ready(base_url: str) -> None:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            with urlopen(f"{base_url}/health", timeout=1) as response:
                if int(response.status) == 200:
                    return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("local AiSales acceptance server did not become ready")


if __name__ == "__main__":
    raise SystemExit(main())
