# Manifest reference

固定外层：

```json
{
  "api_version": "zigo.aisales/v1",
  "kind": "TenantConfigChange",
  "resource": "direct_prompt",
  "target": {"scope": "tenant"},
  "state": "present",
  "spec": {}
}
```

`target.scope` 为 `tenant` 或 `account`。`account` 必须提供来自 `accounts` 命令的 `account_id`。每个 manifest 只修改一种资源。

## Direct Prompt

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

## Follow-up rules

```json
{
  "api_version": "zigo.aisales/v1",
  "kind": "TenantConfigChange",
  "resource": "follow_up_rules",
  "target": {"scope": "tenant"},
  "state": "present",
  "spec": {
    "rules": [{
      "rule_id": "day-1",
      "steps": [{"delay_value": 1, "delay_unit": "day", "reply_mode": "llm"}],
      "max_attempts": 1,
      "enabled": true
    }]
  }
}
```

## Sales task notification

`notification_config` 支持主仓库当前的销售任务通知开关。Agent API v1 不读取或修改 `webhook_url`、`webhook_secret`；下面只改开关，保留后台已经配置的连接信息。

```json
{
  "api_version": "zigo.aisales/v1",
  "kind": "TenantConfigChange",
  "resource": "notification_config",
  "target": {"scope": "tenant"},
  "state": "present",
  "spec": {"sales_task_notification_enabled": true}
}
```

## Sales script template

WeCom 和 GeWe 的 step 类型不同。不要把 GeWe XML step 转成 WeCom 字段；让 preview 返回明确错误。

```json
{
  "api_version": "zigo.aisales/v1",
  "kind": "TenantConfigChange",
  "resource": "sales_script_template",
  "target": {"scope": "tenant"},
  "state": "present",
  "spec": {
    "channel_type": "wecom",
    "template_key": "consultation_intro",
    "name": "咨询开场",
    "enabled": true,
    "steps": [{"type": "text", "content": "您好，我来帮您梳理需求。"}]
  }
}
```

## 删除或恢复继承

`sales_script_template` 使用 `state: absent` 删除模板。账号级 override 使用 `state: absent` 恢复租户继承。租户默认配置不能使用 `absent`。
