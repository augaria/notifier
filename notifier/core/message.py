from enum import IntEnum
from dataclasses import dataclass, field
from typing import Any


class Level(IntEnum):
    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50


@dataclass
class Notification:
    title: str
    body: str
    level: Level = Level.INFO
    # Channel-specific overrides, e.g. extras={"wechat_data": {"usage": {"value": "123"}}}
    extras: dict[str, Any] = field(default_factory=dict)
