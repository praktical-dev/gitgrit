from __future__ import annotations

from dataclasses import dataclass

from app.domain.compliance import Conclusion as C


@dataclass(frozen=True)
class OutcomeTally:
    """One part of a workspace report's bar and legend: how many checks came
    out this way."""

    label: str
    count: int
    tone: str  # success, error, warning or none

    @classmethod
    def all_of(cls, counts: dict) -> list[OutcomeTally]:
        """Every outcome that happened, met first; met and failed always show."""
        parts = (
            ("met", "success", (C.HOLDS, C.HOLDS_UNVERIFIED)),
            ("failed", "error", (C.FAILS,)),
            ("with contradicted evidence", "error", (C.CONTESTED,)),
            ("errored", "warning", (C.ERROR,)),
            ("not checked", "none", (C.NOT_RUN, C.NOT_CHECKED)),
        )
        tallies = [cls(label, sum(counts.get(c.value, 0) for c in of), tone) for label, tone, of in parts]
        return [t for t in tallies if t.count or t.label in ("met", "failed")]
