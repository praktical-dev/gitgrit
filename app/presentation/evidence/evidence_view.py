from __future__ import annotations

from dataclasses import dataclass

from app.domain.evidence import EvidenceKind, VerificationState
from app.domain.models import Evidence, Project
from app.presentation.evidence.source_link import SourceLink


@dataclass(frozen=True)
class EvidenceView:
    """One evidence item as a page shows it."""

    row: Evidence
    url: str

    @classmethod
    def all_of(cls, execution) -> list[EvidenceView]:
        project: Project = execution.project
        return [cls(row, SourceLink.of(row, project)) for row in execution.evidence.all()]

    @property
    def is_quote(self) -> bool:
        return self.row.kind == EvidenceKind.QUOTE

    @property
    def verified(self) -> bool:
        return self.row.state == VerificationState.VERIFIED

    @property
    def mismatch(self) -> bool:
        return self.row.state == VerificationState.MISMATCH

    @property
    def quote_lines(self) -> list[str]:
        return self.row.quote.replace("\r\n", "\n").split("\n")

    @property
    def matches(self) -> list[str]:
        """The paths a present/absent check found."""
        return [p for p in self.row.observed.split("\n") if p] if not self.is_quote else []

    @property
    def short_sha(self) -> str:
        return self.row.content_sha256[:12]
