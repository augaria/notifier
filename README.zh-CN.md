# notifier

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

[English](README.md) · **简体中文**

一个 Python 通知分发库，用于在服务发生错误、告警或其他需要关注的事件时，通过多个渠道发送通知。

## 特性

- 统一的 `Notification` 消息模型，支持严重程度分级
- 按渠道独立过滤——每个渠道会忽略低于其 `min_level` 的消息
- 强类型配置对象，可由普通字典构造（TOML / YAML / JSON / 环境变量都行）
- 可插拔的渠道注册机制——新增渠道无需修改核心代码
- 内置渠道：**Email**（SMTP）与 **微信公众号**（模板消息）

---

## 环境要求

- Python 3.11+
- `requests`（微信渠道使用）

以可编辑模式安装：

```bash
pip install -e .
```

---

## 架构

```
notifier/
├── core/
│   ├── message.py       # Level 枚举、Notification 数据类
│   ├── config.py        # BaseNotifierConfig（所有渠道配置的基类）
│   ├── base.py          # BaseNotifier 抽象基类、NotifyResult
│   └── dispatcher.py    # NotificationDispatcher、register()
└── channels/
    ├── email.py         # EmailConfig、EmailNotifier
    └── wechat.py        # WeChatConfig、WeChatNotifier
```

### 核心抽象

| 类 | 作用 |
|---|---|
| `Level` | IntEnum：`DEBUG(10)` `INFO(20)` `WARNING(30)` `ERROR(40)` `CRITICAL(50)` |
| `Notification` | 待发送的消息：`title`、`body`、`level`、`extras` |
| `BaseNotifierConfig` | 所有渠道配置的基类；提供 `from_dict()` |
| `BaseNotifier` | 所有渠道实现的抽象基类 |
| `NotifyResult` | `send()` 的返回值：`success`、`channel`、`error` |
| `NotificationDispatcher` | 持有一组通知器；将 `Notification` 路由到所有或指定的渠道 |

### 数据流

```
你的配置文件（TOML/YAML/...）
        │
        ▼
XxxConfig.from_dict(raw_dict)      ← 在此处完成强类型校验
        │
        ▼
NotificationDispatcher.from_configs([cfg1, cfg2, ...])
        │
        ▼
dispatcher.notify(Notification(...))
        │
        ├─► EmailNotifier.send()    ← level < min_level 或 enabled=False 时跳过
        └─► WeChatNotifier.send()   ← level < min_level 或 enabled=False 时跳过
```

---

## 快速开始

```python
import tomllib
from notifier import (
    NotificationDispatcher, Notification, Level,
    EmailConfig, WeChatConfig,
)

# 1. 读取你自己的配置文件
with open("myapp.toml", "rb") as f:
    raw = tomllib.load(f)

# 2. 构造强类型配置
configs = [
    EmailConfig.from_dict(raw["notifications"]["email"]),
    WeChatConfig.from_dict(raw["notifications"]["wechat"]),
]

# 3. 创建分发器
dispatcher = NotificationDispatcher.from_configs(configs)

# 4. 发送通知
dispatcher.notify(Notification(
    level=Level.ERROR,
    title="Service Down",
    body="API server on :8080 is not responding",
))
```

### 仅向指定渠道发送

```python
dispatcher.notify_channels(
    Notification(level=Level.WARNING, title="High Memory", body="RAM usage > 90%"),
    channels=["email"],
)
```

---

## 通知模型

```python
@dataclass
class Notification:
    title: str
    body:  str
    level: Level = Level.INFO
    extras: dict[str, Any] = field(default_factory=dict)
```

`extras` 是一个自由形式的字典，用于传递渠道相关的覆盖参数。各渠道支持的键见下文。

---

## 渠道参考

### Email（`EmailConfig`）

通过 SMTP + STARTTLS 发送纯文本邮件。

| 参数 | 类型 | 默认值 | 必填 | 说明 |
|---|---|---|---|---|
| `smtp_server` | `str` | `""` | 是 | SMTP 服务器主机名或 IP |
| `email` | `str` | `""` | 是 | 发件人地址，同时作为登录用户名 |
| `passkey` | `str` | `""` | 是 | SMTP 登录密码 / 应用专用密码 |
| `recipients` | `list[str]` | `[]` | 否 | 收件人列表。为空时发送给 `email` 自身（自我通知） |
| `min_level` | `Level` \| `str` | `Level.WARNING` | 否 | 低于该级别的消息会被静默忽略 |
| `enabled` | `bool` | `True` | 否 | 设为 `false` 即可在保留配置的同时禁用该渠道 |

