from __future__ import annotations

from dataclasses import dataclass

from app.domain.evidence import EvidenceKind, TextSpan, VerificationState
from app.domain.models import Evidence, Project
from app.presentation.evidence.highlighted_lines import HighlightedLines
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

    @property
    def marked_span(self) -> TextSpan | None:
        """What to mark in the proof: the exact span, else the lines read."""
        row = self.row
        if row.span is not None:
            return row.span
        if row.observed_start_line is None:
            return None
        last = row.observed.split("\n")[-1] if row.observed else ""
        return TextSpan(row.observed_start_line, 1, row.observed_end_line, len(last) + 1)

    @property
    def proof_lines(self):
        """The lines around the evidence as the verifier read them, the span
        marked: the proof."""
        row = self.row
        if row.context and row.context_start_line:
            return HighlightedLines.of(row.context, row.context_start_line, self.marked_span)
        if row.observed and row.observed_start_line:
            return HighlightedLines.of(row.observed, row.observed_start_line, self.marked_span)
        return []

    @property
    def preview_lines(self):
        """A few lines of the proof around the span, for lists."""
        return HighlightedLines.around(self.proof_lines)

    @property
    def has_proof(self) -> bool:
        return bool(self.proof_lines) or bool(self.matches)
