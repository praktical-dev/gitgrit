from __future__ import annotations

from dataclasses import dataclass

from app.domain.runtimes.queue_config import QueueConfig
from app.domain.runtimes.spread import Spread


@dataclass(frozen=True)
class ReplayResult:
    """How long runs would have waited under one replayed configuration."""

    config: QueueConfig
    wait: Spread
    share_within_target: float | None  # share of runs that waited no longer than the target

    def meets(self, target_seconds: float) -> bool:
        return self.wait.p90 is not None and self.wait.p90 <= target_seconds
