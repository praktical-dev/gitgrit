from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class WorkerSlotTime:
    """One worker's job slots over a period, from its minute samples: the
    minutes its slots spent on each job type, and idle. Sampled once a
    minute, so a job shorter than a minute is mostly missed: the numbers are
    minutes of slot time, give or take."""

    worker: str
    host: str
    role: str
    slots: int
    samples: int
    by_task: dict[str, int] = field(default_factory=dict)

    @property
    def busy(self) -> int:
        return sum(self.by_task.values())

    @property
    def total(self) -> int:
        """Slot minutes in the samples: slots × minutes sampled."""
        return self.slots * self.samples

    @property
    def idle(self) -> int:
        return max(0, self.total - self.busy)

    def share(self, minutes: int) -> float:
        return minutes / self.total if self.total else 0.0

    @property
    def tasks(self) -> list[tuple[str, int, float]]:
        """(task, minutes, share of all slot time), busiest first."""
        return [(task, n, self.share(n)) for task, n in sorted(self.by_task.items(), key=lambda kv: (-kv[1], kv[0]))]
