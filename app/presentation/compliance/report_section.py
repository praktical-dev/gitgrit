from __future__ import annotations

from dataclasses import dataclass
from itertools import groupby

from app.application.compliance import ProjectReport
from app.domain.compliance import Conclusion
from app.presentation.compliance.report_row import ReportRow
from app.presentation.evidence import EvidenceView

# In the app's words; a pass is one section whatever its evidence, which
# each row's own badge tells.
HEADINGS = {
    Conclusion.FAILS: "Failed",
    Conclusion.CONTESTED: "Evidence contradicted by the files",
    Conclusion.ERROR: "Errored",
    Conclusion.NOT_RUN: "Not run yet",
    Conclusion.NOT_CHECKED: "Not checked",
    Conclusion.HOLDS_UNVERIFIED: "Passed",
    Conclusion.HOLDS: "Passed",
    Conclusion.DOES_NOT_APPLY: "Does not apply",
}


@dataclass(frozen=True)
class ReportSection:
    """The listed standards that came out the same way, worst first."""

    heading: str
    rows: list[ReportRow]
    # Opened when the page loads: what needs attention.
    opened: bool

    @classmethod
    def all_of(cls, built: ProjectReport) -> list[ReportSection]:
        report = built.report
        sections = []
        for heading, controls in groupby(report.selected, key=lambda c: HEADINGS[c.conclusion]):
            rows = []
            for control in controls:
                run = built.executions.get(control.standard_id)
                shown = EvidenceView.all_of(run) if run is not None and report.with_evidence else []
                rows.append(ReportRow(control, control.standard_name, f"control-{control.standard_id}", shown))
            sections.append(cls(heading, rows, rows[0].control.is_exception))
        return sections
