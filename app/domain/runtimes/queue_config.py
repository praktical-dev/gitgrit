from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QueueConfig:
    """A configuration to replay: how many runs may go at once (slots), and
    the sandbox memory budget (MB) they share."""

    slots: int
    budget_mb: int

    @property
    def label(self) -> str:
        budget = f"{self.budget_mb // 1024} GB" if self.budget_mb % 1024 == 0 else f"{self.budget_mb} MB"
        return f"{self.slots} at once, {budget}"
