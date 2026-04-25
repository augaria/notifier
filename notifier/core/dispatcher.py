from .base import BaseNotifier, NotifyResult
from .config import BaseNotifierConfig
from .message import Notification

# Maps each Config class to its corresponding Notifier class.
# Populated via register() calls in notifier/channels/__init__.py
# and by third-party extensions.
_CONFIG_REGISTRY: dict[type[BaseNotifierConfig], type[BaseNotifier]] = {}


def register(
    config_cls: type[BaseNotifierConfig],
    notifier_cls: type[BaseNotifier],
) -> None:
    """
    Bind a config class to its notifier class.
    Call this once per channel, typically in channels/__init__.py.
    Third-party channels should call this in their own package's __init__.py.
    """
    _CONFIG_REGISTRY[config_cls] = notifier_cls


class NotificationDispatcher:
    def __init__(self, notifiers: list[BaseNotifier]) -> None:
        self._notifiers = notifiers

    @classmethod
    def from_configs(cls, configs: list[BaseNotifierConfig]) -> "NotificationDispatcher":
        """
        Build a dispatcher from a list of strongly-typed config objects.

        Example::

            dispatcher = NotificationDispatcher.from_configs([
                EmailConfig.from_dict(raw["email"]),
                WeChatConfig.from_dict(raw["wechat"]),
            ])
        """
        notifiers: list[BaseNotifier] = []
        for cfg in configs:
            notifier_cls = _CONFIG_REGISTRY.get(type(cfg))
            if notifier_cls is None:
                raise ValueError(
                    f"No notifier registered for config type '{type(cfg).__name__}'. "
                    "Make sure the corresponding channel package is imported."
                )
            notifiers.append(notifier_cls(cfg))
        return cls(notifiers)

    def notify(self, notification: Notification) -> list[NotifyResult]:
        """Send to all registered channels. Each channel applies its own min_level filter."""
        return [n.send(notification) for n in self._notifiers]

    def notify_channels(
        self,
        notification: Notification,
        channels: list[str],
    ) -> list[NotifyResult]:
        """Send only to the named channels (by channel_name)."""
        return [
            n.send(notification)
            for n in self._notifiers
            if n.channel_name in channels
        ]
