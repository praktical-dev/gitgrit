from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from app.domain.compliance.conclusion import Conclusion
from app.domain.compliance.report_cell import ReportCell
from app.domain.compliance.report_fingerprint import ReportFingerprint
from app.domain.compliance.report_moment import ReportMoment
from app.domain.compliance.report_selection import ReportSelection

FORMAT = "gitgrit.workspace-report/v1"


@dataclass(frozen=True)
class WorkspaceReport:
    """Chosen standards against chosen projects at one moment (rules 6 to
    9). ``scope`` says what was chosen: ``standards`` and ``projects`` as
    plain dicts with an ``id``, in the order they are listed."""

    name: str
    description: str
    workspace: str
    scope: dict
    moment: ReportMoment
    generated_at: object
    generated_by: str
    cells: tuple[ReportCell, ...]
    selection: ReportSelection = ReportSelection.ALL
    with_evidence: bool = True
    # How long the workspace keeps results; None keeps them all.
    history_days: int | None = None

    @property
    def counts(self) -> dict[str, int]:
        found = Counter(c.control.conclusion for c in self.cells)
        return {c.value: found[c] for c in Conclusion}

    @property
    def applicable(self) -> int:
        """How many checks the report expects: every standard on every
        project it is for."""
        return len(self.cells) - self.counts[Conclusion.DOES_NOT_APPLY]

    @property
    def met(self) -> int:
        return sum(1 for c in self.cells if c.control.conclusion.holds)

    @property
    def standards_met(self) -> tuple[int, int]:
        """Standards met on every project they are for, of the standards that
        are for any."""
        by_standard = defaultdict(list)
        for cell in self.cells:
            if cell.control.conclusion is not Conclusion.DOES_NOT_APPLY:
                by_standard[cell.control.standard_id].append(cell.control.conclusion.holds)
        return sum(1 for held in by_standard.values() if all(held)), len(by_standard)

    @property
    def evidence_totals(self) -> dict[str, int]:
        summaries = [c.control.evidence for c in self.cells]
        return {
            "total": sum(s.total for s in summaries),
            "verified": sum(s.verified for s in summaries),
            "mismatched": sum(s.mismatched for s in summaries),
            "unverifiable": sum(s.unverifiable for s in summaries),
        }

    @property
    def summary(self) -> dict:
        standards_met, standards = self.standards_met
        return {
            "checks": self.applicable,
            "met": self.met,
            "gaps": self.applicable - self.met,
            "standards": standards,
            "standards_met": standards_met,
            "conclusions": self.counts,
            "evidence": self.evidence_totals,
        }

    def content(self) -> dict:
        """Everything the report states, in a stable shape: what a saved
        copy keeps and what the page shows. ``outcomes`` has every check,
        also when ``results`` lists only some."""
        listed = [c for c in self.cells if self.selection.includes(c.control)]
        return {
            "format": FORMAT,
            "name": self.name,
            "description": self.description,
            "workspace": self.workspace,
            "as_of": self.moment.at.isoformat(),
            "as_of_day": self.moment.day.isoformat() if self.moment.day else None,
            "history_days": self.history_days,
            "generated_at": self.generated_at.isoformat(),
            "generated_by": self.generated_by,
            "scope": self.scope,
            "summary": self.summary,
            "included": {
                "results": self.selection.value,
                "listed": len(listed),
                "evidence": self.with_evidence,
            },
            "outcomes": [
                {
                    "standard_id": c.control.standard_id,
                    "project_id": c.project_id,
                    "conclusion": c.control.conclusion.value,
                }
                for c in self.cells
            ],
            "results": [self._result(c) for c in listed],
        }

    def _result(self, cell: ReportCell) -> dict:
        result = {"project_id": cell.project_id, **cell.control.to_dict()}
        if self.with_evidence:
            result["evidence_items"] = cell.evidence
        return result

    def to_dict(self) -> dict:
        return ReportFingerprint.signed(self.content())
