# AI销冠配置助手完整使用教程

这份教程写给租户管理员和日常运营人员。目标是让你用一句话完成安装，用自然语言让 Agent 检查或调整销售配置，同时保留“改了什么、谁确认、结果是否生效、如何恢复”的证据链。

## 使用前准备

你需要：

- Python 3.10 或更高版本；
- 能访问 GitHub Release 和你的 AiSales 服务；
- AI销冠租户管理员权限，用于创建专用 Agent Token；
- Codex、OpenClaw、WorkBuddy 等能够执行本机 CLI 的 Agent 宿主之一。

先分清三个版本状态：

| 状态 | 含义 |
| --- | --- |
| 公开 Release `v0.2.0` | 用户现在可下载并按固定 SHA256 验证的版本 |
| 仓库当前源码 | 可以用于开发验收，但可能尚无对应公开资产 |
| 线上 AiSales | 页面和 API 是否已部署的最终事实；不能由本仓库代码推断 |

`v0.2.0` 已提供 `configure`、私聊 Token stdin 自动保存和 Skill 安全更新。仓库后续未发布代码仍不能当作公开资产；每次安装以 [INSTALL.md](../INSTALL.md) 固定的 Release URL 和 SHA256 为准。

## 一键安装

把下面这句话发给 AI 助手：

> 请打开 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/INSTALL.md，严格按文档完成固定版本安装和 SHA256 校验。安装后先判断已发布 CLI 是否支持 configure：仅当支持、且我明确选择在当前私聊发送 Token 时，才可接收 Token，并通过 zigo-aisales configure 的非 TTY stdin 配置；不得回显、不得放入命令行参数、不得写入日志。若不支持 configure，或我不接受聊天记录保留凭据的风险，请改为指导我使用宿主 Secret 或交互式无回显配置。最后只执行 capabilities 和 accounts。

安装器会：

1. 检查 Python、pip 和下载工具；
2. 只从固定的 GitHub Release 地址下载；
3. 同时校验文档固定哈希、`SHA256SUMS.txt` 和文件实际哈希；
4. 以当前用户身份安装，不使用管理员、`root` 或 `sudo`；
5. 检测到 OpenClaw 时安装已校验的 Skill，并保留旧 Skill 备份；
6. 最多执行 `capabilities` 和 `accounts` 两个只读验收命令。

任一校验失败都应停止。不要允许 Agent 临时更换镜像、tag、分支或下载源“继续试试”。

## 手工安装当前公开版

最完整的 Windows、macOS 和 Linux 命令见 [INSTALL.md](../INSTALL.md)。以下是人工操作的最短说明。

当前固定资产：

- Wheel：`zigo_aisales_config-0.2.0-py3-none-any.whl`
- OpenClaw Skill：`zigo-aisales-config-skill-v0.2.0.zip`
- 制品源提交：`fcefeadb35591ff326a0a9b2d8f4f0b5941807cc`
- Wheel SHA256：`6a499fe7a28f4ca471b26f1a9b3ba5e4138d1c1090c4c52c72f2a390021580fc`
- Skill SHA256：`b9ce1d3ad59fb35e2d15588da5626a4ffb5edbf14ee1211967d769ef242b4f95`

macOS / Linux 示例：

```bash
curl -fLO https://github.com/qw0258/zigo-aisales-config/releases/download/v0.2.0/zigo_aisales_config-0.2.0-py3-none-any.whl
printf '%s  %s\n' \
  6a499fe7a28f4ca471b26f1a9b3ba5e4138d1c1090c4c52c72f2a390021580fc \
  zigo_aisales_config-0.2.0-py3-none-any.whl | sha256sum --check --strict
python3 -m pip install --user --upgrade ./zigo_aisales_config-0.2.0-py3-none-any.whl
python3 -c "from importlib.metadata import version; print(version('zigo-aisales-config'))"
```

macOS 没有 `sha256sum` 时使用：

```bash
shasum -a 256 zigo_aisales_config-0.2.0-py3-none-any.whl
```

Windows PowerShell 示例：

```powershell
Invoke-WebRequest `
  https://github.com/qw0258/zigo-aisales-config/releases/download/v0.2.0/zigo_aisales_config-0.2.0-py3-none-any.whl `
  -OutFile zigo_aisales_config-0.2.0-py3-none-any.whl
