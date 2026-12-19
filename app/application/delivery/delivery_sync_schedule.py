from __future__ import annotations

from datetime import datetime, timedelta

from django.conf import settings
from django.db.models import F, Q

from app.domain.delivery import SyncPolicy
from app.models import Platform, Project


class DeliverySyncSchedule:
    """Which projects are due a scheduled delivery sync, each at its own slot
    inside the interval (``SyncPolicy``). The interval is
    ``GITGRIT_DELIVERY_SYNC_MINUTES`` (60 by default)."""

    @staticmethod
    def policy() -> SyncPolicy:
        return SyncPolicy(interval=timedelta(minutes=settings.GITGRIT_DELIVERY_SYNC_MINUTES))

    @classmethod
    def due(cls, now: datetime) -> list[Project]:
        """Git projects never synced, or whose slot came round since their
        last sync (``SyncPolicy.is_due``). One asked for within the interval
        and still under way is left alone; one asked for longer ago than
        that is asked for again, in case its job was lost. Uploaded builds
        have nothing to sync."""
        policy = cls.policy()
        cutoff = now - policy.interval
        under_way = Q(delivery__refresh_requested_at__gt=cutoff) & (
            Q(delivery__refreshed_at__isnull=True)
            | Q(delivery__refreshed_at__lt=F("delivery__refresh_requested_at"))
        )
        candidates = (
            Project.objects.exclude(platform=Platform.ARTIFACT)
            .exclude(under_way)
            .select_related("delivery")
            .order_by("pk")
        )
        return [
            project for project in candidates
            if policy.is_due(project.pk, cls._synced_at(project), now)
        ]

    @staticmethod
    def _synced_at(project: Project) -> datetime | None:
        delivery = getattr(project, "delivery", None)
        return delivery.refreshed_at if delivery else None
