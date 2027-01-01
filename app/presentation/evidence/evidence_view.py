from __future__ import annotations

from dataclasses import dataclass

from app.domain.evidence import EvidenceKind, TextSpan, VerificationState
from app.domain.models import Evidence, Project
from app.presentation.evidence.glob_label import GlobLabel
from app.presentation.evidence.highlighted_lines import HighlightedLines
from app.presentation.evidence.source_link import SourceLink


@dataclass(frozen=True)
class EvidenceView:
    """One evidence item as a page shows it."""

    row: Evidence
    url: str
    # The Git platform ``url`` opens, by name ("GitHub").
    platform: str = ""
    # Whether its proof can still be opened: a saved report outlives the run.
    can_open: bool = True

    @classmethod
    def all_of(cls, execution) -> list[EvidenceView]:
        project: Project = execution.project
        platform = project.get_platform_display()
        return [cls(row, SourceLink.of(row, project), platform) for row in execution.evidence.all()]

    @property
    def location(self) -> str:
        """Where it points, as a person reads it; "/" marks a path read from
        the repository's root."""
        root = "/" if self.row.scope == "repository" else ""
        return root + GlobLabel.of(self.row.location)

    @property
    def note(self) -> str:
        """What the verifier found, its globs readable too."""
        return GlobLabel.readable(self.row.note)

    @property
    def says_more(self) -> bool:
        """Whether the note adds to what the item already shows."""
        return not self.verified or self.row.kind == EvidenceKind.FILE_ABSENT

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
    def other_matches(self) -> bool:
        """Whether the files found say more than the path cited (a glob, or
        several files)."""
        return bool(self.matches) and self.matches != [self.row.path]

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
    def has_file(self) -> bool:
        """Whether GitGrit can show the whole file this cites (read again at
        the run's revision), as for a quote it could read."""
        return self.is_quote and self.row.state != VerificationState.UNVERIFIABLE

    @property
    def location_title(self) -> str:
        """Where the location points, in words."""
        row = self.row
        span = row.span
        if span is not None:
            return (
                f"From line {span.start_line}, column {span.start_column} "
                f"to line {span.end_line}, column {span.end_column}"
            )
        start = row.observed_start_line or row.start_line
        end = row.observed_end_line or row.end_line
        if start and end and end != start:
            return f"Lines {start} to {end}"
        if start:
            return f"Line {start}"
        return row.path

    @property
    def has_proof(self) -> bool:
        return bool(self.proof_lines) or bool(self.matches)