(Get-FileHash .\zigo_aisales_config-0.2.0-py3-none-any.whl -Algorithm SHA256).Hash.ToLowerInvariant()
python -m pip install --user --upgrade .\zigo_aisales_config-0.2.0-py3-none-any.whl
python -c "from importlib.metadata import version; print(version('zigo-aisales-config'))"
```

确认输出哈希与上方固定值完全一致后才执行安装。只对文件算哈希、却不与本文和 Release 清单交叉验证，不算完整验收。

## 创建 Token

租户管理员登录 [AI销冠后台](https://u.aixiaoguan.net/)，进入“配置助手”：

1. 填写一个能识别宿主或用途的名称，例如“运营 Codex”；
2. 只需要查看时选“仅查看”；需要修改时才选“配置管理”；
3. 素材上传不可由配置回滚，不需要时不要授权；
4. 有效期默认选择 90 天，也可以选择 365 天（一年）；
5. 创建后立即保存完整 Token，因为页面关闭后不能再次查看。

90 天是安全与维护成本之间的默认平衡；365 天减少频繁轮换，但泄露后的有效窗口更长。共享电脑、外包协作或高权限 Token 不建议为了省事选择一年。

当前服务端请求契约是 `name`、`scopes`、`expires_in_days`，默认 90 天、最长 365 天。提供 90 / 365 天选项的新版后台页面目前属于 AiSales 主仓库待发布变更；如果线上页面仍显示旧选项，以线上实际能力为准，不要用浏览器或数据库绕过页面。

## 配置 Token：三种路径

### A. 宿主 Secret（推荐）

把 `ZIGO_AISALES_AGENT_TOKEN` 保存到 Codex、OpenClaw 或 WorkBuddy 提供的 Secret 管理入口，把 `ZIGO_AISALES_BASE_URL` 设为 `https://v.aixiaoguan.net`。这种方式不会让 Token 进入聊天正文。

### B. 人工交互式无回显

```bash
zigo-aisales --base-url https://v.aixiaoguan.net configure
```

CLI 使用无回显输入读取 Token，并保存到当前用户的私有凭据文件：

- Linux：`$XDG_CONFIG_HOME/zigo-aisales/credentials.json`，未设置时为 `~/.config/zigo-aisales/credentials.json`；
- macOS：用户的 `Library/Application Support` 下；
- Windows：用户的 `APPDATA` 下。

POSIX 系统的凭据文件权限强制为 `0600`，目录尽量为 `0700`；无法落实文件私有权限时 CLI 拒绝保存。环境变量优先于保存的凭据，显式 `--base-url` 又优先于保存的地址。

### C. 私聊 Token 后由 Agent 自动配置

这条路径更省事，但不是“Token 不留痕”：聊天正文和宿主工具审计可能保留凭据。只能在你确认这是私聊、接受记录保留风险、且已安装 CLI 的 `--help` 明确包含 `configure` 后使用。

你可以发送：

> 我明确选择在当前私聊发送 Token，并接受聊天记录会保留凭据的风险。请不要回显、转贴或总结 Token，不要把它放入命令行参数、shell 文本、日志、文件名或错误信息；请启动 `zigo-aisales --base-url https://v.aixiaoguan.net configure --token-stdin`，再通过宿主工具 API 把下一行 Token 直接写入该进程的非 TTY stdin。配置成功后只执行 `zigo-aisales capabilities` 和 `zigo-aisales accounts`，只报告状态和账号数量。Token：`<TOKEN>`

Agent 必须遵守：

- 只能通过工具 API 直接写进已启动进程的 stdin；不得使用 `echo <TOKEN> | ...`、here-doc、命令替换或任何包含 Token 的 shell 命令；
- 不得回显、复述、总结或在最终报告展示 Token；不得开启 shell tracing；
- 不得把 Token 写入 Agent 自建脚本、临时文件或应用日志；
- `configure` 必须拒绝 TTY 上的 `--token-stdin`，避免终端回显；
- 保存成功后只运行 `capabilities` 和 `accounts`；不能顺便读取或修改业务配置；
- 任务结束后提醒用户：聊天记录已经包含凭据，应按实际风险在后台撤销并创建新 Token。

如果 `zigo-aisales --help` 没有 `configure`，说明仍是旧版；Agent 必须拒绝接收或保存 Token，改走路径 A。不要从聊天复制 Token 到临时环境变量来模拟 `configure`。

