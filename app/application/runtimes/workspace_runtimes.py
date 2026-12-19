from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.conf import settings
from django.utils import timezone

from app.application.runtimes.run_records import RunRecords
from app.domain.runtimes import WaitShares, RunRecord, RuntimeBreakdown, RuntimePeriod, Spread

# How many runs the raw list shows, newest first.
RECENT_RUNS = 50
AI_FILTERS = {"yes": True, "no": False, "unknown": None}


@dataclass(frozen=True)
class WorkspaceRuntimes:
    """A workspace's standard runs over a period: the runs themselves first
    (newest, filtered), then their runtimes by standard, by project and AI or
    not. Any member may read it."""

    period: RuntimePeriod
    now: datetime
    runs: tuple[RunRecord, ...]
    standard: str
    project: str
    ai: str
    standards: tuple[str, ...]
    projects: tuple[tuple[str, str], ...]

    @classmethod
    def for_workspace(cls, tenant, period: RuntimePeriod, *, standard="", project="", ai="") -> "WorkspaceRuntimes":
        from app.domain.models import StandardExecution

        now = timezone.now()
        base = StandardExecution.objects.filter(project__tenant=tenant, created_at__gte=period.start(now))
        standards = tuple(sorted(set(base.values_list("standard_name", flat=True))))
        projects = tuple(sorted({(str(pk), name) for pk, name in base.values_list("project_id", "project__name")},
                                key=lambda p: p[1].lower()))
        filtered = base
        if standard:
            filtered = filtered.filter(standard_name=standard)
        if project and project in {pk for pk, _ in projects}:
            filtered = filtered.filter(project_id=project)
        else:
            project = ""  # unknown, malformed, or another workspace's: show all
        if ai in AI_FILTERS:
            filtered = filtered.filter(uses_llm=AI_FILTERS[ai]) if AI_FILTERS[ai] is not None else filtered.filter(uses_llm__isnull=True)
        else:
            ai = ""
        return cls(period=period, now=now, runs=tuple(RunRecords.of(filtered)), standard=standard,
                   project=project, ai=ai, standards=standards, projects=projects)

    @property
    def recent(self) -> tuple[RunRecord, ...]:
        return self.runs[:RECENT_RUNS]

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
    def by_project(self) -> RuntimeBreakdown:
        return RuntimeBreakdown.by(list(self.runs), lambda r: r.project)

    @property
    def by_ai(self) -> RuntimeBreakdown:
        return RuntimeBreakdown.by(list(self.runs), RuntimeBreakdown.ai_label)

    def run_time_per_bucket(self) -> list[tuple[datetime, float, float]]:
        """(bucket start, AI run seconds, other run seconds) for each bar."""
        totals = {start: [0.0, 0.0] for start in self.period.buckets(self.now)}
        for run in self.runs:
            if run.runtime_seconds is None:
                continue
            bucket = self.period.bucket_of(run.queued_at, self.now)
            if bucket in totals:
                totals[bucket][0 if run.uses_llm else 1] += run.runtime_seconds
        return [(start, ai, other) for start, (ai, other) in totals.items()]
