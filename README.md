# Zigo AI销冠配置管家

`zigo-aisales-config` 让 Codex、OpenClaw 等 AI 助手通过统一的 CLI，安全地读取和调整 AiSales 租户配置。

它解决的不是“让 AI 直接改配置”，而是把每次变更放进一条受控链路：先看差异和风险，得到用户明确确认后再执行，随后核验结果，必要时可以回滚。这样既能提高配置效率，也能降低误改、越权和无法追溯的风险。

> Python 包和 Skill 名称：`zigo-aisales-config`
>
> CLI 命令：`zigo-aisales`
>
> 当前验收宿主：Codex、OpenClaw；WorkBuddy 保留 CLI 兼容说明，但不作为发布验收门槛。

## 核心能力

| 能力 | 可以做什么 | 安全保障 |
| --- | --- | --- |
| 发现服务能力 | 查询服务端当前支持的资源、动作和限制 | 不依赖静态文档猜测线上能力 |
| 查看账号与配置 | 获取 Token 可见的账号、通道及当前有效配置 | Token 自动限定租户，不能覆盖为其他租户 |
| 变更预演 | 在写入前检查 manifest，并展示将发生的变化 | `preview` 不修改配置 |
| 生成变更计划 | 固化变更前后值、影响范围、风险和警告 | plan 有时效，过期或版本冲突必须重新生成 |
| 受控应用 | 使用精确确认文本和幂等键执行变更 | 不提供 `--yes` 或绕过确认的入口 |
| 结果核验 | 将实际配置与计划目标进行比对 | 不匹配时返回独立失败状态，不会假报成功 |
| 配置回滚 | 在用户再次精确确认后撤销已应用的配置变更 | 回滚后仍需核验 |
| 媒体管理 | 查询媒体资产；明确确认后上传新文件 | 上传是不可逆的文件创建动作，不会伪装成可回滚配置 |
| Agent 集成 | 以 Python 包、CLI 和 Skill 供 AI 助手调用 | Token 只从宿主 Secret 或环境变量注入 |

## 支持哪些配置

- Direct Prompt 和跟进 Prompt
- 跟进规则
- 通知配置
- 销售话术设置与话术模板
- 媒体补发规则与媒体资产
- 加好友欢迎语

配置可以作用于整个租户，也可以作用于指定账号。账号级配置支持恢复为继承租户默认值。

以下边界是刻意保留的：

- 通知 webhook 地址和密钥只会脱敏返回，v1 不允许 Agent 修改这些连接密钥。
- CLI 不负责代码发布、生产 SSH、数据库直写或平台级配置。
- 媒体文件上传后不会因配置回滚而被删除。

## 工作方式

```mermaid
flowchart LR
    A["读取能力与现状"] --> B["preview 预演"]
    B --> C["plan 生成计划"]
    C --> D{"用户精确确认"}
    D -->|确认| E["apply 应用"]
    D -->|不确认| X["停止，不写入"]
    E --> F["verify 核验"]
    F -->|不符合预期| G{"用户确认回滚"}
    G -->|确认| H["rollback 回滚并核验"]
```

标准变更流程是：

```text
capabilities / accounts / get
        ↓
preview → plan → 用户确认 → apply → verify
                                      ↓
                           用户确认后 rollback
```

AI 助手必须先展示 plan 中的变更前后值、影响账号与通道、风险和警告，再请求精确确认。没有确认时，流程停在 plan。

## 客户快速安装

客户只需把下面一句话发给 OpenClaw 或 WorkBuddy，助手会自动完成环境识别、固定版本安装、SHA256 校验和只读验收：

> 请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，严格按文档完成安装和 SHA256 校验。安装后只执行 capabilities 和 accounts；如果缺少 ZIGO_AISALES_AGENT_TOKEN，请提示我在宿主的 Secret 或环境变量中配置，不要让我把 Token 发到聊天中。

完整的自动化步骤、固定下载地址和 Token 安全边界见 [INSTALL.md](INSTALL.md)。

## 开始使用

### 1. 配置连接

连接信息应由宿主 Secret 或环境变量注入：

```powershell
$env:ZIGO_AISALES_BASE_URL = "https://your-aisales-host"
$env:ZIGO_AISALES_AGENT_TOKEN = "<由租户管理员创建的 Agent Token>"
```

CLI 不接受 `--token`。不要把 Token 写进聊天、命令历史、manifest、日志或 Git。

远程地址必须使用 HTTPS，且 URL 不能包含用户名或密码；`http://` 只允许 localhost 本地验收。

### 2. 先做只读检查

```powershell
zigo-aisales capabilities
zigo-aisales accounts
zigo-aisales get direct_prompt --scope account --account-id 12
```

这一步确认服务端真实能力、Token 可见范围和当前配置，不会写入业务配置。

### 3. 预演并生成计划

```powershell
zigo-aisales preview .\change.yaml
zigo-aisales plan .\change.yaml
zigo-aisales show-plan plan_xxx
```

`preview` 负责校验并预览差异；`plan` 生成可执行计划。执行前应再次查看 plan，确认影响范围和警告。

### 4. 明确确认后应用并核验

```powershell
zigo-aisales apply plan_xxx `
  --confirm "APPLY plan_xxx" `
  --idempotency-key ticket-20260728-001

zigo-aisales verify chg_xxx
```

确认文本必须与 plan ID 精确匹配。相同操作重试时应复用同一个幂等键，避免重复变更。

### 5. 必要时回滚

```powershell
zigo-aisales rollback chg_xxx `
  --confirm "ROLLBACK chg_xxx" `
  --reason "验收未通过"
```

