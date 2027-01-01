from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from app.domain.runtimes.host_sample_record import HostSampleRecord
from app.domain.runtimes.worker_settings import WorkerSettings
from app.domain.runtimes.worker_slot_time import WorkerSlotTime


@dataclass(frozen=True)
class SlotTime:
    """Where the workers' job slots went over a period, worker by worker:
    the samples that recorded their running jobs, summed by job type."""

    workers: tuple[WorkerSlotTime, ...]

    @classmethod
    def of(cls, samples: tuple[HostSampleRecord, ...]) -> SlotTime:
        groups: dict[str, list[HostSampleRecord]] = defaultdict(list)
        for sample in samples:
            if sample.jobs is not None and sample.worker:
                groups[sample.worker].append(sample)
        workers = []
        for worker, rows in groups.items():
            by_task: dict[str, int] = defaultdict(int)
            for sample in rows:
                for task, _queue in sample.jobs:
                    by_task[task] += 1
            settings = WorkerSettings.from_dict(rows[-1].config)
            workers.append(WorkerSlotTime(
                worker=worker, host=rows[-1].host, role=settings.role,
                slots=settings.concurrency or 1, samples=len(rows), by_task=dict(by_task),
            ))
        return cls(tuple(sorted(workers, key=lambda w: (w.host, w.role != "core", w.worker))))
