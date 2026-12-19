from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.conf import settings
from django.utils import timezone

from app.domain.runtimes import (
    HostSampleRecord,
    QueueConfig,
    QueueReplay,
    ReplayResult,
    ReplayRun,
    RunRecord,
    RuntimePeriod,
    SizingAdvisor,
    SizingHint,
    WorkerSettings,
)
from app.application.runtimes.config_change import ConfigChange
from app.infrastructure.runtimes.config_in_force import config_in_force
from app.infrastructure.sandbox.limits_in_force import limits_in_force

# The configurations the what-if replay tries: runs at once × memory budget.
REPLAY_SLOTS = (1, 2, 4, 8)
REPLAY_BUDGETS_MB = (1024, 2048, 4096)


@dataclass(frozen=True)
class HostSizing:
    """The worker host over a period, for superusers: its minute samples,
    the configuration in force and when it changed, the what-if replay of the
    period's runs, and the sizing hints drawn from them."""

    period: RuntimePeriod
    now: datetime
    samples: tuple[HostSampleRecord, ...]
    runs: tuple[RunRecord, ...]
    target_wait_seconds: float

    @classmethod
    def for_period(cls, period: RuntimePeriod, runs: tuple[RunRecord, ...]) -> "HostSizing":
        from app.domain.models import HostSample

        now = timezone.now()
        rows = HostSample.objects.filter(taken_at__gte=period.start(now)).order_by("taken_at")
        samples = tuple(
            HostSampleRecord(
                taken_at=s.taken_at, cpu_busy_pct=s.cpu_busy_pct, cpu_steal_pct=s.cpu_steal_pct,
                memory_total_mb=s.memory_total_mb, memory_available_mb=s.memory_available_mb,
                sandboxes_running=s.sandboxes_running, sandbox_memory_in_use_mb=s.sandbox_memory_in_use_mb,
                sandbox_memory_budget_mb=s.sandbox_memory_budget_mb, most_sandboxes=s.most_sandboxes,
                queue_waiting=s.queue_waiting, config=s.config or {}, host=s.host,
            )
            for s in rows
        )
        return cls(period=period, now=now, samples=samples, runs=runs,
                   target_wait_seconds=settings.RUNTIME_TARGET_WAIT_SECONDS)

    @property
    def config(self) -> dict:
        """The configuration in force: the latest sample's, else this
        process's own settings (the worker's concurrency is then unknown)."""
        if self.samples and self.samples[-1].config:
            return self.samples[-1].config
        return config_in_force(None)

    @property
    def config_changes(self) -> list[ConfigChange]:
        """When a host's settings changed during the period, and how."""
        changes, last = [], {}
        for sample in self.samples:
            if not sample.config:
                continue
            settings_now = WorkerSettings.from_dict(sample.config)
            before = last.get(sample.host)
            if before is not None and settings_now != before:
                changes.append(ConfigChange(at=sample.taken_at, host=sample.host,
                                            changes=settings_now.changes_from(before)))
            last[sample.host] = settings_now
        return changes

    def buckets(self) -> list[tuple[datetime, list[HostSampleRecord]]]:
        grouped = {start: [] for start in self.period.buckets(self.now)}
        for sample in self.samples:
            bucket = self.period.bucket_of(sample.taken_at, self.now)
            if bucket in grouped:
                grouped[bucket].append(sample)
        return list(grouped.items())

    def replay_runs(self) -> list[ReplayRun]:
        """The period's runs as the replay takes them: queued when they were,
        running as long as they did, each holding its memory limit (what the
        worker's memory gate counts), or the limit in force for its kind when
        it did not record one. Runs with no runtime are left out."""
        limits = limits_in_force()
        first = min((r.queued_at for r in self.runs), default=self.now)
        return [
            ReplayRun(
                arrival=(r.queued_at - first).total_seconds(),
                duration=r.runtime_seconds,
                memory_mb=r.memory_limit_mb or limits.for_run(bool(r.uses_llm)).memory_mb,
            )
            for r in self.runs
            if r.runtime_seconds is not None
        ]

    def replays(self) -> list[ReplayResult]:
        runs = self.replay_runs()
        return [
            QueueReplay(QueueConfig(slots, budget)).result(runs, self.target_wait_seconds)
            for budget in REPLAY_BUDGETS_MB
            for slots in REPLAY_SLOTS
        ]

    def hints(self, replays: list[ReplayResult]) -> list[SizingHint]:
        return SizingAdvisor(
            samples=self.samples, runs=self.runs, replays=tuple(replays),
            plain_limit_mb=limits_in_force().plain.memory_mb, target_wait_seconds=self.target_wait_seconds,
        ).hints()
