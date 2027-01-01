from __future__ import annotations

from dataclasses import dataclass

from app.domain.runtimes.machine_capacity import MachineCapacity
from app.domain.runtimes.worker_record import WorkerRecord


@dataclass(frozen=True)
class ClusterCapacity:
    """What the online workers can run at once, machine by machine and in
    total. Only workers that take the standards queue count."""

    machines: tuple[MachineCapacity, ...]

    @classmethod
    def of(cls, workers: list[WorkerRecord], plain_limit_mb: int) -> "ClusterCapacity":
        by_machine: dict[str, list[WorkerRecord]] = {}
        for worker in workers:
            if worker.settings.runs_standards:
                by_machine.setdefault(worker.machine, []).append(worker)
        machines = []
        for machine, group in sorted(by_machine.items(), key=lambda kv: kv[1][0].hostname):
            budgets = {w.settings.memory_budget_mb for w in group if w.settings.memory_budget_mb}
            budget = max(budgets, default=0)
            slots = sum(w.settings.slots or 0 for w in group)
            plain = group[0].settings.plain.get("memory_mb") or plain_limit_mb
            machines.append(MachineCapacity(
                machine=machine,
                hostnames=tuple(sorted({w.hostname for w in group})),
                workers=len(group),
                slots=slots,
                budget_mb=budget,
                most_sandboxes=min(slots, max(1, budget // plain)) if budget else slots,
                vcpus=next((w.settings.vcpus for w in group if w.settings.vcpus), None),
                memory_mb=next((w.settings.host_memory_mb for w in group if w.settings.host_memory_mb), None),
                budgets_differ=len(budgets) > 1,
            ))
        return cls(machines=tuple(machines))

    @property
    def slots(self) -> int:
        return sum(m.slots for m in self.machines)

    @property
    def budget_mb(self) -> int:
        return sum(m.budget_mb for m in self.machines)

    @property
    def most_sandboxes(self) -> int:
        return sum(m.most_sandboxes for m in self.machines)

    @property
    def vcpus(self) -> int | None:
        known = [m.vcpus for m in self.machines if m.vcpus]
        return sum(known) if known else None

    @property
    def memory_mb(self) -> int | None:
        known = [m.memory_mb for m in self.machines if m.memory_mb]
        return sum(known) if known else None

    @property
    def shared_machines(self) -> tuple[MachineCapacity, ...]:
        """Machines with more than one online worker taking standard runs."""
        return tuple(m for m in self.machines if m.workers > 1)
