# Zigo AI销冠配置管家

让 Codex、OpenClaw、WorkBuddy 等 AI 助手通过统一 CLI 读取和调整 AiSales 租户配置。它的价值不只是“让 AI 改配置”，而是把每次变更放进 `预演 → 计划 → 人工确认 → 应用 → 核验 → 可选回滚` 的受控链路：配置更快，误改、越权和无法追溯的风险更低。

> Python 包和 Skill：`zigo-aisales-config`
>
> CLI：`zigo-aisales`
>
> 当前公开 Release：`v0.2.0`

## 先选一种开始方式

推荐把下面这句话发给 AI 助手：

> 请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，严格按文档完成固定版本安装和 SHA256 校验。安装后先判断已发布 CLI 是否支持 configure：仅当支持、且我明确选择在当前私聊发送 Token 时，才可接收 Token，并通过 zigo-aisales configure 的非 TTY stdin 配置；不得回显、不得放入命令行参数、不得写入日志。若不支持 configure，或我不接受聊天记录保留凭据的风险，请改为指导我使用宿主 Secret 或交互式无回显配置。最后只执行 capabilities 和 accounts。

安装器会固定下载并验证当前公开的 `v0.2.0`。它支持宿主 Secret、人工无回显输入，以及用户明确接受聊天留存风险后的 Agent stdin 代配；安装阶段仍只执行 `capabilities` 和 `accounts` 两个只读命令。

固定资产和校验步骤见 [INSTALL.md](INSTALL.md)。如果你希望自己操作，或想了解完整安全边界、Token 创建、常见读写流程和排障，请阅读 [完整使用教程](docs/USER_GUIDE.md)。

## 能帮你做什么

| 场景 | 能力 | 对业务的价值 |
| --- | --- | --- |
| 上线前检查 | 查询服务端能力、可见账号和当前有效配置 | 避免凭静态文档或错误账号做配置 |
| 修改配置 | 支持 Direct Prompt、跟进、通知、话术、素材规则、欢迎语 | 更快调整销售策略，减少人工配置成本 |
| 风险控制 | 写入前展示差异、影响范围、风险与警告 | 防止一处误改影响整个租户 |
| 闭环验收 | 应用后核验；必要时经确认回滚 | 变更结果可证明、问题可恢复 |
| Agent 协作 | CLI、Python 包和 Skill 使用同一服务契约 | 不同 AI 宿主获得一致操作体验 |

## 标准工作流

```mermaid
flowchart LR
    A["capabilities / accounts / get"] --> B["preview"]
    B --> C["plan"]
    C --> D{"用户精确确认"}
    D -->|确认| E["apply"]
    D -->|拒绝| X["停止，不写入"]
    E --> F["verify"]
    F -->|不符合预期| G{"用户确认回滚"}
    G -->|确认| H["rollback 后再次核验"]
```

AI 助手必须在 `apply` 前展示变更前后值、影响账号与通道、风险和警告。没有精确确认就停在 `plan`；核验失败时先报告真实状态，不得自行回滚。

## 5 分钟上手

### 1. 创建专用 Token

