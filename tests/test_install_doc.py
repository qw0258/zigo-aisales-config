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
    assert "zigo-aisales-config-skill-v0.1.0.zip" in content
    assert "30f9a808200b0f5f40a64305d61e4359785dc957" in content
    assert "d0098c4c783dd93de36e2546d029627d46cdb4278630bd33fe0bf533177bfe4f" in content
    assert "f88a18ef31f4011269d32c405e9e1b17d922ce2fd954b66fab6384927555f94f" in content
    assert "用户已明确授权以下范围，无需二次确认" in content
    assert "除 wheel 声明的唯一运行时依赖 `PyYAML>=6,<7` 外，不得安装其他软件包" in content
    assert "禁止用以下方式检查 Token" in content
    assert "https://u.aixiaoguan.net/" in content
    assert "如果客户不知道从哪里获取 Token，固定回复" in content
    assert "配置完成后只回复“已配置”" in content
    assert "不要要求客户提供截图、Token 内容或 Secret 配置文件" in content
    assert "GET /tenant/api/agent/v1/capabilities" in content
    assert "GET /tenant/api/agent/v1/accounts" in content
    assert "当前 CLI 没有 `--readonly` 或 `accounts list` 参数" in content
    assert "python -m site --user-base" in content
    assert "尚未提供 GPG/Sigstore 独立签名" in content
    assert "openclaw skills install" not in content
    assert "自动执行 `get`、`preview`、`plan`、`show-plan`、`apply`" in content
    assert "ZIGO_AISALES_AGENT_TOKEN=<客户在后台创建的 Token>" in content
    assert "zigo_at_" not in content
    assert "github.com/qw0258/Aisales" not in content


def test_readme_links_to_customer_install_doc() -> None:
    content = (ROOT / "README.md").read_text(encoding="utf-8")

    assert INSTALL_PROMPT in content
    assert "[INSTALL.md](INSTALL.md)" in content
