"""Keep the worker host's minute samples for ``HOST_SAMPLE_RETENTION_DAYS``."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.utils import timezone


class HostSampleRetention:
    @staticmethod
    def prune() -> int:
        from app.domain.models import HostSample

        cutoff = timezone.now() - timedelta(days=settings.HOST_SAMPLE_RETENTION_DAYS)
        deleted, _ = HostSample.objects.filter(taken_at__lt=cutoff).delete()
        return deleted
