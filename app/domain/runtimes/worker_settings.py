from __future__ import annotations

from dataclasses import dataclass, field


def _mb(value: int | None) -> str:
    if value is None:
        return "?"
    return f"{value / 1024:g} GB" if value >= 1024 and value % 256 == 0 else f"{value} MB"


def _limits(limits: dict) -> str:
    if not limits:
        return "?"
    return f"{_mb(limits.get('memory_mb'))}, {limits.get('cpus')} CPU, {limits.get('timeout_seconds')} s"


@dataclass(frozen=True)
class WorkerSettings:
    """What a worker runs standards with, as it reported it: its jobs at once
    (Procrastinate concurrency), runs at once per job, the sandbox memory
    budget of its machine, the limits of plain and AI runs, the sandbox
    runtime, its queues, and its machine's vCPUs and memory. None: not
    reported."""

    concurrency: int | None = None
    runs_per_job: int | None = None
    memory_budget_mb: int | None = None
    plain: dict = field(default_factory=dict)  # memory_mb, cpus, timeout_seconds
    ai: dict = field(default_factory=dict)
    runtime: str = ""
    queues: tuple[str, ...] = ()
    vcpus: int | None = None
    host_memory_mb: int | None = None
    version: str = ""

    # (label, how to show it) of each setting a change is described by, in order.
    _DESCRIBED = (
        ("concurrency", "jobs at once", str),
        ("runs_per_job", "runs per job", str),
        ("memory_budget_mb", "sandbox budget", _mb),
        ("plain", "plain runs", _limits),
        ("ai", "AI runs", _limits),
        ("runtime", "runtime", str),
        ("queues", "queues", lambda q: ", ".join(q) or "?"),
        ("vcpus", "vCPUs", str),
        ("host_memory_mb", "memory", _mb),
        ("version", "version", str),
    )

    @classmethod
    def from_dict(cls, data: dict | None) -> "WorkerSettings":
        data = data or {}
        return cls(
            # Host samples before the registry called it worker_concurrency.
            concurrency=data.get("concurrency", data.get("worker_concurrency")),
            runs_per_job=data.get("runs_per_job"),
            memory_budget_mb=data.get("memory_budget_mb"),
            plain=dict(data.get("plain") or {}),
            ai=dict(data.get("ai") or {}),
            runtime=data.get("runtime") or "",
            queues=tuple(data.get("queues") or ()),
            vcpus=data.get("vcpus"),
            host_memory_mb=data.get("host_memory_mb"),
            version=data.get("version") or "",
        )

    def as_dict(self) -> dict:
        return {
            "concurrency": self.concurrency, "runs_per_job": self.runs_per_job,
            "memory_budget_mb": self.memory_budget_mb, "plain": dict(self.plain), "ai": dict(self.ai),
            "runtime": self.runtime, "queues": list(self.queues), "vcpus": self.vcpus,
            "host_memory_mb": self.host_memory_mb, "version": self.version,
        }

    @property
    def slots(self) -> int | None:
        """Runs this worker may have going at once: jobs × runs per job."""
        if not self.concurrency:
            return None
        return self.concurrency * (self.runs_per_job or 1)

    @property
    def runs_standards(self) -> bool:
        """Whether it takes standard runs (an empty list: every queue)."""
        return not self.queues or "standards" in self.queues

    @property
    def role(self) -> str:
        """"core" when it takes standard runs, else "background" (the
        dependency map, delivery syncs, housekeeping)."""
        return "core" if self.runs_standards else "background"

    def changes_from(self, before: "WorkerSettings") -> tuple[str, ...]:
        """What differs from ``before``, as "jobs at once 1 → 2"."""
        changes = []
        for name, label, show in self._DESCRIBED:
            old, new = getattr(before, name), getattr(self, name)
            if old != new:
                changes.append(f"{label} {show(old) if old not in (None, '', {}, ()) else '?'} → {show(new)}")
        return tuple(changes)
