from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GateReading:
    """The sandbox memory gate right now: sandboxes running, and the memory
    their limits commit against the budget (MB)."""

    running: int
    in_use_mb: int
    budget_mb: int
