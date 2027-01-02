from __future__ import annotations

from dataclasses import dataclass


ANY_PAGE = ""


@dataclass(frozen=True)
class TourSpot:
    """One tooltip: what it says about the element ``anchor`` selects on
    ``page`` (a URL name, or ANY_PAGE for the top bar). An anchor is a CSS selector, or several joined by
    ", ", the preferred one first. ``until`` is a selector: once
    it matches, the member has moved past this spot. ``body`` is our own HTML,
    never anything a user typed."""

    page: str
    anchor: str
    title: str
    body: str
    until: str = ""

    def is_on(self, page: str) -> bool:
        return self.page in (page, ANY_PAGE)

    def as_data(self) -> dict:
        return {"anchor": self.anchor, "title": self.title, "body": self.body, "until": self.until}
