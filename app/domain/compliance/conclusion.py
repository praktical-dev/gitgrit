from __future__ import annotations

from enum import StrEnum

from app.domain.evidence import EvidenceStanding


class Conclusion(StrEnum):
    """What a report concludes about one attached standard (rule 2). The
    declaration order is the display order: what needs attention first."""

    FAILS = "fails"
    CONTESTED = "contested"
    ERROR = "error"
    NOT_RUN = "not_run"
    NOT_CHECKED = "not_checked"
    HOLDS_UNVERIFIED = "holds_unverified"
    HOLDS = "holds"
    DOES_NOT_APPLY = "does_not_apply"

    @classmethod
    def of(
        cls, status: str | None, standing: EvidenceStanding, applies: bool = True, attached: bool = True
    ) -> Conclusion:
        if not status:
            if not applies:
                return cls.DOES_NOT_APPLY
            return cls.NOT_RUN if attached else cls.NOT_CHECKED
        if standing is EvidenceStanding.CONTESTED:
            return cls.CONTESTED
        if status == "skipped":
            return cls.DOES_NOT_APPLY
        if status == "error":
            return cls.ERROR
        if status == "failed":
            return cls.FAILS
        if standing is EvidenceStanding.VERIFIED:
            return cls.HOLDS
        return cls.HOLDS_UNVERIFIED

    @property
    def holds(self) -> bool:
        return self in (Conclusion.HOLDS, Conclusion.HOLDS_UNVERIFIED)

    @property
    def is_exception(self) -> bool:
        """Rule 3: it should hold and does not."""
        return not self.holds and self is not Conclusion.DOES_NOT_APPLY

    @property
    def rank(self) -> int:
        return list(Conclusion).index(self)

    @property
    def label(self) -> str:
        return {
            Conclusion.FAILS: "Does not hold",
            Conclusion.CONTESTED: "Evidence contradicted",
            Conclusion.ERROR: "Could not be checked",
            Conclusion.NOT_RUN: "Not run",
            Conclusion.NOT_CHECKED: "Not checked",
            Conclusion.HOLDS_UNVERIFIED: "Holds, evidence incomplete",
            Conclusion.HOLDS: "Holds",
            Conclusion.DOES_NOT_APPLY: "Does not apply",
        }[self]

    @property
    def description(self) -> str:
        return {
            Conclusion.FAILS: "The standard failed on the project.",
            Conclusion.CONTESTED: "Cited evidence does not match the files; review before relying on this result.",
            Conclusion.ERROR: "The standard errored, so the project was not checked.",
            Conclusion.NOT_RUN: "Attached, but no result on the project's branch yet.",
            Conclusion.NOT_CHECKED: "The standard is not attached to this project, so nothing checks it here.",
            Conclusion.HOLDS_UNVERIFIED: "Passed, but not every piece of evidence was verified (or none was recorded).",
            Conclusion.HOLDS: "Passed, and GitGrit verified every piece of evidence against the files.",
            Conclusion.DOES_NOT_APPLY: "Nothing in this project is what the standard is about, so it counts neither for nor against it.",
        }[self]
