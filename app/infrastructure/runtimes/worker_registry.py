"""Each worker process reports itself to the web app: it registers when it
starts (a ``Worker`` row with its settings), is seen again about once a
minute from the host sampler's thread, and marks itself stopped on a clean
shutdown. A worker on any machine reports the same way, through the shared
database. The runs it starts carry its id (``current_id``).

The beat is the sampler's thread, not the liveness heartbeat's: that one
stays clear of the database, so a database outage cannot silence it."""

from __future__ import annotations

import logging
import os
import socket
import threading
import uuid

from django.conf import settings
from django.utils import timezone

from app.infrastructure.runtimes.config_in_force import settings_in_force
from app.infrastructure.runtimes.host_readings import HostReadings

logger = logging.getLogger(__name__)


def hostname() -> str:
    """The name the dashboards show. In a container the hostname is the
    container's, so a deploy can name the machine with GITGRIT_HOST_NAME."""
    return os.environ.get("GITGRIT_HOST_NAME") or socket.gethostname()


class WorkerRegistry:
    _current: "WorkerRegistry | None" = None
    _lock = threading.Lock()

    def __init__(self, concurrency: int | None, queues=(), readings: HostReadings | None = None) -> None:
        self.id = uuid.uuid4()
        self.concurrency = concurrency
        self.queues = tuple(queues or ())
        self.readings = readings or HostReadings()
        self.machine = self.readings.machine_id()
        self.hostname = hostname()

    @classmethod
    def register(cls, concurrency: int | None, queues=(), readings: HostReadings | None = None) -> "WorkerRegistry":
        """Register this process as a worker; later runs carry its id."""
        from app.domain.models import Worker

        registry = cls(concurrency, queues, readings)
        now = timezone.now()
        Worker.objects.create(
            id=registry.id, hostname=registry.hostname, machine=registry.machine, pid=os.getpid(),
            started_at=now, last_seen=now, version=settings_in_force(concurrency, queues, registry.readings).version,
            settings=registry.settings().as_dict(),
        )
        with cls._lock:
            cls._current = registry
        logger.info("worker %s registered on %s", registry.id, registry.hostname)
        return registry

    @classmethod
    def current_id(cls):
        """This process's worker id, or None outside a worker (the web app)."""
        current = cls._current
        return current.id if current is not None else None

    def settings(self):
        return settings_in_force(self.concurrency, self.queues, self.readings)

    def beat(self) -> None:
        from app.domain.models import Worker

        Worker.objects.filter(pk=self.id).update(last_seen=timezone.now(), settings=self.settings().as_dict())

    def stop(self) -> None:
        from app.domain.models import Worker

        try:
            Worker.objects.filter(pk=self.id).update(stopped_at=timezone.now(), last_seen=timezone.now())
        except Exception:
            logger.exception("could not mark worker %s stopped", self.id)
        with self._lock:
            if WorkerRegistry._current is self:
                WorkerRegistry._current = None
