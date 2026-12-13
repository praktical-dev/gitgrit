from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from app.domain.compliance.conclusion import Conclusion
from app.domain.compliance.control_result import ControlResult
from app.domain.compliance.report_fingerprint import ReportFingerprint

FORMAT = "gitgrit.compliance-report/v1"


@dataclass(frozen=True)
class ComplianceReport:
    """How one project holds its attached standards, as of ``generated_at``.
    ``evidence`` is the appendix: each control's items as plain dicts, by
    standard id."""

    project: dict
    generated_at: datetime
    generated_by: str
    controls: tuple[ControlResult, ...]
    evidence: dict = field(default_factory=dict)

    @property
    def rows(self) -> list[ControlResult]:
        return sorted(self.controls, key=ControlResult.sort_key)

    @property
    def exceptions(self) -> list[ControlResult]:
        """Rule 3: what does not hold, Required first within each conclusion."""
        return [r for r in self.rows if r.is_exception]

    @property
    def counts(self) -> dict[str, int]:
        found = Counter(r.conclusion for r in self.controls)
        return {c.value: found[c] for c in Conclusion}

    @property
    def holding(self) -> int:
        return sum(1 for r in self.controls if r.conclusion.holds)

    @property
    def evidence_totals(self) -> dict[str, int]:
        return {
            "total": sum(r.evidence.total for r in self.controls),
            "verified": sum(r.evidence.verified for r in self.controls),
            "mismatched": sum(r.evidence.mismatched for r in self.controls),
            "unverifiable": sum(r.evidence.unverifiable for r in self.controls),
        }

    def content(self) -> dict:
        """Everything the report states, in a stable shape."""
        return {
            "format": FORMAT,
            "project": self.project,
            "generated_at": self.generated_at.isoformat(),
            "generated_by": self.generated_by,
            "summary": {
                "standards": len(self.controls),
                "holding": self.holding,
                "conclusions": self.counts,
                "evidence": self.evidence_totals,
            },
            "controls": [
                {**r.to_dict(), "evidence_items": self.evidence.get(r.standard_id, [])} for r in self.rows
            ],
        }

    @property
    def fingerprint(self) -> str:
        return ReportFingerprint.of(self.content())

    def to_dict(self) -> dict:
        return {**self.content(), "fingerprint": {"algorithm": "sha256", "value": self.fingerprint}}
