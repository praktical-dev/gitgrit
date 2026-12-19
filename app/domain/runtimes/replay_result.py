from __future__ import annotations

from dataclasses import dataclass

from app.domain.runtimes.cluster_config import ClusterConfig
from app.domain.runtimes.queue_config import QueueConfig
from app.domain.runtimes.spread import Spread
from app.domain.runtimes.wait_shares import WaitShares


@dataclass(frozen=True)
class ReplayResult:
    """How long runs would have waited under one replayed configuration."""

    config: QueueConfig | ClusterConfig
    wait: Spread
    shares: WaitShares  # within the target, and within a few seconds

    @property
    def share_within_target(self) -> float | None:
        return self.shares.within_target

    def meets(self, target_seconds: float) -> bool:
        return self.wait.p90 is not None and self.wait.p90 <= target_seconds
