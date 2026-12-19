from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ConfigChange:
    """A worker's settings changed at ``at`` on ``host``: what changed, as
    "jobs at once 1 → 2"."""

    at: datetime
    host: str
    changes: tuple[str, ...]

    @property
    def text(self) -> str:
        where = f"{self.host}: " if self.host else ""
        return where + "; ".join(self.changes)
