from __future__ import annotations

from dataclasses import dataclass


def normalise(text: str) -> str:
    """``text`` with Windows and old Mac line endings made ``\\n``."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


@dataclass(frozen=True)
class TextSpan:
    """Where a quote sits in a file, as two cursors (rule 1): the start
    cursor is just before the span's first character, the end cursor just
    after its last. Lines and columns count from 1, as editors show a cursor
    (``Ln 3, Col 5``); a column counts characters, so the end column of a
    span ending a line is the line's length plus one."""

    start_line: int
    start_column: int
    end_line: int
    end_column: int

    @property
    def label(self) -> str:
        """``3:5-3:17``: start cursor, end cursor."""
        return f"{self.start_line}:{self.start_column}-{self.end_line}:{self.end_column}"

    @property
    def is_empty(self) -> bool:
        return (self.start_line, self.start_column) == (self.end_line, self.end_column)

    def is_ordered(self) -> bool:
        return (self.start_line, self.start_column) <= (self.end_line, self.end_column)

    def extract(self, file_text: str) -> str | None:
        """The text between the two cursors, or None when a cursor falls
        outside the file (past its last line, or past the end of a line)."""
        lines = normalise(file_text).split("\n")
        if not self.is_ordered() or self.end_line > len(lines):
            return None
        first, last = lines[self.start_line - 1], lines[self.end_line - 1]
        if self.start_column > len(first) + 1 or self.end_column > len(last) + 1:
            return None
        if self.start_line == self.end_line:
            return first[self.start_column - 1 : self.end_column - 1]
        middle = lines[self.start_line : self.end_line - 1]
        return "\n".join([first[self.start_column - 1 :], *middle, last[: self.end_column - 1]])

    @classmethod
    def find(cls, quote: str, file_text: str, within: tuple[int, int] | None = None) -> TextSpan | None:
        """The first place ``quote`` appears exactly (line endings aside) in
        ``file_text``, or in its lines ``within`` (inclusive) when given."""
        needle = normalise(quote).strip("\n")
        if not needle:
            return None
        lines = normalise(file_text).split("\n")
        first = within[0] if within else 1
        last = within[1] if within else len(lines)
        window = "\n".join(lines[first - 1 : last])
        index = window.find(needle)
        if index < 0:
            return None
        start = cls._cursor(window, index, first)
        end = cls._cursor(window, index + len(needle), first)
        return cls(start[0], start[1], end[0], end[1])

    @staticmethod
    def _cursor(window: str, index: int, first_line: int) -> tuple[int, int]:
        before = window[:index]
        return first_line + before.count("\n"), index - (before.rfind("\n") + 1) + 1
