from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MachineCapacity:
    """What one machine can run at once: the slots of its workers that take
    standard runs, the sandbox memory budget they share (the machine's, not
    each worker's: ``SandboxMemoryGate`` holds it machine-wide), and how
    many plain sandboxes that allows."""

    machine: str
    hostnames: tuple[str, ...]
    workers: int
    slots: int
    budget_mb: int
    most_sandboxes: int
    vcpus: int | None
    memory_mb: int | None
    # Workers on one machine that were given different budgets: the gate
    # uses each worker's own number, so they disagree on what fits.
    budgets_differ: bool = False

    @property
    def label(self) -> str:
        return ", ".join(self.hostnames)
