"""The settings this worker process runs standards with, as it reports them
to the registry (``WorkerRegistry``) and with each host sample."""

from __future__ import annotations

from dataclasses import asdict

from django.conf import settings

from app.domain.runtimes import WorkerSettings
from app.domain.sandbox_runs import MemorySize
from app.infrastructure.runtimes.host_readings import HostReadings
from app.infrastructure.sandbox.limits_in_force import limits_in_force


def version() -> str:
    return settings.GIT_TAG or settings.GIT_SHA[:7] or "dev"


def settings_in_force(worker_concurrency: int | None, queues=(), readings: HostReadings | None = None) -> WorkerSettings:
    readings = readings or HostReadings()
    limits = limits_in_force()
    total_mb, _ = readings.memory_mb()
    return WorkerSettings(
        concurrency=worker_concurrency,
        runs_per_job=settings.SANDBOX["RUNS_PER_JOB"],
        memory_budget_mb=MemorySize.megabytes(settings.SANDBOX["MEMORY_BUDGET"]),
        plain=asdict(limits.plain),
        ai=asdict(limits.ai),
        runtime=settings.SANDBOX["RUNTIME"],
        queues=tuple(queues or ()),
        vcpus=readings.vcpus(),
        host_memory_mb=total_mb,
        version=version(),
    )


def config_in_force(worker_concurrency: int | None, readings: HostReadings | None = None, queues=()) -> dict:
    """``settings_in_force`` as stored with a host sample, with the most
    plain sandboxes it allows at once."""
    worker = settings_in_force(worker_concurrency, queues, readings)
    return {
        **worker.as_dict(),
        "most_sandboxes": most_sandboxes(worker_concurrency, worker.runs_per_job, worker.memory_budget_mb,
                                         worker.plain["memory_mb"]),
    }


def most_sandboxes(worker_concurrency, runs_per_job, budget_mb, plain_mb) -> int | None:
    """The most plain sandboxes this configuration lets run at once: the
    smaller of the runs the worker has in flight and the runs the budget fits."""
    if not worker_concurrency:
        return None
    return min(worker_concurrency * runs_per_job, max(1, budget_mb // plain_mb))
