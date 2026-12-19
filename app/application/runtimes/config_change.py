from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ConfigChange:
    """The configuration the worker reported from ``at`` on."""

    at: datetime
    config: dict
