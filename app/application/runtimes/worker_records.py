"""The registry's workers as the runtime domain sees them."""

from __future__ import annotations

from datetime import datetime, timedelta

from django.conf import settings

from app.domain.runtimes import WorkerRecord, WorkerSettings


def offline_after() -> timedelta:
    return timedelta(seconds=settings.WORKER_OFFLINE_AFTER_SECONDS)


class WorkerRecords:
    @staticmethod
    def seen_since(start: datetime) -> list[WorkerRecord]:
        """Workers that were around at some point since ``start``."""
        from app.domain.models import Worker

        return [
            WorkerRecord(
                id=str(w.id), hostname=w.hostname, machine=w.machine, started_at=w.started_at,
                last_seen=w.last_seen, stopped_at=w.stopped_at, settings=WorkerSettings.from_dict(w.settings),
                pid=w.pid,
            )
            for w in Worker.objects.filter(last_seen__gte=start).order_by("started_at")
        ]

    @staticmethod
    def names(ids) -> dict[str, str]:
        """Worker id → its hostname, for the ids given."""
        from app.domain.models import Worker

        return {str(pk): name for pk, name in Worker.objects.filter(pk__in=[i for i in ids if i])
                .values_list("pk", "hostname")}
