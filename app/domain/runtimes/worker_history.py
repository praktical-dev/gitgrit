from __future__ import annotations

from datetime import datetime, timedelta

from app.domain.runtimes.worker_change import WorkerChange
from app.domain.runtimes.worker_record import WorkerRecord


def _summary(worker: WorkerRecord) -> str:
    s = worker.settings
    if s.role == "background":
        jobs = f"{s.concurrency} job{'s' if s.concurrency != 1 else ''} at once" if s.concurrency else "?"
        return f"background, {jobs}, queues {', '.join(s.queues)}"
    jobs = f"{s.concurrency} job{'s' if s.concurrency != 1 else ''} × {s.runs_per_job} runs" if s.concurrency else "?"
    budget = f"{s.memory_budget_mb / 1024:g} GB" if (s.memory_budget_mb or 0) >= 1024 else f"{s.memory_budget_mb} MB"
    return f"{jobs}, {budget} budget"


def _place(worker: WorkerRecord) -> tuple[str, str]:
    """Where a worker stands: its machine and role. A core worker and a
    background worker on one machine have separate histories."""
    return worker.machine, worker.settings.role


class WorkerHistory:
    """The changes in a period, from the workers' registry rows: a worker
    started (new, or replacing the one before it in the same role on its
    machine with other settings), stopped, or went quiet with nobody taking
    its place. A restart with the same settings and version is not a change."""

    def __init__(self, workers: list[WorkerRecord], offline_after: timedelta) -> None:
        self.workers = sorted(workers, key=lambda w: w.started_at)
        self.offline_after = offline_after

    def changes(self, start: datetime, now: datetime) -> list[WorkerChange]:
        found: list[WorkerChange] = []
        previous_on: dict[tuple[str, str], WorkerRecord] = {}
        for worker in self.workers:
            before = previous_on.get(_place(worker))
            previous_on[_place(worker)] = worker
            replaced = before is not None and worker.started_at - before.ended_at(self.offline_after) <= self.offline_after
            if start <= worker.started_at <= now:
                if not replaced:
                    found.append(WorkerChange(worker.started_at, worker.hostname,
                                              (f"worker started ({_summary(worker)})",)))
                else:
                    diff = worker.settings.changes_from(before.settings)
                    if diff:
                        found.append(WorkerChange(worker.started_at, worker.hostname, diff))
        for index, worker in enumerate(self.workers):
            ended = worker.ended_at(self.offline_after)
            if worker.status(now, self.offline_after) == "online" or not (start <= ended <= now):
                continue
            successor = next((w for w in self.workers[index + 1:] if _place(w) == _place(worker)), None)
            if successor is not None and successor.started_at - ended <= self.offline_after:
                continue  # a restart: the successor's start says what changed
            word = "worker stopped" if worker.stopped_at else "worker went offline (stopped reporting)"
            found.append(WorkerChange(ended, worker.hostname, (word,)))
        return sorted(found, key=lambda c: c.at)
