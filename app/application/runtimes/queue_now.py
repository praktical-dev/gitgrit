from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.db import connection
from django.utils import timezone


@dataclass(frozen=True)
class QueueNow:
    """The queues right now: the standard-run jobs waiting, every job in a
    worker's slot (standards, notifications, background work), the jobs
    waiting in each queue, and the runs waiting for a sandbox (queued, not
    started)."""

    jobs_waiting: int
    oldest_job_waiting_seconds: float | None
    # (worker, task, queue, what it is about, seconds running) of every job
    # running now, the longest first; the worker is "not recorded" when it
    # did not note its job id (before this was recorded).
    jobs_running: tuple[tuple[str, str, str, str, float], ...]
    runs_waiting: int
    oldest_run_waiting_seconds: float | None
    runs_running: int
    # (worker, standard, project, seconds in its sandbox) of each run in a
    # sandbox now; the worker is "not recorded" for runs started before it was.
    sandboxes: tuple[tuple[str, str, str, float], ...] = ()
    waiting_by_queue: tuple[tuple[str, int], ...] = ()  # (queue, jobs due and waiting)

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
                "select j.task_name, j.queue_name, j.args->>'project_id', j.worker_id, e.at "
                "from procrastinate_jobs j "
                "left join lateral (select max(at) as at from procrastinate_events "
                "where job_id = j.id and type = 'started') e on true "
                "where j.status = 'doing' order by e.at nulls last"
            )
            doing = cursor.fetchall()
            cursor.execute(
                "select queue_name, count(*) from procrastinate_jobs where status = 'todo' "
                "and (scheduled_at is null or scheduled_at <= now()) group by queue_name order by queue_name"
            )
            by_queue = tuple((queue, n) for queue, n in cursor.fetchall())
        from app.domain.models import Worker

        projects = {
            str(p.pk): f"{p.name} ({p.tenant.name})"
            for p in Project.objects.filter(pk__in=[pid for _, _, pid, _, _ in doing if pid]).select_related("tenant")
        }
        hosts = dict(
            Worker.objects.filter(job_worker_id__in=[w for _, _, _, w, _ in doing if w is not None])
            .order_by("started_at").values_list("job_worker_id", "hostname")
        )
        running = tuple(
            (hosts.get(worker, "not recorded"), task, queue,
             projects.get(pid, "a project that no longer exists") if pid else "",
             cls._age(now, at) or 0.0)
            for task, queue, pid, worker, at in doing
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
            waiting_by_queue=by_queue,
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