回滚同样需要用户明确确认。若 verify 不匹配，应先报告实际状态，不应自行回滚。

### 一条命令执行受控流程

`run` 会依次执行 preview、plan、确认、apply 和 verify：

```powershell
zigo-aisales run .\change.yaml `
  --idempotency-key ticket-20260728-001
```

交互式终端会在 apply 前等待精确确认；非交互宿主必须显式传入 `--confirm "APPLY plan_xxx"`。CLI 不提供跳过确认的参数。

## Manifest 示例

Manifest 支持 YAML 和 JSON；每个 manifest 只修改一种资源。

```yaml
api_version: zigo.aisales/v1
kind: TenantConfigChange
resource: direct_prompt
target:
  scope: account
  account_id: 12
state: present
spec:
  inherit_from_tenant: true
```

`target.scope` 可以是 `tenant` 或 `account`。使用 `account` 时，`account_id` 必须来自 `zigo-aisales accounts` 的返回结果。

完整字段、跟进规则、话术模板以及删除/恢复继承示例见 [Manifest reference](skill/zigo-aisales-config/references/manifest-reference.md)。

## 命令速查

| 命令 | 作用 | 是否写入 |
| --- | --- | --- |
| `capabilities` | 查询服务端能力 | 否 |
| `accounts` | 查询可见账号和通道 | 否 |
| `get` | 读取指定资源的有效配置 | 否 |
| `preview` | 校验 manifest 并预演差异 | 否 |
| `plan` | 创建有时效的变更计划 | 仅创建工作流记录 |
| `show-plan` | 查看已有计划 | 否 |
| `apply` | 应用已确认的计划 | 是 |
| `verify` | 核验变更结果 | 否 |
| `rollback` | 回滚并核验指定变更 | 是 |
| `media-list` | 查询媒体资产 | 否 |
| `media-upload` | 上传已明确确认的媒体文件 | 是，且文件创建不可逆 |
| `run` | 串联 preview、plan、apply、verify | 确认后写入 |

运行 `zigo-aisales --help` 或 `zigo-aisales <命令> --help` 查看参数。

## 安全与审计设计

- CLI/Skill 本身不连接数据库，只通过 HTTPS 调用 AiSales `/tenant/api/agent/v1/*`。
- Agent API 与 AiSales 使用同一业务配置真源，不建设第二套配置库。
- Token 原文只显示一次，服务端只保存 SHA-256 哈希。
- Token、plan、change 使用 AiSales 同一 schema 内的 `tenant_agent_*` 工作流表，审计复用 `tenant_audit_events`。
- 错误输出会截断并脱敏 Token、Secret、webhook 地址和服务端 `input`。
- plan 过期、revision 冲突或核验失败时必须停下并重新读取真实状态，不得改用数据库直写绕过。

## 返回码

| 返回码 | 含义 | 建议 |
| --- | --- | --- |
| `0` | 成功 | 继续下一阶段 |
| `1` | 网络或服务端错误 | 检查连接和服务状态 |
| `2` | 参数或 manifest 错误 | 修正输入后重新 preview |
| `3` | Token 无效、过期或权限不足 | 轮换 Token 或补充最小必要权限 |
| `4` | plan 过期、revision 或幂等冲突 | 重新读取配置并生成 plan |
| `5` | verify 或 rollback verify 不匹配 | 停止扩展操作，检查实际配置 |

## 开发与验收

### 从源码构建

要求 Python 3.10 或更高版本：

```powershell
python -m pip wheel . --no-deps --wheel-dir dist
python -m pip install --user --force-reinstall `
  .\dist\zigo_aisales_config-0.1.0-py3-none-any.whl
```

生产验收不得依赖 editable install。

### 安装并验证 Skill

```powershell
powershell -File .\scripts\install-skills.ps1 -HostName Codex
powershell -File .\scripts\install-skills.ps1 -HostName OpenClaw

powershell -File .\scripts\verify-hosts.ps1 `
  -HostName Codex `
  -CodexModel <当前账号支持的模型> `
  -RequireRuntime

powershell -File .\scripts\verify-hosts.ps1 `
  -HostName OpenClaw `
  -RequireRuntime
```

验证结果会区分 Skill 是否安装、文件哈希是否一致以及宿主运行时是否真正发现 Skill。

### 本地端到端验收

默认验收使用临时 SQLite。PostgreSQL 验收只接受本机 `127.0.0.1:15432` 的 `aisales_pg_test`，并在随机 schema 中执行完整闭环，结束后自动删除该 schema：

```powershell
$env:AISALES_TEST_POSTGRES_DSN = `
  "postgresql://<credentials>@127.0.0.1:15432/aisales_pg_test"

python scripts\acceptance_local.py `
  --postgres `
  --aisales-repo G:\Jo_AI\CodeX\AiSales
```

验收覆盖 `preview → plan → apply → verify → rollback`，成功时输出 `LOCAL_ACCEPTANCE_OK`。DSN 不要提交到仓库或写入共享日志。

## 项目边界

这个仓库提供面向 Agent 的 CLI、Python 客户端、Skill 和本地验收工具。真正的配置校验、权限控制、工作流记录、业务配置写入与审计由 AiSales 服务端负责。

因此：

- 本仓库可独立安装，但不能脱离 AiSales Agent API 单独完成业务配置。
- 本地 SQLite 和测试 PostgreSQL 仅用于自动化验收，不是生产配置存储。
- 生产启用前仍需单独验证 AiSales readiness、API 路由、工作流表、灰度 Token 和审计记录。
