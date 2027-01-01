from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SandboxMemoryBudget:
    """How much sandbox memory (the runs' memory limits, MB) may be committed
    at once on one host. A run starts only when its limit fits in what is left,
    so the host never promises more than the budget: four AI runs at 512 MB
    each took the 2 GB host down on 2026-10-26.

    A run bigger than the whole budget still starts when nothing else is
    running, so a small budget slows such runs down instead of stopping them
    for good."""

    budget_mb: int

    def admits(self, need_mb: int, in_use_mb: int, running: int) -> bool:
        if running == 0:
            return True
        return in_use_mb + need_mb <= self.budget_mb

    def most_at_once(self, run_mb: int) -> int:
        """How many runs of ``run_mb`` fit at once (at least one)."""
        return max(1, self.budget_mb // max(1, run_mb))
