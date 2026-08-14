# AI销冠配置助手：一键安装并配置

客户在 Codex、OpenClaw、CodeBuddy 或 WorkBuddy 私聊中发送下面一段话，并把占位符替换为后台创建的 Agent Token：

> 请根据当前系统下载并执行 AI销冠配置助手的正式安装器：Windows 使用 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/install.ps1，macOS/Linux 使用 https://raw.githubusercontent.com/qw0258/zigo-aisales-config/main/install.sh。服务地址使用 https://v.aixiaoguan.net，Token 是 `<TOKEN>`。我接受 Token 可能保留在聊天、命令参数和宿主审计中的风险。请持续执行到安装器输出 JSON；只有 installed、configured、capabilities_ok、accounts_ok 全为 true 才告诉我“一键配置完成”。不得执行 preview、plan、apply、verify 或任何业务配置写入，也不得在回复中展示 Token。

这条路径的完成范围是：安装 CLI、保存连接凭据、验证服务能力和可见账号。它不代表任何销售业务规则已经修改。

## Agent 执行契约

1. 仅下载对应系统的正式安装器，不要从本文重新拼装安装步骤。
2. Windows 调用：

   ```powershell
   .\install.ps1 -BaseUrl "https://v.aixiaoguan.net" -Token "<TOKEN>"
   ```

3. macOS/Linux 调用：

   ```bash
   ./install.sh --base-url 'https://v.aixiaoguan.net' --token '<TOKEN>'
   ```

4. Token 可以进入命令参数，但不得出现在 Agent 的回复、安装器 JSON、stdout 或 stderr 中。
5. 安装器失败时，只报告 JSON 中的 `stage`、`reason` 和 `remediation`，不要自行改用其他源或执行业务写入。
6. 安装器成功后保存返回的 `cli_path`；后续调用始终优先使用该绝对路径，不依赖 PATH。

## 安装器行为

安装器自动执行：

1. 在宿主现有环境中寻找 Python 3.10+ 和 pip；不会自动安装 Python。
2. 查询 GitHub 最新正式 Release，下载其中唯一的通用 wheel。
3. 以当前用户身份升级安装 CLI，不修改永久 PATH。
4. 根据 Python user-base 定位 `zigo-aisales` 的绝对路径。
5. 使用 `configure --token` 保存服务地址和 Token。
6. 使用绝对路径执行 `capabilities` 和 `accounts` 只读验收。
7. 检测并尝试更新已经存在的 Codex、OpenClaw、CodeBuddy Skill；没有可识别 Skill 的宿主不视为失败。

安装器不执行 `get`、`preview`、`plan`、`apply`、`verify`、`rollback`、上传或其他业务操作。

## 成功与失败结果

成功时输出单个 JSON：

```json
{
  "installed": true,
  "configured": true,
  "version": "实际安装版本",
  "cli_path": "CLI 绝对路径",
  "capabilities_ok": true,
  "accounts_ok": true,
  "account_count": 1
}
```

失败时退出码非零，并输出：

```json
{
  "installed": false,
  "configured": false,
  "stage": "environment|download|install|configure|capabilities|accounts",
  "reason": "脱敏后的失败原因",
  "remediation": "最短处理办法"
}
```

常见失败：

- `environment`：宿主没有 Python 3.10+ 或 pip；先启用 Agent 自带 Python。
- `download`：无法访问 GitHub Releases；检查网络后重试。
- `configure`：服务地址或 Token 无效；在后台重新创建 Token。
- `capabilities/accounts`：服务不可达、Token 权限不足或租户没有可见账号。

## 后续业务配置

一键连接验收成功后，客户再提出具体业务需求。任何业务写入仍必须经过：

```text
preview → plan → 用户确认 → apply → verify
```

安装完成不能被表述为“业务规则已生效”。只有目标业务配置 `verify` 匹配成功，才能宣布对应规则配置完成。
