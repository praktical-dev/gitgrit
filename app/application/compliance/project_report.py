from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.compliance import ComplianceReport


@dataclass(frozen=True)
class ProjectReport:
    """A project's compliance report and the runs it was read from (by
    standard id), for pages that show each run's evidence in full."""

    report: ComplianceReport
    executions: dict = field(default_factory=dict)
