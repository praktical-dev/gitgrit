from __future__ import annotations

from dataclasses import dataclass

from app.domain.runtimes.queue_config import QueueConfig


@dataclass(frozen=True)
class ClusterConfig:
    """A cluster to replay: machines, each with its slots and its own memory
    budget. A run goes to any machine with a free slot and room in its
    budget, the way workers on several machines share one queue."""

    machines: tuple[QueueConfig, ...]
    name: str = ""

    @property
    def slots(self) -> int:
        return sum(m.slots for m in self.machines)

    @property
    def budget_mb(self) -> int:
        return sum(m.budget_mb for m in self.machines)

    @property
    def label(self) -> str:
        parts = " + ".join(m.label for m in self.machines)
        if len(self.machines) == 1:
            return self.name or parts
        return f"{self.name}: {parts}" if self.name else f"{len(self.machines)} machines: {parts}"
