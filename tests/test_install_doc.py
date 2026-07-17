from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_customer_install_doc_is_version_pinned_and_keeps_token_out_of_chat() -> None:
    content = (ROOT / "INSTALL.md").read_text(encoding="utf-8")

    assert "releases/download/v0.1.0/zigo_aisales_config-0.1.0-py3-none-any.whl" in content
    assert "--branch v0.1.0" in content
    assert "不要让我把 Token 发到聊天中" in content
    assert "ZIGO_AISALES_AGENT_TOKEN=<客户在后台创建的 Token>" in content
    assert "zigo_at_" not in content
    assert "github.com/qw0258/Aisales" not in content


def test_readme_links_to_customer_install_doc() -> None:
    assert "[INSTALL.md](INSTALL.md)" in (ROOT / "README.md").read_text(encoding="utf-8")
