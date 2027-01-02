from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TourClick:
    """One click on the way to a step: the element to click (``anchor``, a CSS
    selector) and ``say``, our own HTML telling the member to click it."""

    anchor: str
    say: str

    def as_data(self) -> dict:
        return {"anchor": self.anchor, "say": self.say}
