# notifier

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

**English** · [简体中文](README.zh-CN.md)

A Python package for sending notifications through multiple channels when services encounter errors, warnings, or other events worth attention.

## Features

- Unified `Notification` message model with severity levels
- Per-channel level filtering — each channel ignores messages below its configured `min_level`
- Strongly-typed config objects, constructed from plain dicts (TOML / YAML / JSON / env vars — your choice)
- Pluggable channel registry — add new channels without modifying core code
- Built-in channels: **Email** (SMTP) and **WeChat** (Official Account template messages)

---

## Requirements

- Python 3.11+
- `requests` (for WeChat channel)

Install in editable mode:

```bash
pip install -e .
```

---

## Architecture

```
notifier/
├── core/
│   ├── message.py       # Level enum, Notification dataclass
│   ├── config.py        # BaseNotifierConfig (base for all channel configs)
│   ├── base.py          # BaseNotifier ABC, NotifyResult
│   └── dispatcher.py    # NotificationDispatcher, register()
└── channels/
    ├── email.py         # EmailConfig, EmailNotifier
    └── wechat.py        # WeChatConfig, WeChatNotifier
```

### Core abstractions

| Class | Role |
|---|---|
| `Level` | IntEnum: `DEBUG(10)` `INFO(20)` `WARNING(30)` `ERROR(40)` `CRITICAL(50)` |
| `Notification` | Message to be sent: `title`, `body`, `level`, `extras` |
| `BaseNotifierConfig` | Base dataclass for all channel configs; provides `from_dict()` |
| `BaseNotifier` | Abstract base for all channel implementations |
| `NotifyResult` | Return value of `send()`: `success`, `channel`, `error` |
| `NotificationDispatcher` | Holds a list of notifiers; routes `Notification` to all or named channels |

### Data flow

```
your config file (TOML/YAML/...)
        │
        ▼
XxxConfig.from_dict(raw_dict)      ← strongly typed, validated here
        │
        ▼
NotificationDispatcher.from_configs([cfg1, cfg2, ...])
        │
        ▼
dispatcher.notify(Notification(...))
        │
        ├─► EmailNotifier.send()    ← skipped if level < min_level or enabled=False
        └─► WeChatNotifier.send()   ← skipped if level < min_level or enabled=False
```

---

## Quick Start

```python
import tomllib
from notifier import (
    NotificationDispatcher, Notification, Level,
    EmailConfig, WeChatConfig,
)

# 1. Read your own config file
with open("myapp.toml", "rb") as f:
    raw = tomllib.load(f)

# 2. Build strongly-typed configs
configs = [
    EmailConfig.from_dict(raw["notifications"]["email"]),
    WeChatConfig.from_dict(raw["notifications"]["wechat"]),
]

# 3. Create dispatcher
dispatcher = NotificationDispatcher.from_configs(configs)

# 4. Send notifications
dispatcher.notify(Notification(
    level=Level.ERROR,
    title="Service Down",
    body="API server on :8080 is not responding",
))
```

### Send to specific channels only

```python
dispatcher.notify_channels(
    Notification(level=Level.WARNING, title="High Memory", body="RAM usage > 90%"),
    channels=["email"],
)
```

---

## Notification Model

```python
@dataclass
class Notification:
    title: str
    body:  str
    level: Level = Level.INFO
    extras: dict[str, Any] = field(default_factory=dict)
```

`extras` is a free-form dict for channel-specific overrides. See per-channel sections below for supported keys.

---

## Channel Reference

### Email (`EmailConfig`)

Sends plain-text email via SMTP with STARTTLS.

| Parameter | Type | Default | Required | Description |
|---|---|---|---|---|
| `smtp_server` | `str` | `""` | Yes | SMTP server hostname or IP |
| `email` | `str` | `""` | Yes | Sender address; also used as login username |
| `passkey` | `str` | `""` | Yes | SMTP login password / app password |
| `recipients` | `list[str]` | `[]` | No | Recipient addresses. If empty, sends to `email` (self-notification) |
| `min_level` | `Level` \| `str` | `Level.WARNING` | No | Messages below this level are silently skipped |
| `enabled` | `bool` | `True` | No | Set to `false` to disable this channel without removing config |

