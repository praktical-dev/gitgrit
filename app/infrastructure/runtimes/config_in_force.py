"""The run configuration in force on this worker, recorded with each host
sample so a change shows on the charts."""

from __future__ import annotations

from dataclasses import asdict

from django.conf import settings

from app.domain.sandbox_runs import MemorySize
from app.infrastructure.runtimes.host_readings import HostReadings
from app.infrastructure.sandbox.limits_in_force import limits_in_force


def config_in_force(worker_concurrency: int | None, readings: HostReadings | None = None) -> dict:
    readings = readings or HostReadings()
    limits = limits_in_force()
    total_mb, _ = readings.memory_mb()
    budget_mb = MemorySize.megabytes(settings.SANDBOX["MEMORY_BUDGET"])
    runs_per_job = settings.SANDBOX["RUNS_PER_JOB"]
    return {
        "worker_concurrency": worker_concurrency,
        "runs_per_job": runs_per_job,
        "memory_budget_mb": budget_mb,
        "most_sandboxes": most_sandboxes(worker_concurrency, runs_per_job, budget_mb, limits.plain.memory_mb),
        "plain": asdict(limits.plain),
        "ai": asdict(limits.ai),
        "runtime": settings.SANDBOX["RUNTIME"],
        "vcpus": readings.vcpus(),
        "host_memory_mb": total_mb,
    }


def most_sandboxes(worker_concurrency, runs_per_job, budget_mb, plain_mb) -> int | None:
    """The most plain sandboxes this configuration lets run at once: the
    smaller of the runs the worker has in flight and the runs the budget fits."""
    if not worker_concurrency:
        return None
    return min(worker_concurrency * runs_per_job, max(1, budget_mb // plain_mb))