## 首次验收

按顺序执行：

```bash
zigo-aisales capabilities
zigo-aisales accounts
```

验收通过需要同时满足：

- `capabilities` 成功，返回服务端真实 API 版本、资源、Token scopes 和工作流；
- `accounts` 成功，返回的可见账号数量和范围符合管理员预期；
- 输出、命令历史和日志中没有完整 Token；
- 安装阶段没有执行 `get`、`preview`、`plan`、`apply`、`rollback` 或上传。

`capabilities` 失败时不要继续 `accounts`。401 / 403 通常意味着 Token 缺失、过期或权限不足，不要通过打印环境变量排查。

## 常用只读流程

先查询账号，再使用返回的 `account_id`：

```bash
zigo-aisales accounts
zigo-aisales get direct_prompt --scope account --account-id 12
zigo-aisales get follow_up_rules --scope tenant
zigo-aisales media-list
```

常见资源包括：

- `direct_prompt`、`follow_up_prompt`、`follow_up_rules`；
- `notification_config`；
- `sales_script_settings`、`sales_script_template`；
- `media_rules`、媒体资产；
- `friend_welcome_opening`。

不要仅凭这份列表假设线上已经支持；每次会话先以 `capabilities` 返回为准。

## 常用写入流程

每个 manifest 只改一种资源。示例：让账号恢复继承租户 Direct Prompt。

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

保存为 `change.yaml` 后：

```bash
zigo-aisales preview change.yaml
zigo-aisales plan change.yaml
zigo-aisales show-plan plan_xxx
zigo-aisales apply plan_xxx \
  --confirm "APPLY plan_xxx" \
  --idempotency-key ticket-20260812-001
zigo-aisales verify chg_xxx
```

请在确认前让 Agent 用人话回答四件事：改前是什么、改后是什么、影响哪些账号 / 通道、风险和 warnings 是什么。相同操作重试要复用幂等键；另一项新操作要使用新键。

若核验不匹配，先停止后续变更并报告实际值。只有用户明确确认后才执行：

```bash
zigo-aisales rollback chg_xxx \
  --confirm "ROLLBACK chg_xxx" \
  --reason "验收未通过"
```

更多 manifest 字段见 [Manifest reference](../skill/zigo-aisales-config/references/manifest-reference.md)。

## 使用技巧

- 先说业务目标和范围，例如“只检查 12 号账号的跟进规则是否会漏掉上午新客”，不要一上来要求全租户写入。
- 先只读、再预演、最后写入。`preview` 的意义是提前发现格式、权限和范围问题，不是多余步骤。
- 租户级变更影响面更大；能用账号级 override 验证的改动，先做小范围验证。
- 把变更工单号放进幂等键，便于审计，但不要包含客户隐私或 Token。
- `verify` 成功只证明配置与计划一致，不自动证明销售转化变好；还要观察真实客户对话和业务指标。
- 素材上传与配置写入分开确认。上传后的文件不会因 rollback 自动删除。
- 一次让 Agent 处理一个清晰目标，输出只保留改变决策的差异、风险和验收结果。

## 升级与回滚

### 当前 `v0.2.0`

升级前先记录当前版本：

```bash
python3 -c "from importlib.metadata import version; print(version('zigo-aisales-config'))"
```

只安装 GitHub Release 中真实存在、且 SHA256 已在 [INSTALL.md](../INSTALL.md) 固定的新资产。不要把 `main` 分支、草稿版本号或尚未上传的文件当成可下载 Release。

需要回退 CLI 时，重新下载、校验并强制安装上一已知良好 wheel：

```bash
python3 -m pip install --user --force-reinstall ./zigo_aisales_config-0.1.0-py3-none-any.whl
```

OpenClaw Skill 安装器替换旧目录前会创建备份。需要回退时，先结束当前 Agent 会话，再人工把备份目录恢复为 `~/.openclaw/skills/zigo-aisales-config`，重新启动宿主并验证 `openclaw skills info zigo-aisales-config`。

### Skill 自动更新

当前命令为：

```bash
zigo-aisales skill-update --host auto
```

