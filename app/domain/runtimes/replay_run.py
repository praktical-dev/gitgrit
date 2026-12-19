from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayRun:
    """A run as the what-if replay sees it: when it was queued (seconds), how
    long it ran (seconds), and the memory it holds while running (MB)."""

    arrival: float
    duration: float
    memory_mb: int
