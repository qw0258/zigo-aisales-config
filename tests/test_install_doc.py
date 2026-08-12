from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSTALL_PROMPT = (
    "请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，"
    "严格按文档完成固定版本安装和 SHA256 校验。安装后先判断已发布 CLI 是否支持 configure："
    "仅当支持、且我明确选择在当前私聊发送 Token 时，才可接收 Token，并通过 zigo-aisales configure 的非 TTY stdin 配置；"
    "不得回显、不得放入命令行参数、不得写入日志。若不支持 configure，或我不接受聊天记录保留凭据的风险，"
    "请改为指导我使用宿主 Secret 或交互式无回显配置。最后只执行 capabilities 和 accounts。"
)


def test_customer_install_doc_is_version_pinned_and_has_safe_token_paths() -> None:
    content = (ROOT / "INSTALL.md").read_text(encoding="utf-8")

    assert INSTALL_PROMPT in content
    assert "releases/download/v0.2.0/zigo_aisales_config-0.2.0-py3-none-any.whl" in content
    assert "zigo-aisales-config-skill-v0.2.0.zip" in content
    assert "fcefeadb35591ff326a0a9b2d8f4f0b5941807cc" in content
    assert "6a499fe7a28f4ca471b26f1a9b3ba5e4138d1c1090c4c52c72f2a390021580fc" in content
    assert "b9ce1d3ad59fb35e2d15588da5626a4ffb5edbf14ee1211967d769ef242b4f95" in content
    assert "用户已明确授权以下范围，无需二次确认" in content
    assert "除 wheel 声明的唯一运行时依赖 `PyYAML>=6,<7` 外，不得安装其他软件包" in content
    assert "禁止用以下方式检查 Token" in content
    assert "https://u.aixiaoguan.net/" in content
    assert "如果客户不知道从哪里获取 Token，固定回复" in content
    assert "配置完成后只回复“已配置”" in content
    assert "不要要求客户提供截图、Token 内容或 Secret 配置文件" in content
    assert "当前固定安装 `v0.2.0`" in content
    assert "该版本包含 `configure`" in content
    assert "configure --token-stdin" in content
    assert "非 TTY stdin" in content
    assert "禁止 `echo <TOKEN> | ...`、here-doc" in content
    assert "聊天记录已包含凭据" in content
    assert "默认有效期为 90 天、最长 365 天" in content
    assert "zigo-aisales skill-update --host auto" in content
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
    assert "[完整使用教程](docs/USER_GUIDE.md)" in content
    assert "当前公开 Release：`v0.2.0`" in content


def test_human_guide_covers_complete_lifecycle_and_release_boundary() -> None:
    content = (ROOT / "docs" / "USER_GUIDE.md").read_text(encoding="utf-8")

    for heading in (
        "## 一键安装",
        "## 手工安装当前公开版",
        "## 创建 Token",
        "## 配置 Token：三种路径",
        "## 首次验收",
        "## 常用只读流程",
        "## 常用写入流程",
        "## 使用技巧",
        "## 升级与回滚",
        "## FAQ 与排障",
    ):
        assert heading in content
    assert "默认选择 90 天，也可以选择 365 天" in content
    assert "公开 Release `v0.2.0`" in content
    assert "Skill 自动更新" in content
    assert "configure --token-stdin" in content
    assert "不得使用 `echo <TOKEN> | ...`、here-doc" in content
    assert "zigo-aisales capabilities" in content
    assert "zigo-aisales accounts" in content


def test_manifest_reference_includes_latest_agent_api_resources() -> None:
    content = (ROOT / "skill" / "zigo-aisales-config" / "references" / "manifest-reference.md").read_text(
        encoding="utf-8"
    )

    assert '"resource": "notification_config"' in content
    assert '"sales_task_notification_enabled": true' in content
    assert "Agent API v1 不读取或修改 `webhook_url`、`webhook_secret`" in content
