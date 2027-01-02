from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.domain.compliance.conclusion import Conclusion
from app.domain.evidence import EvidenceSummary
from app.domain.importance import Importance


@dataclass(frozen=True)
class ControlResult:
    """One attached standard in a report: its latest result on the
    project's branch and the evidence behind it (rule 1)."""

    standard_id: str
    standard_name: str
    importance: Importance | None  # None when it is not attached
    status: str | None  # passed / failed / error; None when it has not run
    score: int | None
    message: str
    ran_at: datetime | None
    revision: str
    standard_version: int | None
    evidence: EvidenceSummary
    execution_id: str | None = None
    # Whether the standard is for this project at all (its languages).
    applies: bool = True
    # Whether it is attached to the project, so something runs it.
    attached: bool = True

    @property
    def conclusion(self) -> Conclusion:
        return Conclusion.of(self.status, self.evidence.standing, self.applies, self.attached)

    @property
    def is_exception(self) -> bool:
        return self.conclusion.is_exception

    def sort_key(self):
        return (self.conclusion.rank, list(Importance).index(self.importance) if self.importance else len(Importance), self.standard_name.lower())

    def to_dict(self) -> dict:
        return {
            "standard_id": self.standard_id,
            "standard": self.standard_name,
            "importance": self.importance.value if self.importance else None,
            "status": self.status or "not_run",
            "score": self.score,
            "message": self.message,
            "ran_at": self.ran_at.isoformat() if self.ran_at else None,
            "revision": self.revision,
            "standard_version": self.standard_version,
            "execution_id": self.execution_id,
            "conclusion": self.conclusion.value,
            "evidence": {
                "standing": self.evidence.standing.value,
                "total": self.evidence.total,
                "verified": self.evidence.verified,
                "mismatched": self.evidence.mismatched,
                "unverifiable": self.evidence.unverifiable,
            },
        }

    @classmethod
    def from_dict(cls, data: dict) -> ControlResult:
        """The result ``to_dict`` wrote down, to show a saved report again."""
        conclusion = Conclusion(data["conclusion"])
        return cls(
            standard_id=data["standard_id"],
            standard_name=data["standard"],
            importance=Importance(data["importance"]) if data["importance"] else None,
            status=None if data["status"] == "not_run" else data["status"],
            score=data["score"],
            message=data["message"],
            ran_at=datetime.fromisoformat(data["ran_at"]) if data["ran_at"] else None,
            revision=data["revision"],
            standard_version=data["standard_version"],
            evidence=EvidenceSummary.from_counts(data["evidence"]),
            execution_id=data["execution_id"],
            applies=conclusion is not Conclusion.DOES_NOT_APPLY,
            attached=conclusion is not Conclusion.NOT_CHECKED,
        )
