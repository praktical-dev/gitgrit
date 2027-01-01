from __future__ import annotations

from dataclasses import dataclass

from app.domain.compliance import ControlResult
from app.domain.models import StandardExecution
from app.presentation.evidence import EvidenceView


@dataclass(frozen=True)
class ReportRow:
    """One standard in a report: its result, the run it comes from, and that
    run's evidence when the report carries it."""

    control: ControlResult
    execution: StandardExecution | None
    evidence: list[EvidenceView]
