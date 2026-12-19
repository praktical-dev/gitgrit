"""The worker's sandbox memory gate: a run waits here until its memory limit
fits in the budget (``sandbox_runs.SandboxMemoryBudget``), and holds it while
its sandbox runs. One gate per process; the worker is the one process that
runs standards, so it bounds the host. (The standard editor's test run, in the
web process, runs outside it: one sandbox, at a person's request.)"""

from __future__ import annotations

import threading
from contextlib import contextmanager

from django.conf import settings

from app.domain.sandbox_runs import MemorySize, SandboxMemoryBudget
from app.infrastructure.sandbox.gate_reading import GateReading


class SandboxMemoryGate:
    _instance: "SandboxMemoryGate | None" = None
    _instance_lock = threading.Lock()

    def __init__(self, budget_mb: int) -> None:
        self.budget = SandboxMemoryBudget(budget_mb)
        self._condition = threading.Condition()
        self._running = 0
        self._in_use = 0

    @classmethod
    def shared(cls) -> "SandboxMemoryGate":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls(MemorySize.megabytes(settings.SANDBOX["MEMORY_BUDGET"]))
            return cls._instance

    @contextmanager
    def hold(self, memory_mb: int):
        with self._condition:
            self._condition.wait_for(lambda: self.budget.admits(memory_mb, self._in_use, self._running))
            self._running += 1
            self._in_use += memory_mb
        try:
            yield
        finally:
            with self._condition:
                self._running -= 1
                self._in_use -= memory_mb
                self._condition.notify_all()

    def reading(self) -> GateReading:
        with self._condition:
            return GateReading(running=self._running, in_use_mb=self._in_use, budget_mb=self.budget.budget_mb)
