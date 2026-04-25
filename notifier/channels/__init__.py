from ..core.dispatcher import register
from .email import EmailConfig, EmailNotifier
from .wechat import WeChatConfig, WeChatNotifier

register(EmailConfig, EmailNotifier)
register(WeChatConfig, WeChatNotifier)

__all__ = [
    "EmailConfig",
    "EmailNotifier",
    "WeChatConfig",
    "WeChatNotifier",
]
