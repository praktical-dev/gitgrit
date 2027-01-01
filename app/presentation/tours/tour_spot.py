from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TourSpot:
    """One tooltip: what it says about the element ``anchor`` (a CSS
    selector) selects on ``page`` (a URL name). ``until`` is a selector: once
    it matches, the member has moved past this spot. ``body`` is our own HTML,
    never anything a user typed."""

    page: str
    anchor: str
    title: str
    body: str
    until: str = ""

    def as_data(self) -> dict:
        return {"anchor": self.anchor, "title": self.title, "body": self.body, "until": self.until}
