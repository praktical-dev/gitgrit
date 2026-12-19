from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class WorkerChange:
    """Something that changed what the cluster can run, at ``at`` on
    ``host``: a worker started, restarted with other settings, stopped or
    went quiet. ``changes`` says what, as "jobs at once 1 → 2"."""

    at: datetime
    host: str
    changes: tuple[str, ...]

    @property
    def text(self) -> str:
        where = f"{self.host}: " if self.host else ""
        return where + "; ".join(self.changes)