**说明：**
- 默认使用 25 端口 + STARTTLS。如需支持 465（SSL）或 587 端口，可参照[扩展新渠道](#扩展新渠道)实现。
- Gmail / QQ 邮箱等的 `passkey` 应使用应用专用密码，而不是账号密码。
- `min_level` 接受枚举值或不区分大小写的字符串：`"warning"`、`"ERROR"` 等都可以。

**示例配置（TOML）：**

```toml
[notifications.email]
smtp_server  = "smtp.example.com"
email        = "alerts@example.com"
passkey      = "<你的SMTP应用密码>"
recipients   = ["ops@example.com", "dev@example.com"]
min_level    = "WARNING"
```

**示例配置（Python dict）：**

```python
EmailConfig.from_dict({
    "smtp_server": "smtp.example.com",
    "email": "alerts@example.com",
    "passkey": "<你的SMTP应用密码>",
    "min_level": "warning",
})
```

---

### 微信公众号（`WeChatConfig`）

通过公众号 API 向用户发送[模板消息](https://developers.weixin.qq.com/doc/offiaccount/Message_Management/Template_Message_Interface.html)。需要一个已认证、并已开通模板消息能力的公众号。

| 参数 | 类型 | 默认值 | 必填 | 说明 |
|---|---|---|---|---|
| `app_id` | `str` | `""` | 是 | 公众号 AppID |
| `app_secret` | `str` | `""` | 是 | 公众号 AppSecret |
| `user_id` | `str` | `""` | 是 | 接收消息的用户 OpenID |
| `template_id` | `str` | `""` | 是 | 在公众号后台配置的模板 ID |
| `token_cache_path` | `str` | `"/tmp/wechat_token.json"` | 否 | access_token 的缓存文件路径（避免触发接口频率限制） |
| `min_level` | `Level` \| `str` | `Level.WARNING` | 否 | 低于该级别的消息会被静默忽略 |
| `enabled` | `bool` | `True` | 否 | 设为 `false` 即可在保留配置的同时禁用该渠道 |

**模板数据映射：**

默认情况下，notifier 会按下面的方式把 `Notification` 字段映射到模板变量：

```json
{
  "title":   { "value": "<notification.title>", "color": "<级别对应颜色>" },
  "content": { "value": "<notification.body>",  "color": "#000000" }
}
```

级别颜色：`DEBUG=#888888` · `INFO=#000000` · `WARNING=#FF8C00` · `ERROR=#FF0000` · `CRITICAL=#8B0000`

要让默认映射生效，你的微信模板需要包含 `{{title.DATA}}` 和 `{{content.DATA}}` 两个变量。

**自定义模板数据**——如果你的模板使用了别的变量名，可以通过 `extras["wechat_data"]` 传入：

```python
dispatcher.notify(Notification(
    level=Level.WARNING,
    title="High Traffic",
    body="...",
    extras={
        "wechat_data": {
            "usage": {"value": "123.45", "color": "#FF8C00"},
            "threshold": {"value": "100", "color": "#000000"},
        }
    },
))
```

**示例配置（TOML）：**

```toml
[notifications.wechat]
app_id           = "<你的AppID>"
app_secret       = "<你的AppSecret>"
user_id          = "<接收者的OpenID>"
template_id      = "<你的模板ID>"
token_cache_path = "/var/run/wechat_token.json"
min_level        = "ERROR"
```

---

## 通用配置参数

所有渠道（包括将来扩展的渠道）都从 `BaseNotifierConfig` 继承下面两个字段：

| 参数 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `min_level` | `Level` \| `str` | `Level.WARNING` | 该渠道允许发送的最低严重级别 |
| `enabled` | `bool` | `True` | 该渠道的总开关 |

### `from_dict()` 行为

所有 Config 类都提供 `from_dict(d: dict)` 方法：

- **未知字段会被静默忽略**——你可以直接传整段配置，无需预先过滤
- **`min_level` 接受字符串**——`"warning"` / `"WARNING"` / `"Warning"` 都可以
- **缺失的可选字段使用默认值**——只有真正必填的字段缺失时才会抛 `TypeError`

---

## 扩展新渠道

1. 新建 `notifier/channels/slack.py`：

```python
from dataclasses import dataclass
from ..core.base import BaseNotifier, NotifyResult
from ..core.config import BaseNotifierConfig
from ..core.message import Notification
import requests

@dataclass
class SlackConfig(BaseNotifierConfig):
    webhook_url: str = ""

class SlackNotifier(BaseNotifier):
    channel_name = "slack"

    def __init__(self, config: SlackConfig) -> None:
        super().__init__(config)
        self.cfg = config

    def _send(self, notification: Notification) -> NotifyResult:
        try:
            requests.post(self.cfg.webhook_url, json={
                "text": f"*{notification.title}*\n{notification.body}"
            }, timeout=10)
            return NotifyResult(success=True, channel=self.channel_name)
        except Exception as exc:
            return NotifyResult(success=False, channel=self.channel_name, error=str(exc))
```

2. 注册（写到 `notifier/channels/__init__.py` 或在你自己的代码里调用都行）：

```python
from notifier import register
from notifier.channels.slack import SlackConfig, SlackNotifier

register(SlackConfig, SlackNotifier)
```

3. 使用：

```python
dispatcher = NotificationDispatcher.from_configs([
    EmailConfig.from_dict(raw["email"]),
    SlackConfig.from_dict(raw["slack"]),
])
```

整个过程无需修改核心代码。

---

## 参与贡献

欢迎提 Issue 和 Pull Request。涉及较大改动时，请先开 Issue 讨论改动方向。

## 许可证

[MIT](LICENSE)
