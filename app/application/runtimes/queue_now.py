from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.db import connection
from django.utils import timezone


@dataclass(frozen=True)
class QueueNow:
    """The standard-run queue right now: the worker's jobs waiting and
    running, and the runs waiting for a sandbox (queued, not started)."""

    jobs_waiting: int
    oldest_job_waiting_seconds: float | None
    jobs_running: tuple[tuple[str, str, float], ...]  # (workspace, project, seconds running)
    runs_waiting: int
    oldest_run_waiting_seconds: float | None
    runs_running: int
    # (worker, standard, project, seconds in its sandbox) of each run in a
    # sandbox now; the worker is "not recorded" for runs started before it was.
    sandboxes: tuple[tuple[str, str, str, float], ...] = ()

    @classmethod
    def read(cls) -> "QueueNow":
        from app.domain.models import Project, StandardExecution

        now = timezone.now()
        with connection.cursor() as cursor:
            cursor.execute(
                "select count(*), min(j.scheduled_at), min(e.at) from procrastinate_jobs j "
                "left join lateral (select min(at) as at from procrastinate_events "
                "where job_id = j.id and type = 'deferred') e on true "
                "where j.queue_name = 'standards' and j.task_name = 'run_standards' and j.status = 'todo'"
            )
            waiting, _, oldest_deferred = cursor.fetchone()
            cursor.execute(
                "select j.args->>'project_id', e.at from procrastinate_jobs j "
                "left join lateral (select max(at) as at from procrastinate_events "
                "where job_id = j.id and type = 'started') e on true "
                "where j.task_name = 'run_standards' and j.status = 'doing'"
            )
            doing = cursor.fetchall()
        names = {
            str(p.pk): (p.tenant.name, p.name)
            for p in Project.objects.filter(pk__in=[pid for pid, _ in doing if pid]).select_related("tenant")
        }
        running = tuple(
            (*names.get(pid, ("?", "a project that no longer exists")), cls._age(now, at) or 0.0)
            for pid, at in doing
        )
        not_started = StandardExecution.objects.filter(status=StandardExecution.Status.RUNNING)
        waiting_runs = not_started.filter(started_at__isnull=True)
        oldest = waiting_runs.order_by("created_at").values_list("created_at", flat=True).first()
        in_sandbox = list(
            not_started.filter(started_at__isnull=False)
            .order_by("started_at")
            .values_list("worker_id", "standard_name", "project__name", "started_at")[:50]
        )
        from app.application.runtimes.worker_records import WorkerRecords

        names = WorkerRecords.names({str(w) for w, _, _, _ in in_sandbox if w})
        sandboxes = tuple(
            (names.get(str(worker), "not recorded") if worker else "not recorded", standard, project,
             cls._age(now, started) or 0.0)
            for worker, standard, project, started in in_sandbox
        )
        return cls(
            sandboxes=sandboxes,
            jobs_waiting=waiting,
            oldest_job_waiting_seconds=cls._age(now, oldest_deferred),
            jobs_running=running,
            runs_waiting=waiting_runs.count(),
            oldest_run_waiting_seconds=cls._age(now, oldest),
            runs_running=not_started.filter(started_at__isnull=False).count(),
        )

    @staticmethod
    def _age(now: datetime, at: datetime | None) -> float | None:
        return None if at is None else max(0.0, (now - at).total_seconds())
