from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.models import Project
from app.presentation.tours.tour_spot import TourSpot


@dataclass(frozen=True)
class StepGuide:
    """What a tour step says: its ``spots``, in order, on the pages it
    happens on, and from any other page its ``title``, ``body`` and a link
    there. ``url`` and ``link`` are given the workspace's newest project (or
    None), for the steps that are about one."""

    title: str
    body: str
    link: str
    url: Callable[[Project | None], str]
    spots: tuple[TourSpot, ...]

    def spots_on(self, page: str) -> list[TourSpot]:
        return [spot for spot in self.spots if spot.page == page]
