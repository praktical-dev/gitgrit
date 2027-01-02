from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from statistics import median

from app.domain.tours import StepOutcome


@dataclass(frozen=True)
class StepStatistics:
    """One step across many runs. ``reached`` leaves out those who had
    already done it: the tour never showed it to them."""

    key: str
    reached: int
    done: int
    read: int
    put_off: int
    already_done: int
    ended_here: int
    median_seconds: float | None

    @classmethod
    def of(cls, key: str, steps: list) -> StepStatistics:
        count = Counter(step.outcome for step in steps)
        times = [s.seconds for s in steps if s.seconds and s.outcome != StepOutcome.ALREADY_DONE]
        return cls(
            key=key,
            reached=len(steps) - count[StepOutcome.ALREADY_DONE],
            done=count[StepOutcome.DONE],
            read=count[StepOutcome.READ],
            put_off=count[StepOutcome.PUT_OFF],
            already_done=count[StepOutcome.ALREADY_DONE],
            ended_here=count[StepOutcome.ENDED_HERE],
            median_seconds=median(times) if times else None,
        )
