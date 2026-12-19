from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RunLimits:
    """The ceilings one sandbox runs under: memory (MB), CPUs and wall time
    (seconds)."""

    memory_mb: int
    cpus: float
    timeout_seconds: int
