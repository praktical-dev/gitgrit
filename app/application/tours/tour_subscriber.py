from __future__ import annotations

from app.application.event_bus import subscribe
from app.application.tours.member_tour import MemberTour
from app.domain.events import MemberJoined
from app.domain.models import Membership


class TourSubscriber:
    """Offers a tour to everyone who joins a workspace. The code that adds
    members publishes; it never knows about tours."""

    @staticmethod
    def on_member_joined(event: MemberJoined) -> None:
        membership = Membership.objects.filter(
            tenant_id=event.tenant_id, user_id=event.user_id
        ).first()
        if membership:
            MemberTour.offer_to(membership)

    @classmethod
    def register(cls) -> None:
        subscribe(MemberJoined, cls.on_member_joined)
