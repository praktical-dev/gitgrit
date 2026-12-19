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
    # The jobs its worker was running at that minute, as (task, queue); None
    # when not recorded.
    jobs: tuple[tuple[str, str], ...] | None = None
    worker: str = ""  # the worker's id, "" when not recorded

    @property
    def role(self) -> str:
        """The sampling worker's role, from its settings (``WorkerSettings``)."""
        from app.domain.runtimes.worker_settings import WorkerSettings

        return WorkerSettings.from_dict(self.config).role

    @property
    def memory_used_mb(self) -> int | None:
        if self.memory_total_mb is None or self.memory_available_mb is None:
            return None
        return self.memory_total_mb - self.memory_available_mb
