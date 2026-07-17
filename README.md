# Zigo AI销冠配置管家

`zigo-aisales-config` 是 AiSales 租户配置 Agent API 的独立 Python 包与 Skill，最终 CLI 命令是 `zigo-aisales`。当前验收宿主是 Codex 和 OpenClaw；WorkBuddy 仅保留兼容说明，不作为发布阻塞项。

客户安装请直接使用 [INSTALL.md](INSTALL.md)。该文档固定到已发布版本，包含 SHA256 校验和 Token 安全边界。

## 架构边界

- CLI/Skill 无数据库，只通过 HTTPS 调用 AiSales `/tenant/api/agent/v1/*`。
- Agent API 与生产 AiSales 同代码、同部署；业务配置继续写现有配置真源。
- Token、plan、change 使用 AiSales 同一 schema 内的 `tenant_agent_*` 工作流表，审计复用 `tenant_audit_events`。
- 不建设第二套配置库；本地 SQLite 和测试 PostgreSQL 只用于自动化验收。

## 安装

```powershell
python -m pip wheel . --no-deps --wheel-dir dist
python -m pip install --user --force-reinstall .\dist\zigo_aisales_config-0.1.0-py3-none-any.whl
```

生产验收不得依赖 editable install。把同一个 Agent Skill 分别安装到 Codex 和 OpenClaw：

```powershell
powershell -File .\scripts\install-skills.ps1 -HostName Codex
powershell -File .\scripts\install-skills.ps1 -HostName OpenClaw
```

校验 Codex 和 OpenClaw 安装副本是否与项目内 Skill 一致，并执行运行时发现：

```powershell
powershell -File .\scripts\verify-hosts.ps1 -HostName Codex -CodexModel gpt-5.5 -RequireRuntime
powershell -File .\scripts\verify-hosts.ps1 -HostName OpenClaw -RequireRuntime
```

`-CodexModel` 必须选择当前 Codex 账号实际支持的模型，可先查 `~/.codex/models_cache.json`。输出会区分 `installed/hash_matches` 静态安装结果和 `runtime_verified` 运行时发现结果；宿主未安装或未真实加载 Skill 时，`-RequireRuntime` 会失败。

配置连接信息，不要把 Agent Token 写进 manifest 或提交到 Git：

```powershell
$env:ZIGO_AISALES_BASE_URL = "https://your-aisales-host"
$env:ZIGO_AISALES_AGENT_TOKEN = "zigo_at_..."
```

CLI 不接受 `--token`。Token 由租户管理员通过 AiSales 租户后台 API 创建，原文只显示一次，服务端只保存 SHA-256 哈希。轮换时先创建最小权限短有效期新 Token，更新宿主 Secret 并验证只读调用，再撤销旧 Token；不要把 Token 写入命令历史、manifest、日志或 Git。

远程服务地址必须使用 HTTPS，且不能在 URL 中嵌入用户名或密码；`http://` 只允许 localhost 本地验收。

## 本地端到端验收

默认使用临时 SQLite；加 `--postgres` 后只接受本机 `127.0.0.1:15432` 的
`aisales_pg_test`，并在随机 schema 中执行完整闭环，结束后自动删除该 schema：

```powershell
$env:AISALES_TEST_POSTGRES_DSN = "postgresql://...@127.0.0.1:15432/aisales_pg_test"
python scripts\acceptance_local.py --postgres --aisales-repo G:\Jo_AI\CodeX\AiSales
```

验收覆盖 `preview -> plan -> apply -> verify -> rollback`，成功时输出
`LOCAL_ACCEPTANCE_OK`。DSN 不要写入仓库或命令历史。

## 安全工作流

读取能力和账号：

```powershell
zigo-aisales capabilities
zigo-aisales accounts
```

对 manifest 执行只读预演和生成 15 分钟有效的 plan：

```powershell
zigo-aisales preview .\change.yaml
zigo-aisales plan .\change.yaml
```

只有用户看过 plan 并明确确认后才能 apply：

```powershell
zigo-aisales apply plan_xxx --confirm "APPLY plan_xxx" --idempotency-key ticket-20260714-001
zigo-aisales verify chg_xxx
```

回滚同样要求精确确认：

```powershell
zigo-aisales rollback chg_xxx --confirm "ROLLBACK chg_xxx" --reason "验收未通过"
```

`run` 会连续执行 preview、plan、明确确认、apply 和 verify；非交互宿主必须传入精确的 `--confirm`，CLI 不提供 `--yes` 或跳过确认的入口。

## Manifest

Manifest 支持 YAML 和 JSON；两种格式使用同一字段合同。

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

## 返回码与故障处理

- `0`：成功；`1`：网络或服务端错误；`2`：参数/manifest 错误。
- `3`：Token 无效、过期或 scope 不足；轮换 Token 或补最小权限后重试。
- `4`：plan 过期、revision 或幂等冲突；重新读取配置并创建 plan，不要绕过。
- `5`：verify 或 rollback verify 不匹配；停止扩展操作，检查真实配置，只有精确确认后才回滚。

错误输出会截断并脱敏 Token、Secret 和服务端 `input`。任何失败都不得改用数据库直写；先用 `capabilities`、`accounts` 和 `get` 确认服务端真实状态。

## 数据保留与生产灰度

AiSales 侧默认保留策略：未应用且过期的 plan 保留 7 天；`applied/failed/rolled_back` change 保留 180 天；`applying/verification_failed/rollback_verification_failed` 不清理。受控运维入口每表每批最多 1000 行，并按租户写 `tenant_agent_retention_cleanup` 审计。以下命令在 AiSales checkout 中执行：

```powershell
python scripts\cleanup_tenant_agent_workflows.py --apply --limit 200
```

生产灰度是独立硬门槛：先发布 AiSales 并确认 readiness、路由和三张工作流表，再创建最小权限短有效期灰度 Token；先跑 `capabilities/accounts/get`，随后只对明确灰度账号执行一次低风险 `preview -> plan -> APPLY -> apply -> verify -> ROLLBACK -> rollback`，最后核对审计。任何异常立即停止，不扩展到其他租户。
