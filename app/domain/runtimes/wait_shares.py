from __future__ import annotations

from dataclasses import dataclass

# Runs should start as soon as they can: the dashboards show, beside the share
# within the target, the share that started within this many seconds.
QUICK_START_SECONDS = 5.0


@dataclass(frozen=True)
class WaitShares:
    """Of the runs that recorded a wait, the share that started within the
    target, and within QUICK_START_SECONDS. None when no run recorded one."""

    target_seconds: float
    within_target: float | None
    within_quick: float | None
    quick_seconds: float = QUICK_START_SECONDS

    @classmethod
    def of(cls, waits, target_seconds: float, quick_seconds: float = QUICK_START_SECONDS) -> "WaitShares":
        recorded = [w for w in waits if w is not None]
        if not recorded:
            return cls(target_seconds, None, None, quick_seconds)
        return cls(
            target_seconds=target_seconds,
            within_target=sum(1 for w in recorded if w <= target_seconds) / len(recorded),
            within_quick=sum(1 for w in recorded if w <= quick_seconds) / len(recorded),
            quick_seconds=quick_seconds,
        )
