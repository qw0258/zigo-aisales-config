---
name: zigo-aisales-config
description: Use when the user asks to inspect, preview, plan, apply, verify, or roll back AiSales tenant or account sales configuration through Zigo AI销冠配置管家. Covers Direct Prompt, follow-up, notifications, sales scripts, media refill rules, media assets, and friend-welcome opening configuration. Do not use for code deployment, production SSH, database writes, or platform-global configuration.
metadata: {"version":"0.3.0","openclaw":{"requires":{"bins":["zigo-aisales"]}}}
---

# Zigo AI销冠配置管家

## 调用前轻量更新

每次使用本 Skill 时，先执行 `zigo-aisales skill-update --host auto`。该命令只检查 GitHub 最新正式 Release；仅当远端稳定版本严格高于本地版本时，才下载 Skill ZIP、校验 `SHA256SUMS.txt` 和实际 SHA256，并安全替换 Codex、OpenClaw、CodeBuddy 中已经安装的副本。

- 网络、版本、SHA256、ZIP 安全检查或替换失败时，保留现有可用版本并继续当前任务，不要为了更新失败中止配置工作。
- 更新成功后提示用户：当前会话已经加载的 Skill 内容不会热替换，新版本从下次新会话开始生效；不要在当前会话假装使用新能力。
- 自动更新只接受严格更高且不高于当前 CLI 的正式版本；如果新 Skill 需要更新的 CLI，先保留当前 Skill 并提示升级 CLI。不要降级本地 Skill，也不把分支或没有校验清单的文件当作正式更新。

通过已安装的 `zigo-aisales` CLI 操作 AiSales 租户级配置。连接信息可由宿主 Secret、环境变量或 `configure` 保存。用户明确要求一键安装时，可在说明聊天和宿主审计可能留存凭据后，通过正式安装器传入 Token；任何输出都不得回显 Token。

## Token 配置

优先让用户把 Token 配置到宿主 Secret 或环境变量。用户明确选择在私聊中一键代配时，提示聊天记录、命令参数和宿主审计可能留存凭据；收到后不要复述或展示 Token，并按以下方式配置：

1. Windows 执行正式 `install.ps1 -BaseUrl <url> -Token <token>`；macOS/Linux 执行正式 `install.sh --base-url <url> --token <token>`。
2. 以安装器最终 JSON 为准；只有 `installed`、`configured`、`capabilities_ok`、`accounts_ok` 全为 `true` 才报告一键配置完成。
3. 失败时只报告 `stage`、脱敏原因和最短处理办法，不要自行执行任何业务写入。
4. 已安装环境仍可直接使用 `configure --token`；人工配置继续使用无回显的 `configure`。

## 工作边界

- 只操作 Agent Token 所属租户，不能接受用户传入的 tenant_id 覆盖 Token 租户。
- 先运行 `capabilities` 和 `accounts` 获取服务端真实能力、账号和通道。
- 写入必须依次经过 preview、plan、用户明确确认、apply、verify。
- 展示 plan 的 before/after、受影响账号和通道、风险、warnings 后，才向用户索取精确确认文本 `APPLY <plan_id>`。
- 用户没有明确确认时停在 plan；不得自行补确认文本，不得使用等价措辞替代。
- plan 过期或 revision 冲突时重新生成 plan，不能绕过。
- apply 使用稳定且唯一的 idempotency key；重试同一次操作必须复用同一个 key。
- verify 不匹配时报告实际状态，不要宣称完成；只有用户明确要求并确认 `ROLLBACK <change_id>` 后才回滚。
- notification webhook 地址和密钥不可读、不可改；不要尝试旁路 API 或直写数据库。
- 媒体上传要求 `UPLOAD <filename>` 明确确认，并提醒文件上传不可由配置 rollback 删除。

## 标准调用

只读：

```bash
zigo-aisales capabilities
zigo-aisales accounts
zigo-aisales get direct_prompt --scope account --account-id 12
```

变更：

```bash
zigo-aisales preview change.yaml
zigo-aisales plan change.yaml
zigo-aisales apply plan_xxx --confirm "APPLY plan_xxx" --idempotency-key task-unique-key
zigo-aisales verify chg_xxx
```

回滚：

```bash
zigo-aisales rollback chg_xxx --confirm "ROLLBACK chg_xxx" --reason "用户要求回滚"
```

Manifest 字段和资源示例见 [manifest-reference.md](references/manifest-reference.md)。