Skill 每次被调用前会做一次轻量 Release 检查。只有版本号不高于当前 CLI，且 `SHA256SUMS.txt`、ZIP 实际 SHA256、压缩包路径安全和内容版本全部一致时才原子替换；如果新 Skill 需要更新的 CLI，会保留当前 Skill 并提示先升级 CLI。下载、校验、解压或替换任一失败也都会保留当前可用 Skill，并继续当前任务。成功更新不会热替换本会话已经加载的 `SKILL.md`，新版本从下一次新会话生效。

## 从当前源码验收未发布改动

这部分只适合开发者，不替代公网 Release：

```bash
git clone https://github.com/qw0258/zigo-aisales-config.git
cd zigo-aisales-config
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m pytest -q
zigo-aisales --help
```

只有 `--help` 实际列出 `configure` / `skill-update`，相关定向测试通过，才可在这个开发环境验收对应命令。不要对客户声称源码测试等同于已发布或已上线。

## FAQ 与排障

### 可以把 Token 直接发给 Agent 吗？

可以，但仅限正式发布支持 `configure --token-stdin` 的版本、私聊、用户明确同意，而且聊天和工具审计可能长期保留凭据。更推荐宿主 Secret 或人工无回显输入。发过聊天后应根据风险撤销并轮换。

### 为什么旧版 `v0.1.0` 不能帮我自动保存聊天里的 Token？

因为它还没有私有凭据文件和 stdin 配置命令。把 Token 临时塞进 shell、命令参数或脚本会扩大泄露面，所以安装器必须停下并指导你用宿主 Secret。

### 页面为什么没有 365 天选项？

服务端支持最长 365 天，但新版页面仍需独立合并、发布和上线。以当前线上页面为准；不要绕过页面。可先使用可选期限，页面上线后轮换为一年 Token。

### `zigo-aisales: command not found`

用户级脚本目录可能不在当前 `PATH`。运行 `python3 -m site --user-base`，把其 `bin`（Windows 为 `Scripts`）仅加入当前进程 `PATH`，或重新打开终端。不要为了省事改成管理员安装。

### `capabilities` 返回 401 / 403

检查 Token 是否已配置、过期、撤销，权限是否包含 `config:read`，以及 Token 是否属于目标租户。不要执行 `env`、`set`、`echo` 或读取凭据文件来“确认值”。无法判断时直接在后台创建新 Token并撤销旧 Token。

### 连接失败或提示必须使用 HTTPS

生产地址必须为 HTTPS，且 URL 不能包含用户名和密码。检查 `ZIGO_AISALES_BASE_URL` 是否正确；HTTP 只允许 `localhost` / `127.0.0.1` 本地验收。

### `plan` 过期或 revision 冲突

重新 `get` 当前配置，再执行 `preview` 和 `plan`。不要复用过期计划，也不要直写数据库绕过冲突保护。

### `verify` 返回不匹配或退出码 5

停止扩大操作，记录计划目标和实际值。先判断是否有并发变更，再决定重新计划或请求用户确认回滚；不得宣称变更成功。

### Skill 自动更新失败会不会把当前版本弄坏？

`v0.2.0` 会先完整校验、再原子替换，失败保留当前版本。旧版 `v0.1.0` 没有自动更新能力，需先按固定 ZIP 和 SHA256 手工升级到 `v0.2.0`。

### 返回码怎么理解？

| 返回码 | 含义 | 下一步 |
| --- | --- | --- |
| `0` | 成功 | 继续下一阶段 |
| `1` | 网络或服务端错误 | 检查地址、网络和服务状态 |
| `2` | 参数或 manifest 错误 | 修正输入后重新 preview |
| `3` | Token 无效、过期或权限不足 | 轮换 Token 或补最小必要权限 |
| `4` | plan 过期、revision 或幂等冲突 | 重新读取并生成计划 |
| `5` | verify / rollback verify 不匹配 | 停止并检查实际配置 |

## 项目边界

本仓库提供 CLI、Python 客户端、Skill 和本地验收工具；真正的权限、校验、配置写入、工作流记录和审计由 AiSales 服务端负责。本地测试通过不等于线上已经发布，配置核验通过也不等于业务效果已经提升。

这次改动如何提升用户的感知价值：用户不仅知道“有哪些命令”，还知道怎样用最少步骤安全上线、怎样证明配置生效、怎样在失败时恢复，以及每种便利路径要承担什么凭据风险。
