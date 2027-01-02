from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from app.domain.models import TourRun


class TourRunRetention:
    """After ``TOUR_RUN_RETENTION_DAYS``, or once the account is gone, a run
    keeps only its numbers: no person, no workspace and no comment."""

    @staticmethod
    def forget_people() -> int:
        cutoff = timezone.now() - timedelta(days=settings.TOUR_RUN_RETENTION_DAYS)
        old = TourRun.objects.filter(Q(started_at__lt=cutoff) | Q(user=None))
        return old.exclude(user=None, tenant=None, comment="").update(
            user=None, tenant=None, comment=""
        )
