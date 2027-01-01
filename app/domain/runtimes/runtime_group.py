from __future__ import annotations

from dataclasses import dataclass

from app.domain.runtimes.run_record import RunRecord
from app.domain.runtimes.spread import Spread


@dataclass(frozen=True)
class RuntimeGroup:
    """The runs that share a label (a standard, a project, a workspace, AI or
    not) with their runtime spread, and how many did not record a runtime."""

    label: str
    runtime: Spread
    wait: Spread
    not_recorded: int

    @classmethod
    def of(cls, label: str, runs: list[RunRecord]) -> "RuntimeGroup":
        return cls(
            label=label,
            runtime=Spread.of(r.runtime_seconds for r in runs),
            wait=Spread.of(r.wait_seconds for r in runs),
            not_recorded=sum(1 for r in runs if r.runtime_seconds is None),
        )

    @property
    def runs(self) -> int:
        return self.runtime.count + self.not_recorded
