from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.conf import settings
from django.utils import timezone

from app.application.runtimes.run_records import RunRecords
from app.domain.runtimes import WaitShares, HourlyThroughput, RunRecord, RuntimeBreakdown, RuntimePeriod, Spread

# How many of the longest waits are listed.
LONGEST_WAITS = 10


@dataclass(frozen=True)
class SystemRuntimes:
    """Every workspace's standard runs over a period, for superusers:
    runtimes by standard and by workspace, waits in line, and runs finished
    per hour."""

    period: RuntimePeriod
    now: datetime
    runs: tuple[RunRecord, ...]

    @classmethod
    def for_period(cls, period: RuntimePeriod) -> "SystemRuntimes":
        from app.domain.models import StandardExecution

        now = timezone.now()
        runs = RunRecords.of(StandardExecution.objects.filter(created_at__gte=period.start(now)))
        return cls(period=period, now=now, runs=tuple(runs))

    @property
    def runtime(self) -> Spread:
        return Spread.of(r.runtime_seconds for r in self.runs)

    @property
    def wait(self) -> Spread:
        return Spread.of(r.wait_seconds for r in self.runs)

    @property
    def wait_shares(self) -> WaitShares:
        """Started within the target wait, and within a few seconds."""
        return WaitShares.of((r.wait_seconds for r in self.runs), settings.RUNTIME_TARGET_WAIT_SECONDS)

    @property
    def by_standard(self) -> RuntimeBreakdown:
        return RuntimeBreakdown.by(list(self.runs), lambda r: r.standard)

    @property
    def by_workspace(self) -> RuntimeBreakdown:
        return RuntimeBreakdown.by(list(self.runs), lambda r: r.workspace)

    @property
    def by_ai(self) -> RuntimeBreakdown:
        return RuntimeBreakdown.by(list(self.runs), RuntimeBreakdown.ai_label)

    @property
    def longest_waits(self) -> list[RunRecord]:
        waited = [r for r in self.runs if r.wait_seconds is not None]
        return sorted(waited, key=lambda r: -r.wait_seconds)[:LONGEST_WAITS]

    @property
    def throughput(self) -> HourlyThroughput:
        return HourlyThroughput.of(list(self.runs), self.period.start(self.now), self.now)

    @property
    def not_recorded(self) -> int:
        return sum(1 for r in self.runs if r.wait_seconds is None)

    def throughput_per_bucket(self) -> list[tuple[datetime, int]]:
        counts = {start: 0 for start in self.period.buckets(self.now)}
        for run in self.runs:
            finished = run.finished_at
            if finished is None:
                continue
            bucket = self.period.bucket_of(finished, self.now)
            if bucket in counts:
                counts[bucket] += 1
        return list(counts.items())

    def wait_per_bucket(self) -> list[tuple[datetime, float | None, float | None]]:
        """(bucket start, median wait, longest wait) of runs queued in each bar."""
        waits: dict[datetime, list[float]] = {start: [] for start in self.period.buckets(self.now)}
        for run in self.runs:
            if run.wait_seconds is None:
                continue
            bucket = self.period.bucket_of(run.queued_at, self.now)
            if bucket in waits:
                waits[bucket].append(run.wait_seconds)
        return [(start, Spread.of(w).median, Spread.of(w).max) for start, w in waits.items()]