租户管理员登录 [AI销冠后台](https://u.aixiaoguan.net/)，进入“配置助手”创建 Token。默认有效期为 90 天，也可选 365 天（一年）；只查看时选择最小的只读权限，需要变更时再选择对应配置权限。完整 Token 只显示一次。

> 90 天 / 365 天的新版页面交互目前属于 AiSales 主仓库待发布变更；服务端接口已支持默认 90 天、最长 365 天。应以当前线上页面实际选项为准。

### 2. 安全配置连接

使用宿主 Secret 或环境变量：

```bash
export ZIGO_AISALES_BASE_URL='https://v.aixiaoguan.net'
export ZIGO_AISALES_AGENT_TOKEN='<后台创建的 Token>'
```

不要把真实 Token 提交到 Git、manifest、命令参数或日志。`v0.2.0` 起也可在交互式终端运行以下命令并无回显输入 Token：

```bash
zigo-aisales --base-url https://v.aixiaoguan.net configure
```

如果用户明确接受聊天记录会保留凭据的风险，Agent 才可接收私聊 Token，并通过工具 API 直接写入 `configure --token-stdin` 进程的非 TTY stdin。禁止把 Token 拼进 shell 命令、`echo` 管道或 here-doc。详见教程的[凭据配置](docs/USER_GUIDE.md#配置-token三种路径)。

### 3. 只读验收

```bash
zigo-aisales capabilities
zigo-aisales accounts
```

两条命令都成功，且 `accounts` 返回的账号范围符合预期，才算首次连接验收通过。安装器不得顺手执行任何写入命令。

### 4. 执行一次受控变更

```bash
zigo-aisales get direct_prompt --scope account --account-id 12
zigo-aisales preview change.yaml
zigo-aisales plan change.yaml
zigo-aisales show-plan plan_xxx
zigo-aisales apply plan_xxx --confirm "APPLY plan_xxx" --idempotency-key ticket-20260812-001
zigo-aisales verify chg_xxx
```

相同操作重试时复用同一个幂等键。`plan` 过期、revision 冲突或核验失败时重新读取真实状态，不得绕过 API 直写数据库。

必要时，经用户再次精确确认后回滚：

```bash
zigo-aisales rollback chg_xxx --confirm "ROLLBACK chg_xxx" --reason "验收未通过"
```

## 命令速查

| 命令 | 作用 | 是否写入业务配置 |
| --- | --- | --- |
| `capabilities` | 查询服务端实际能力 | 否 |
| `accounts` | 查询 Token 可见账号和通道 | 否 |
| `get` | 读取指定资源的有效配置 | 否 |
| `preview` | 校验 manifest 并预演差异 | 否 |
| `plan` / `show-plan` | 创建 / 查看有时效的变更计划 | 仅创建工作流记录 |
| `apply` | 应用已确认计划 | 是 |
| `verify` | 核验变更结果 | 否 |
| `rollback` | 回滚并核验指定变更 | 是 |
| `media-list` | 查询媒体资产 | 否 |
| `media-upload` | 上传已确认的媒体文件 | 是，文件创建不可由配置回滚 |
| `run` | 串联预演、计划、确认、应用和核验 | 确认后写入 |
| `configure` | 安全保存连接凭据 | 不改业务配置 |
| `skill-update` | 校验并原子更新 Skill | 不改业务配置 |

运行 `zigo-aisales --help` 或 `zigo-aisales <命令> --help`，以当前已安装版本的真实命令为准。

## 安全边界

- Token 自动限定所属租户；CLI 不接受 `tenant_id` 覆盖，也不提供 `--token` 或跳过确认的 `--yes`。
- 远程地址必须使用 HTTPS，URL 不能包含用户名或密码；HTTP 只允许 localhost 本地验收。
- 通知 webhook 地址和密钥只会脱敏返回，Agent 不得修改这些连接密钥。
- CLI/Skill 不负责代码发布、生产 SSH、数据库直写或平台级配置。
- 媒体上传是不可逆的文件创建动作，配置回滚不会删除已经上传的文件。

## 版本事实

| 状态 | 用户现在可以依赖的能力 |
| --- | --- |
| 已公开 `v0.2.0` | 固定资产与双重 SHA256 校验、CLI 受控读写、私有凭据保存、Skill 安全自动更新 |
| 上一版本 `v0.1.0` | 支持基础读写和固定版 Skill 安装，不支持 `configure` 或自动更新 |
| 仓库未发布源码 | 只能用于开发验收；不能当作公开资产或线上能力 |

升级与回滚不能只看仓库 `main`：必须以 GitHub Release 中真实存在并通过校验的资产为准。详细操作见[升级与回滚](docs/USER_GUIDE.md#升级与回滚)。

## 开发验证

要求 Python 3.10+：

```bash
python -m pip install -e .
python -m pytest -q
```

生产安装不得依赖 editable install。服务端契约、本地 SQLite / PostgreSQL 端到端验收和宿主 Skill 验收说明见[完整使用教程](docs/USER_GUIDE.md)。

这次改动如何提升用户的感知价值：用户能先看到“更快配置、降低误改、可验收可回滚”的业务收益，再按风险偏好选择最省事或更安全的安装路径，同时不会被未发布功能误导。
