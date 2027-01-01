from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.domain.runtimes.run_record import RunRecord


@dataclass(frozen=True)
class HourlyThroughput:
    """Runs finished in each hour of a period, oldest hour first, with the
    quietest, busiest and average hour. Hours with no runs count as 0."""

    hours: tuple[tuple[datetime, int], ...]

    @classmethod
    def of(cls, runs: list[RunRecord], start: datetime, end: datetime) -> "HourlyThroughput":
        first = start.replace(minute=0, second=0, microsecond=0)
        counts: dict[datetime, int] = {}
        hour = first
        while hour < end:
            counts[hour] = 0
            hour += timedelta(hours=1)
        for run in runs:
            finished = run.finished_at
            if finished is None or not start <= finished < end:
                continue
            counts[finished.replace(minute=0, second=0, microsecond=0)] = (
                counts.get(finished.replace(minute=0, second=0, microsecond=0), 0) + 1
            )
        return cls(hours=tuple(sorted(counts.items())))

    @property
    def counts(self) -> list[int]:
        return [count for _, count in self.hours]

    @property
    def min(self) -> int:
        return min(self.counts, default=0)

    @property
    def max(self) -> int:
        return max(self.counts, default=0)

    @property
    def average(self) -> float:
        return sum(self.counts) / len(self.counts) if self.counts else 0.0

    @property
    def total(self) -> int:
        return sum(self.counts)
