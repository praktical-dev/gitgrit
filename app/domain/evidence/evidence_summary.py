from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from app.domain.evidence.evidence_standing import EvidenceStanding
from app.domain.evidence.verification_state import VerificationState as State


@dataclass(frozen=True)
class EvidenceSummary:
    """A result's evidence counted by what the verifier found."""

    verified: int = 0
    mismatched: int = 0
    unverifiable: int = 0
    pending: int = 0

    @classmethod
    def of(cls, states: Iterable[str]) -> EvidenceSummary:
        counts = Counter(State(s) for s in states)
        return cls(
            verified=counts[State.VERIFIED],
            mismatched=counts[State.MISMATCH],
            unverifiable=counts[State.UNVERIFIABLE],
            pending=counts[State.PENDING],
        )

    @classmethod
    def from_counts(cls, counts: dict) -> EvidenceSummary:
        """The summary a report wrote down: whatever is not in its other
        counts was pending."""
        known = (counts["verified"], counts["mismatched"], counts["unverifiable"])
        return cls(*known, pending=counts["total"] - sum(known))

    @property
    def total(self) -> int:
        return self.verified + self.mismatched + self.unverifiable + self.pending

    @property
    def standing(self) -> EvidenceStanding:
        if not self.total:
            return EvidenceStanding.UNSUPPORTED
        if self.mismatched:
            return EvidenceStanding.CONTESTED
        if self.verified == self.total:
            return EvidenceStanding.VERIFIED
        return EvidenceStanding.PARTIAL