**Notes:**
- Port 25 with STARTTLS is used. To support port 465 (SSL) or 587, see [Extending channels](#extending-with-a-new-channel).
- `passkey` for Gmail / QQ Mail / etc. should be an app-specific password, not your account password.
- `min_level` accepts the enum value or a case-insensitive string: `"warning"`, `"ERROR"`, etc.

**Example config (TOML):**

```toml
[notifications.email]
smtp_server  = "smtp.example.com"
email        = "alerts@example.com"
passkey      = "<your-smtp-app-password>"
recipients   = ["ops@example.com", "dev@example.com"]
min_level    = "WARNING"
```

**Example config (Python dict):**

```python
EmailConfig.from_dict({
    "smtp_server": "smtp.example.com",
    "email": "alerts@example.com",
    "passkey": "<your-smtp-app-password>",
    "min_level": "warning",
})
```

---

### WeChat Official Account (`WeChatConfig`)

Sends a [template message](https://developers.weixin.qq.com/doc/offiaccount/Message_Management/Template_Message_Interface.html) to a WeChat user via the Official Account API. Requires a verified Official Account with template messaging enabled.

| Parameter | Type | Default | Required | Description |
|---|---|---|---|---|
| `app_id` | `str` | `""` | Yes | Official Account AppID |
| `app_secret` | `str` | `""` | Yes | Official Account AppSecret |
| `user_id` | `str` | `""` | Yes | Recipient's OpenID |
| `template_id` | `str` | `""` | Yes | ID of the message template configured in the Official Account backend |
| `token_cache_path` | `str` | `"/tmp/wechat_token.json"` | No | File path for caching the access token (avoids hitting the API rate limit) |
| `min_level` | `Level` \| `str` | `Level.WARNING` | No | Messages below this level are silently skipped |
| `enabled` | `bool` | `True` | No | Set to `false` to disable this channel without removing config |

**Template data mapping:**

By default the notifier maps `Notification` fields to template variables as follows:

```json
{
  "title":   { "value": "<notification.title>", "color": "<level color>" },
  "content": { "value": "<notification.body>",  "color": "#000000" }
}
```

Level colors: `DEBUG=#888888` · `INFO=#000000` · `WARNING=#FF8C00` · `ERROR=#FF0000` · `CRITICAL=#8B0000`

Your WeChat template must contain `{{title.DATA}}` and `{{content.DATA}}` variables for this default mapping to work.

**Custom template data** — if your template uses different variables, supply them via `extras["wechat_data"]`:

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

**Example config (TOML):**

```toml
[notifications.wechat]
app_id           = "<your-app-id>"
app_secret       = "<your-app-secret>"
user_id          = "<recipient-openid>"
template_id      = "<your-template-id>"
token_cache_path = "/var/run/wechat_token.json"
min_level        = "ERROR"
```

---

## Common Config Parameters

Both channels (and all future channels) inherit these from `BaseNotifierConfig`:

| Parameter | Type | Default | Description |
|---|---|---|---|
| `min_level` | `Level` \| `str` | `Level.WARNING` | Minimum severity level for this channel to send |
| `enabled` | `bool` | `True` | Master on/off switch for this channel |

### `from_dict()` behavior

All config classes expose `from_dict(d: dict)`:

- **Unknown keys are silently ignored** — you can pass your full config block without pre-filtering
- **`min_level` accepts a string** — `"warning"` / `"WARNING"` / `"Warning"` all work
- **Missing optional fields use their defaults** — only truly required fields will raise `TypeError` if absent

---

## Extending with a New Channel

1. Create `notifier/channels/slack.py`:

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

2. Register it (add to `notifier/channels/__init__.py` or call from your own code):

```python
from notifier import register
from notifier.channels.slack import SlackConfig, SlackNotifier

register(SlackConfig, SlackNotifier)
```

3. Use it:

```python
dispatcher = NotificationDispatcher.from_configs([
    EmailConfig.from_dict(raw["email"]),
    SlackConfig.from_dict(raw["slack"]),
])
```

No changes to core code required.

---

## Contributing

Issues and pull requests are welcome. For larger changes, please open an issue first to discuss what you would like to change.

## License

[MIT](LICENSE)
