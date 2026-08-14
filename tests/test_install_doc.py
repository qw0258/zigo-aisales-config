from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_customer_install_doc_uses_real_installers_and_defines_completion() -> None:
    content = (ROOT / "INSTALL.md").read_text(encoding="utf-8")

    assert "install.ps1" in content
    assert "install.sh" in content
    assert "--token" in content
    assert "GitHub 最新正式 Release" in content
    assert "CLI 绝对路径" in content
    assert "capabilities_ok" in content
    assert "accounts_ok" in content
    assert "account_count" in content
    assert "preview → plan → 用户确认 → apply → verify" in content
    assert "不代表任何销售业务规则已经修改" in content
    assert "SHA256" not in content
    assert "固定版本" not in content


def test_readme_links_to_one_click_installers_and_marks_release_boundary() -> None:
    content = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "[INSTALL.md](INSTALL.md)" in content
    assert "待发布版本：`v0.3.0`" in content
    assert "`v0.3.0` 发布后" in content
    assert "configure --token" in content
    assert "不自动修改业务规则" in content


def test_human_guide_covers_one_click_and_complete_business_lifecycle() -> None:
    content = (ROOT / "docs" / "USER_GUIDE.md").read_text(encoding="utf-8")

    for heading in (
        "## 一键安装",
        "## 创建 Token",
        "## 配置 Token：三种路径",
        "## 首次验收",
        "## 常用只读流程",
        "## 常用写入流程",
        "## 升级与回滚",
        "## FAQ 与排障",
    ):
        assert heading in content
    assert "install.ps1" in content
    assert "install.sh" in content
    assert "configure --token" in content
    assert "capabilities" in content
    assert "accounts" in content
    assert "preview" in content
    assert "apply" in content
    assert "verify" in content


def test_manifest_reference_includes_latest_agent_api_resources() -> None:
    content = (ROOT / "skill" / "zigo-aisales-config" / "references" / "manifest-reference.md").read_text(
        encoding="utf-8"
    )

    assert '"resource": "notification_config"' in content
    assert '"sales_task_notification_enabled": true' in content
    assert "Agent API v1 不读取或修改 `webhook_url`、`webhook_secret`" in content
