from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from app.application.runtimes.worker_records import WorkerRecords, offline_after
from app.domain.runtimes import (
    ClusterCapacity,
    ClusterConfig,
    HostSampleRecord,
    QueueConfig,
    QueueReplay,
    ReplayResult,
    ReplayRun,
    RunRecord,
    RuntimePeriod,
    SizingAdvisor,
    SizingHint,
    SlotTime,
    WorkerChange,
    WorkerHistory,
    WorkerRecord,
)
from app.infrastructure.sandbox.limits_in_force import limits_in_force

# The single-machine configurations the what-if replay tries: runs at once ×
# memory budget.
REPLAY_SLOTS = (1, 2, 4, 8)
REPLAY_BUDGETS_MB = (1024, 2048, 4096)


@dataclass(frozen=True)
class HostSizing:
    """The worker machines over a period, for superusers: the workers and
    their settings (as they reported them), what changed and when, each
    machine's minute samples, the what-if replay of the period's runs (one
    machine sized several ways, the cluster as it is, and the cluster with
    one more worker), and the sizing hints drawn from them."""

    period: RuntimePeriod
    now: datetime
    samples: tuple[HostSampleRecord, ...]
    runs: tuple[RunRecord, ...]
    workers: tuple[WorkerRecord, ...]
    target_wait_seconds: float
    offline_after: timedelta = field(default_factory=offline_after)

    @classmethod
    def for_period(cls, period: RuntimePeriod, runs: tuple[RunRecord, ...]) -> "HostSizing":
        from app.domain.models import HostSample

        now = timezone.now()
        start = period.start(now)
        rows = HostSample.objects.filter(taken_at__gte=start).order_by("taken_at")
        samples = tuple(
            HostSampleRecord(
                taken_at=s.taken_at, cpu_busy_pct=s.cpu_busy_pct, cpu_steal_pct=s.cpu_steal_pct,
                memory_total_mb=s.memory_total_mb, memory_available_mb=s.memory_available_mb,
                sandboxes_running=s.sandboxes_running, sandbox_memory_in_use_mb=s.sandbox_memory_in_use_mb,
                sandbox_memory_budget_mb=s.sandbox_memory_budget_mb, most_sandboxes=s.most_sandboxes,
                queue_waiting=s.queue_waiting, config=s.config or {}, host=s.host,
                machine=s.machine or s.host,
                jobs=None if s.jobs is None else tuple((j.get("task", "?"), j.get("queue", "?")) for j in s.jobs),
                worker=str(s.worker_id or ""),
            )
            for s in rows
        )
        return cls(period=period, now=now, samples=samples, runs=runs,
                   workers=tuple(WorkerRecords.seen_since(start)),
                   target_wait_seconds=settings.RUNTIME_TARGET_WAIT_SECONDS)

    # --- Workers ------------------------------------------------------------

    @property
    def plain_limit_mb(self) -> int:
        return limits_in_force().plain.memory_mb

    def status(self, worker: WorkerRecord) -> str:
        return worker.status(self.now, self.offline_after)

    @property
    def online_workers(self) -> list[WorkerRecord]:
        return [w for w in self.workers if w.online(self.now, self.offline_after)]

    @property
    def capacity(self) -> ClusterCapacity:
        """What the online workers can run at once, in total."""
        return ClusterCapacity.of(self.online_workers, self.plain_limit_mb)

    @property
    def changes(self) -> list[WorkerChange]:
        return WorkerHistory(list(self.workers), self.offline_after).changes(self.period.start(self.now), self.now)

    # --- Samples ------------------------------------------------------------

    @property
    def machines(self) -> list[tuple[str, str]]:
        """(machine, its name) of every machine sampled in the period."""
        names: dict[str, str] = {}
        for sample in self.samples:
            names.setdefault(sample.machine, sample.host or sample.machine[:8])
        return sorted(names.items(), key=lambda kv: kv[1])

    def buckets(self) -> list[tuple[datetime, list[HostSampleRecord]]]:
        grouped = {start: [] for start in self.period.buckets(self.now)}
        for sample in self.samples:
            bucket = self.period.bucket_of(sample.taken_at, self.now)
            if bucket in grouped:
                grouped[bucket].append(sample)
        return list(grouped.items())

    # --- What if --------------------------------------------------------------

    def replay_runs(self) -> list[ReplayRun]:
        """The period's runs as the replay takes them: queued when they were,
        running as long as they did, each holding its memory limit (what the
        memory gate counts), or the limit in force for its kind when it did
        not record one. Runs with no runtime are left out."""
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

    def cluster_configs(self) -> list[ClusterConfig]:
        """The cluster as it is now, then with one more machine like each
        kind of machine in it."""
        machines = tuple(QueueConfig(m.slots, m.budget_mb) for m in self.capacity.machines if m.slots)
        if not machines:
            return []
        configs = [ClusterConfig(machines, name="As it is now")]
        for machine in dict.fromkeys(machines):
            like = next(m for m in self.capacity.machines if QueueConfig(m.slots, m.budget_mb) == machine)
            configs.append(ClusterConfig(machines + (machine,), name=f"One more machine like {like.label}"))
        return configs

    def replays(self) -> list[ReplayResult]:
        runs = self.replay_runs()
        grid = [
            QueueReplay(QueueConfig(slots, budget)).result(runs, self.target_wait_seconds)
            for budget in REPLAY_BUDGETS_MB
            for slots in REPLAY_SLOTS
        ]
        return grid + self.cluster_replays(runs)

    def cluster_replays(self, runs: list[ReplayRun] | None = None) -> list[ReplayResult]:
        runs = self.replay_runs() if runs is None else runs
        return [QueueReplay(c).result(runs, self.target_wait_seconds) for c in self.cluster_configs()]

    @property
    def core_samples(self) -> tuple[HostSampleRecord, ...]:
        """The samples of workers that run standards: what the hints read. A
        background worker samples the same machine, and would count each
        minute twice."""
        return tuple(s for s in self.samples if s.role == "core")

    @property
    def slot_time(self) -> SlotTime:
        """Where each worker's job slots went over the period, by job type."""
        return SlotTime.of(self.samples)

    def hints(self, replays: list[ReplayResult]) -> list[SizingHint]:
        return SizingAdvisor(
            samples=self.core_samples, runs=self.runs, replays=tuple(replays),
            plain_limit_mb=self.plain_limit_mb, target_wait_seconds=self.target_wait_seconds,
            capacity=self.capacity,
        ).hints()
