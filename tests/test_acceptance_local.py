from __future__ import annotations

import pytest

from scripts.acceptance_local import _postgres_target_from_env


def test_postgres_target_requires_explicit_test_dsn(monkeypatch) -> None:
    monkeypatch.delenv("AISALES_TEST_POSTGRES_DSN", raising=False)
    with pytest.raises(SystemExit, match="is required"):
        _postgres_target_from_env()


@pytest.mark.parametrize(
    "dsn, message",
    [
        ("postgresql://test:test@db.example/aisales_pg_test", "local port 15432"),
        ("postgresql://test:test@127.0.0.1:15432/aisales_pg_prod", "aisales_pg_test"),
    ],
)
def test_postgres_target_rejects_remote_or_production_database(monkeypatch, dsn: str, message: str) -> None:
    monkeypatch.setenv("AISALES_TEST_POSTGRES_DSN", dsn)
    with pytest.raises(SystemExit, match=message):
        _postgres_target_from_env()


def test_postgres_target_uses_random_acceptance_schema(monkeypatch) -> None:
    dsn = "postgresql://test:test@127.0.0.1:15432/aisales_pg_test"
    monkeypatch.setenv("AISALES_TEST_POSTGRES_DSN", dsn)

    actual_dsn, schema = _postgres_target_from_env()

    assert actual_dsn == dsn
    assert schema.startswith("zigo_agent_acceptance_")
    assert schema != "zigo_agent_acceptance_"
