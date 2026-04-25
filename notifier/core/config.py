from dataclasses import dataclass, fields
from typing import Self

from .message import Level


@dataclass
class BaseNotifierConfig:
    min_level: Level = Level.WARNING
    enabled: bool = True

    @classmethod
    def from_dict(cls, d: dict) -> Self:
        """
        Construct a config from a dict (e.g. parsed from TOML/YAML/JSON).
        Unknown keys are silently ignored so callers don't need to pre-filter.
        The min_level field accepts either a Level enum value or a string name
        such as "WARNING" or "warning".
        """
        known = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in d.items() if k in known}
        if "min_level" in filtered and isinstance(filtered["min_level"], str):
            filtered["min_level"] = Level[filtered["min_level"].upper()]
        return cls(**filtered)
