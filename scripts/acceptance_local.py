from __future__ import annotations

import argparse
import asyncio
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.request import urlopen

import uvicorn

from zigo_aisales_config.client import ZigoAiSalesClient


def main() -> int:
    parser = argparse.ArgumentParser(description="Run local AiSales Agent API + CLI acceptance against a temporary DB")
    default_repo = Path(__file__).resolve().parents[2] / "AiSales"
    parser.add_argument("--aisales-repo", type=Path, default=default_repo)
    args = parser.parse_args()
    repo = args.aisales_repo.resolve()
    if not (repo / "app" / "main.py").is_file():
        raise SystemExit(f"AiSales repository not found: {repo}")
    sys.path.insert(0, str(repo))

    from app.main import create_app
    from tests.conftest import build_test_settings

    with tempfile.TemporaryDirectory(prefix="zigo-aisales-acceptance-") as tmp:
        settings = build_test_settings(Path(tmp))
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
                    scopes=["config:read", "direct_prompt:write", "config:rollback"],
                    expires_in_days=1,
                )
            )
            assert token_record["tenant_id"] == tenant_id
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
            print("LOCAL_ACCEPTANCE_OK")
            return 0
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()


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
