from __future__ import annotations

from app.domain.evidence import TextSpan
from app.presentation.evidence.highlighted_line import HighlightedLine


class HighlightedLines:
    """Numbered lines with an evidence span marked across them: from the
    start cursor on its first line to the end cursor on its last."""

    @staticmethod
    def of(text: str, first_line: int, span: TextSpan | None) -> list[HighlightedLine]:
        rows = []
        for number, line in enumerate(text.replace("\r\n", "\n").split("\n"), first_line):
            if span is None or not span.start_line <= number <= span.end_line:
                rows.append(HighlightedLine(number, line, "", "", False))
                continue
            start = span.start_column - 1 if number == span.start_line else 0
            end = span.end_column - 1 if number == span.end_line else len(line)
            rows.append(HighlightedLine(number, line[:start], line[start:end], line[end:], True))
        return rows

    @staticmethod
    def around(rows: list[HighlightedLine], margin: int = 1, most: int = 8) -> list[HighlightedLine]:
        """The rows of the span and ``margin`` lines each side, at most
        ``most`` rows: the preview shown in a list."""
        marked = [i for i, r in enumerate(rows) if r.in_span]
        if not marked:
            return rows[:most]
        first = max(0, marked[0] - margin)
        return rows[first : min(len(rows), marked[-1] + margin + 1, first + most)]
