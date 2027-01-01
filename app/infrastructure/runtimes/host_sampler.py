"""Samples the worker host once a minute into ``HostSample``: CPU busy and
steal, memory, the sandboxes running and their memory against the budget, the
runs waiting, and the configuration in force.

A daemon thread in the worker process, beside the liveness heartbeat
(``app.worker_heartbeat``). Each minute it also tells the registry the
worker is still there (``WorkerRegistry.beat``). It never takes a job slot or starts a sandbox,
and a failed sample is logged and skipped: the worker carries on."""

from __future__ import annotations

import logging
import threading

from django.db import connections
from django.utils import timezone

from app.domain.runtimes import CpuTimes
from app.infrastructure.runtimes.config_in_force import config_in_force
from app.infrastructure.runtimes.host_readings import HostReadings
from app.infrastructure.runtimes.worker_registry import hostname
from app.infrastructure.sandbox.memory_gate import SandboxMemoryGate

logger = logging.getLogger(__name__)

SAMPLE_INTERVAL_SECONDS = 60.0


class HostSampler:
    def __init__(self, worker_concurrency: int | None, *, interval: float = SAMPLE_INTERVAL_SECONDS,
                 readings: HostReadings | None = None, registry=None) -> None:
        self.worker_concurrency = worker_concurrency
        # The worker's registry entry: seen again with each sample.
        self.registry = registry
        self.interval = interval
        self.readings = readings or HostReadings()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_cpu: CpuTimes | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._last_cpu = self.readings.cpu_times()
        self._thread = threading.Thread(target=self._run, name="gitgrit-host-sampler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=5)

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            try:
                if self.registry is not None:
                    self.registry.beat()
            except Exception:
                logger.exception("worker registry beat failed")
            try:
                self.sample()
            except Exception:
                logger.exception("host sample failed")
            finally:
                connections.close_all()

    def sample(self):
        from app.domain.models import HostSample, StandardExecution

        cpu = self.readings.cpu_times()
        busy = steal = None
        if cpu is not None and self._last_cpu is not None:
            measured = cpu.busy_since(self._last_cpu)
            if measured is not None:
                busy, steal = measured
        self._last_cpu = cpu
        total_mb, available_mb = self.readings.memory_mb()
        gate = SandboxMemoryGate.shared().reading()
        queues = self.registry.queues if self.registry is not None else ()
        config = config_in_force(self.worker_concurrency, self.readings, queues)
        now = timezone.now()
        waiting = StandardExecution.objects.filter(status=StandardExecution.Status.RUNNING, started_at__isnull=True)
        oldest = waiting.order_by("created_at").values_list("created_at", flat=True).first()
        return HostSample.objects.create(
            taken_at=now,
            host=self.registry.hostname if self.registry is not None else hostname(),
            worker_id=self.registry.id if self.registry is not None else None,
            machine=self.readings.machine_id(),
            cpu_busy_pct=busy,
            cpu_steal_pct=steal,
            memory_total_mb=total_mb,
            memory_available_mb=available_mb,
            sandboxes_running=gate.running,
            sandbox_memory_in_use_mb=gate.in_use_mb,
            sandbox_memory_budget_mb=gate.budget_mb,
            most_sandboxes=config["most_sandboxes"],
            queue_waiting=waiting.count(),
            oldest_waiting_seconds=int((now - oldest).total_seconds()) if oldest else None,
            config=config,
            jobs=self.registry.running_jobs() if self.registry is not None else None,
        )
