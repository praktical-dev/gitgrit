"""The sandbox memory gate: a run waits here until its memory limit fits in
the machine's budget (``sandbox_runs.SandboxMemoryBudget``), and holds it
while its sandbox runs.

The budget is per machine, not per process. Two worker processes can share
a machine: a second worker on purpose, or the old and new worker containers
both running during a deploy. They all hold their memory through files in
one directory under the sandbox scratch mount (``/tmp/gitgrit-sandbox``,
the host's own directory in every container on it):

- ``gate.lock``: taken briefly to look at what is held, and to add to it.
- ``holds/<id>-<mb>.hold``: one per running sandbox, locked (``flock``) by
  the process that runs it for as long as it runs.

A process that dies loses its locks with it (the kernel drops them), so
the next look finds its hold files unlocked and removes them: a crashed
worker never keeps memory held. Waiting runs check again when a run of
their own process ends, and at least every ``POLL_SECONDS``.

The standard editor's test run, in the web process, runs outside the gate:
one sandbox, at a person's request."""

from __future__ import annotations

import fcntl
import os
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path

from django.conf import settings

from app.domain.sandbox_runs import MemorySize, SandboxMemoryBudget
from app.infrastructure.sandbox.gate_reading import GateReading

GATE_DIR = "/tmp/gitgrit-sandbox/memory-gate"
# How often a waiting run looks again for room another process freed.
POLL_SECONDS = 0.5


class SandboxMemoryGate:
    _instance: "SandboxMemoryGate | None" = None
    _instance_lock = threading.Lock()

    def __init__(self, budget_mb: int, directory: str | os.PathLike = GATE_DIR) -> None:
        self.budget = SandboxMemoryBudget(budget_mb)
        self.directory = Path(directory)
        self.holds = self.directory / "holds"
        self.holds.mkdir(parents=True, exist_ok=True)
        self._lock_path = self.directory / "gate.lock"
        # Wakes this process's waiting runs as soon as one of its own ends.
        self._freed = threading.Condition()

    @classmethod
    def shared(cls) -> "SandboxMemoryGate":
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = cls(
                    MemorySize.megabytes(settings.SANDBOX["MEMORY_BUDGET"]),
                    settings.SANDBOX.get("MEMORY_GATE_DIR") or GATE_DIR,
                )
            return cls._instance

    @contextmanager
    def hold(self, memory_mb: int):
        held = None
        while held is None:
            held = self._try_hold(memory_mb)
            if held is None:
                with self._freed:
                    self._freed.wait(POLL_SECONDS)
        path, fd = held
        try:
            yield
        finally:
            with self._gate():
                path.unlink(missing_ok=True)
                os.close(fd)
            with self._freed:
                self._freed.notify_all()

    def reading(self) -> GateReading:
        with self._gate():
            running, in_use = self._held()
        return GateReading(running=running, in_use_mb=in_use, budget_mb=self.budget.budget_mb)

    def _try_hold(self, memory_mb: int) -> tuple[Path, int] | None:
        with self._gate():
            running, in_use = self._held()
            if not self.budget.admits(memory_mb, in_use, running):
                return None
            path = self.holds / f"{uuid.uuid4().hex}-{int(memory_mb)}.hold"
            fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
            # Locked before the gate is let go, so nobody takes it for a dead one.
            fcntl.flock(fd, fcntl.LOCK_EX)
            return path, fd

    def _held(self) -> tuple[int, int]:
        """(sandboxes running, MB they hold) on this machine. Called with the
        gate taken. Hold files nobody locks belong to a process that died."""
        running = in_use = 0
        for path in self.holds.glob("*.hold"):
            try:
                fd = os.open(path, os.O_RDWR)
            except FileNotFoundError:
                continue
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                running += 1
                in_use += int(path.stem.rsplit("-", 1)[1])
            else:
                path.unlink(missing_ok=True)
            finally:
                os.close(fd)
        return running, in_use

    @contextmanager
    def _gate(self):
        fd = os.open(self._lock_path, os.O_CREAT | os.O_RDWR, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)
