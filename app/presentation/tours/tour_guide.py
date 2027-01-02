from __future__ import annotations

from app.application.tours import MemberTour
from app.domain.models import Membership
from app.presentation.tours.step_guides import STEP_GUIDES


class TourGuide:
    """A member's tour as the page shows it: the step they are on, its
    tooltips on this page, and the way to it from any other page."""

    def __init__(self, membership: Membership, member_tour: MemberTour):
        self._membership = membership
        self._tour = member_tour
        self._guide = STEP_GUIDES[member_tour.tour.key][member_tour.step.key]

    @classmethod
    def of(cls, membership: Membership | None) -> TourGuide | None:
        """None when there is nothing to show: no running tour, or someone
        helping in a workspace they are not a member of."""
        if membership is None:
            return None
        member_tour = MemberTour(membership)
        return cls(membership, member_tour) if member_tour.step else None

    def on(self, page: str) -> dict:
        """What the tour's script draws on ``page`` (a URL name)."""
        tour, step = self._tour.tour, self._tour.step
        return {
            "step": step.key,
            "number": tour.number_of(step),
            "total": len(tour.steps),
            "asks": step.asks_for_action,
            "putOff": step.key in self._membership.tour_passed,
            "last": step is tour.steps[-1],
            "spots": [spot.as_data() for spot in self._guide.spots_on(page)],
            "way": {
                "title": self._guide.title,
                "body": self._guide.body,
                "clicks": [click.as_data() for click in self._guide.way],
            },
        }
