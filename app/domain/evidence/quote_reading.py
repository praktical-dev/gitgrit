from __future__ import annotations

from app.domain.evidence.evidence_item import EvidenceItem
from app.domain.evidence.evidence_limits import EvidenceLimits
from app.domain.evidence.quote_text import QuoteText
from app.domain.evidence.text_span import TextSpan, normalise
from app.domain.evidence.verification import Verification
from app.domain.evidence.verification_state import VerificationState as State


class QuoteReading:
    """One quote checked against one file's text (rule 3)."""

    def __init__(self, item: EvidenceItem, text: str, digest: str, limits: EvidenceLimits):
        self.item, self.text, self.digest, self.limits = item, text, digest, limits
        self.quote = QuoteText.of(item.quote)
        self.total = QuoteText.line_count(text)

    def at_span(self, span: TextSpan) -> Verification:
        at = span.extract(self.text)
        if at is None:
            return self._mismatch(
                f"{self.item.path} has no position {span.label}: the cited cursor is outside the file.",
                shown=None,
            )
        if normalise(at) == normalise(self.item.quote) or QuoteText.of(at) == self.quote:
            return self._verified(f"{self.item.path} {span.label} is exactly the quoted text.", span)
        return self._mismatch(f"{self.item.path} {span.label} says something else.", shown=span)

    def at_lines(self) -> Verification:
        start, end = self.item.start_line, self.item.end_line
        if end > self.total:
            return self._mismatch(f"{self.item.path} has only {self.total} lines.", shown=None)
        if self.quote.found_in(QuoteText.of(QuoteText.lines_of(self.text, start, end))):
            span = TextSpan.find(self.item.quote, self.text, within=(start, end))
            return self._verified(f"{self.item.path} {self.item.lines_label} holds the quoted text.", span, (start, end))
        return self._mismatch(
            f"{self.item.path} {self.item.lines_label} says something else.",
            shown=TextSpan(start, 1, end, len(QuoteText.lines_of(self.text, end, end)) + 1),
        )

    def anywhere(self) -> Verification:
        span = TextSpan.find(self.item.quote, self.text)
        lines = (span.start_line, span.end_line) if span else self.quote.locate(self.text)
        if lines is None:
            return Verification(
                State.MISMATCH, note=f"The quoted text is not in {self.item.path}.", content_sha256=self.digest
            )
        where = f"L{lines[0]}" + (f"-L{lines[1]}" if lines[1] != lines[0] else "")
        return self._verified(f"Found the quoted text in {self.item.path} at {where}.", span, lines)

    def _verified(self, note: str, span: TextSpan | None, lines: tuple[int, int] | None = None) -> Verification:
        lines = (span.start_line, span.end_line) if span else lines
        return Verification(State.VERIFIED, note=note, content_sha256=self.digest, **self._observed(lines, span))

    def _mismatch(self, problem: str, shown: TextSpan | None) -> Verification:
        """A quote not where it says: what is really there (``shown``), and
        where (if anywhere) the quoted text is."""
        elsewhere = TextSpan.find(self.item.quote, self.text)
        if elsewhere is not None:
            note = f"{problem} The quoted text is at {elsewhere.label}."
        elif self.quote.locate(self.text):
            first, last = self.quote.locate(self.text)
            note = f"{problem} The quoted text is at L{first}" + (f"-L{last}." if last != first else ".")
        else:
            note = f"{problem} The quoted text is nowhere in the file."
        lines = (shown.start_line, shown.end_line) if shown else None
        return Verification(State.MISMATCH, note=note, content_sha256=self.digest, **self._observed(lines, shown))

    def _observed(self, lines, span: TextSpan | None) -> dict:
        if not lines:
            return {}
        first = max(1, lines[0] - self.limits.context_lines)
        last = min(self.total, lines[1] + self.limits.context_lines)
        return {
            "observed": QuoteText.lines_of(self.text, *lines)[: self.limits.max_quote_chars],
            "observed_start_line": lines[0],
            "observed_end_line": lines[1],
            "observed_start_column": span.start_column if span else None,
            "observed_end_column": span.end_column if span else None,
            "context": QuoteText.lines_of(self.text, first, last)[: self.limits.max_context_chars],
            "context_start_line": first,
        }
