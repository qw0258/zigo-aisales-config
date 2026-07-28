from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTALL_PROMPT = (
    "请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，"
    "严格按文档完成安装和 SHA256 校验。安装后只执行 capabilities 和 accounts；"
    "如果缺少 ZIGO_AISALES_AGENT_TOKEN，请提示我在宿主的 Secret 或环境变量中配置，"
    "不要让我把 Token 发到聊天中。"
)


def test_customer_install_doc_is_version_pinned_and_keeps_token_out_of_chat() -> None:
    content = (ROOT / "INSTALL.md").read_text(encoding="utf-8")

    assert INSTALL_PROMPT in content
    assert "releases/download/v0.1.0/zigo_aisales_config-0.1.0-py3-none-any.whl" in content
    assert "--branch v0.1.0" in content
    assert "这些可逆步骤直接连续完成，不要逐步索取确认" in content
    assert "只执行 `capabilities` 和 `accounts`" in content
    assert "不要自动执行 `get`、`preview`、`plan`、`apply`、`verify` 或 `rollback`" in content
    assert "ZIGO_AISALES_AGENT_TOKEN=<客户在后台创建的 Token>" in content
    assert "zigo_at_" not in content
    assert "github.com/qw0258/Aisales" not in content


def test_readme_links_to_customer_install_doc() -> None:
    content = (ROOT / "README.md").read_text(encoding="utf-8")

    assert INSTALL_PROMPT in content
    assert "[INSTALL.md](INSTALL.md)" in content
