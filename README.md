# Zigo AI销冠配置管家

`zigo-aisales-config` 是 AiSales 租户配置 Agent API 的独立 Python CLI。它面向 Codex、OpenClaw、WorkBuddy 等 Agent 宿主，也可以由运营人员直接使用。

## 安装

```powershell
python -m pip install -e G:\Jo_AI\CodeX\zigo-aisales-config
```

把同一个 Agent Skill 安装到本机 Codex、OpenClaw 和 CodeBuddy/WorkBuddy 兼容目录：

```powershell
powershell -File G:\Jo_AI\CodeX\zigo-aisales-config\scripts\install-skills.ps1 -HostName All
```

校验三个安装副本是否与项目内 Skill 一致，并在宿主支持时执行运行时发现：

```powershell
powershell -File G:\Jo_AI\CodeX\zigo-aisales-config\scripts\verify-hosts.ps1 -HostName All
```

输出会区分 `installed/hash_matches` 静态安装结果和 `runtime_verified` 运行时发现结果。宿主未安装时不会把静态兼容误报为运行时通过；需要把运行时缺失视为失败时可加 `-RequireRuntime`。

配置连接信息，不要把 Agent Token 写进 manifest 或提交到 Git：

```powershell
$env:ZIGO_AISALES_BASE_URL = "https://your-aisales-host"
$env:ZIGO_AISALES_AGENT_TOKEN = "zigo_at_..."
```

## 安全工作流

读取能力和账号：

```powershell
zigo-aisales-config capabilities
zigo-aisales-config accounts
```

对 manifest 执行只读预演和生成 15 分钟有效的 plan：

```powershell
zigo-aisales-config preview .\change.json
zigo-aisales-config plan .\change.json
```

只有用户看过 plan 并明确确认后才能 apply：

```powershell
zigo-aisales-config apply plan_xxx --confirm "APPLY plan_xxx" --idempotency-key ticket-20260714-001
zigo-aisales-config verify chg_xxx
```

回滚同样要求精确确认：

```powershell
zigo-aisales-config rollback chg_xxx --confirm "ROLLBACK chg_xxx" --reason "验收未通过"
```

`run` 会连续执行 preview、plan、明确确认、apply 和 verify；非交互宿主必须传入精确的 `--confirm`，CLI 不提供 `--yes` 或跳过确认的入口。

## Manifest

```json
{
  "api_version": "zigo.aisales/v1",
  "kind": "TenantConfigChange",
  "resource": "direct_prompt",
  "target": {"scope": "account", "account_id": 12},
  "state": "present",
  "spec": {"inherit_from_tenant": true}
}
```

支持资源：`direct_prompt`、`follow_up_prompt`、`follow_up_rules`、`notification_config`、`sales_script_settings`、`sales_script_template`、`media_rules`、`friend_welcome_opening`。

通知 webhook 地址和密钥只会脱敏返回，v1 不允许 Agent 修改这些连接密钥。媒体上传是不可逆的文件创建动作，需要 `UPLOAD <filename>` 明确确认，配置回滚不会删除已上传文件。
