from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.compliance import ControlResult
from app.presentation.evidence import EvidenceView


@dataclass(frozen=True)
class ReportRow:
    """One result in a report: a standard on a project, under ``title`` (the
    standard in a project's report, the project in a workspace's), with its
    evidence when the report carries it."""

    control: ControlResult
    title: str
    anchor: str
    evidence: list[EvidenceView] = field(default_factory=list)
    # Whether its run can still be opened: a saved report outlives it.
    run_opens: bool = True

    @property
    def has_result(self) -> bool:
        return self.control.status is not None

    # What the importance chip reads (partials/importance_run_chip.html).
    @property
    def importance(self) -> str:
        return self.control.importance.value if self.control.importance else ""

    @property
    def get_importance_display(self) -> str:
        return self.control.importance.label if self.control.importance else ""
