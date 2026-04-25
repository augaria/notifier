from abc import ABC, abstractmethod
from dataclasses import dataclass

from .config import BaseNotifierConfig
from .message import Notification


@dataclass
class NotifyResult:
    success: bool
    channel: str
    error: str | None = None


class BaseNotifier(ABC):
    # Subclasses must declare a unique channel name, e.g. channel_name = "email"
    channel_name: str

    def __init__(self, config: BaseNotifierConfig) -> None:
        self.config = config

    def send(self, notification: Notification) -> NotifyResult:
        """
        Public entry point. Applies common gates (enabled, min_level) before
        delegating to the channel-specific _send() implementation.
        """
        if not self.config.enabled:
            return NotifyResult(success=True, channel=self.channel_name)
        if notification.level < self.config.min_level:
            return NotifyResult(success=True, channel=self.channel_name)
        return self._send(notification)

    @abstractmethod
    def _send(self, notification: Notification) -> NotifyResult:
        """Channel-specific send logic. Called only when gates pass."""
        ...
