from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.compliance.control_result import ControlResult


@dataclass(frozen=True)
class ReportCell:
    """One standard on one project in a workspace report: the result, and its
    evidence items as plain dicts."""

    project_id: str
    control: ControlResult
    evidence: list = field(default_factory=list)
