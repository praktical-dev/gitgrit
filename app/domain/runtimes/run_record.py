from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class RunRecord:
    """One standard run as the runtime numbers see it. A value the run did not
    record (runs from before it was recorded, or a sandbox that could not be
    read) is None: "not recorded", never guessed."""

    queued_at: datetime
    started_at: datetime | None
    duration_ms: int | None
    uses_llm: bool | None
    memory_limit_mb: int | None = None
    peak_memory_kb: int | None = None
    cpu_ms: int | None = None
    standard: str = ""
    project: str = ""
    workspace: str = ""
    commit: str = ""
    status: str = ""
    execution_id: str = ""
    project_id: str = ""

    @property
    def wait_seconds(self) -> float | None:
        """Time in line: from being queued to its sandbox starting."""
        if self.started_at is None:
            return None
        return max(0.0, (self.started_at - self.queued_at).total_seconds())

    @property
    def runtime_seconds(self) -> float | None:
        return None if self.duration_ms is None else self.duration_ms / 1000

    @property
    def finished_at(self) -> datetime | None:
        if self.started_at is None or self.duration_ms is None:
            return None
        return self.started_at + timedelta(milliseconds=self.duration_ms)

    @property
    def peak_memory_mb(self) -> float | None:
        return None if self.peak_memory_kb is None else self.peak_memory_kb / 1024
