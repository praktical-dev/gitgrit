from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HighlightedLine:
    """One numbered line of a proof, split around the evidence span: the
    text before it, the span's part on this line, and the text after."""

    number: int
    before: str
    marked: str
    after: str
    in_span: bool
