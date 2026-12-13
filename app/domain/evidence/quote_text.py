from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuoteText:
    """Text as the verifier compares it: lines, with Windows line endings and
    trailing spaces put aside (rule 3). Indentation and inner spacing count:
    a quote must say exactly what the file says."""

    lines: tuple[str, ...]

    @classmethod
    def of(cls, text: str) -> QuoteText:
        normalised = text.replace("\r\n", "\n").replace("\r", "\n")
        lines = [line.rstrip() for line in normalised.split("\n")]
        while lines and not lines[-1]:
            lines.pop()
        while lines and not lines[0]:
            lines.pop(0)
        return cls(tuple(lines))

    @property
    def is_blank(self) -> bool:
        return not any(line.strip() for line in self.lines)

    def found_in(self, other: QuoteText) -> bool:
        """Is this text inside ``other``? A one-line quote may be part of a
        line; a longer one must match whole inner lines, and its first and
        last lines may be the ends of the lines around it."""
        if not self.lines:
            return False
        if len(self.lines) == 1:
            return any(self.lines[0] in line for line in other.lines)
        return self._first_match(other.lines) is not None

    def locate(self, file_text: str) -> tuple[int, int] | None:
        """The first lines (1-based, inclusive) of ``file_text`` that hold
        this text, or None when it is not in the file."""
        file_lines = QuoteText._raw_lines(file_text)
        if len(self.lines) == 1:
            for number, line in enumerate(file_lines, 1):
                if self.lines[0] in line:
                    return number, number
            return None
        start = self._first_match(file_lines)
        return None if start is None else (start + 1, start + len(self.lines))

    def _first_match(self, lines) -> int | None:
        span = len(self.lines)
        first, *middle, last = self.lines
        for i in range(len(lines) - span + 1):
            window = lines[i : i + span]
            if (
                window[0].endswith(first)
                and list(window[1:-1]) == middle
                and window[-1].startswith(last)
            ):
                return i
        return None

    @staticmethod
    def _raw_lines(text: str) -> list[str]:
        """``text``'s lines as numbered in the file (blank ones kept)."""
        return [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]

    @staticmethod
    def lines_of(text: str, start: int, end: int) -> str:
        """Lines ``start``..``end`` (1-based, inclusive) of ``text``, as the
        file has them (trailing spaces aside)."""
        return "\n".join(QuoteText._raw_lines(text)[start - 1 : end])

    @staticmethod
    def line_count(text: str) -> int:
        """Lines as an editor numbers them: a final newline ends the last
        line, it does not start another."""
        lines = QuoteText._raw_lines(text)
        return len(lines) - 1 if len(lines) > 1 and lines[-1] == "" else len(lines)
