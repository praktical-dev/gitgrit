from __future__ import annotations

from dataclasses import dataclass

from app.presentation.tours.tour_click import TourClick
from app.presentation.tours.tour_spot import TourSpot


@dataclass(frozen=True)
class StepGuide:
    """What a tour step says: its ``spots``, in order, on the pages it
    happens on. Anywhere else, its ``title``, ``body`` and the ``way`` there:
    the clicks, in order, a member would make without the tour. The tour never
    opens a page for them, so they learn where things are. The furthest click
    they can see is the one to make next. A step in the top bar needs no way."""

    title: str
    body: str
    way: tuple[TourClick, ...]
    spots: tuple[TourSpot, ...]

    def spots_on(self, page: str) -> list[TourSpot]:
        return [spot for spot in self.spots if spot.is_on(page)]
