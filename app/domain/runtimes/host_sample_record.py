from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class HostSampleRecord:
    """One minute of the worker host, as sampled. None: not readable there
    (e.g. no ``/proc`` on a laptop)."""

    taken_at: datetime
    cpu_busy_pct: float | None
    cpu_steal_pct: float | None
    memory_total_mb: int | None
    memory_available_mb: int | None
    sandboxes_running: int
    sandbox_memory_in_use_mb: int
    sandbox_memory_budget_mb: int
    most_sandboxes: int | None
    queue_waiting: int
    config: dict
    host: str = ""
    machine: str = ""

    @property
    def memory_used_mb(self) -> int | None:
        if self.memory_total_mb is None or self.memory_available_mb is None:
            return None
        return self.memory_total_mb - self.memory_available_mb
