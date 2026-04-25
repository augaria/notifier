# Import channels to trigger register() calls before anything else uses the dispatcher.
from . import channels  # noqa: F401
from .channels import EmailConfig, EmailNotifier, WeChatConfig, WeChatNotifier
from .core import (
    BaseNotifier,
    BaseNotifierConfig,
    Level,
    Notification,
    NotificationDispatcher,
    NotifyResult,
    register,
)

__all__ = [
    # Core
    "BaseNotifier",
    "BaseNotifierConfig",
    "Level",
    "Notification",
    "NotificationDispatcher",
    "NotifyResult",
    "register",
    # Built-in channels
    "EmailConfig",
    "EmailNotifier",
    "WeChatConfig",
    "WeChatNotifier",
]
