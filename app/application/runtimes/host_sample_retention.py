"""Keep the worker hosts' minute samples, and the workers' registry rows, for
``HOST_SAMPLE_RETENTION_DAYS``."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.utils import timezone


class HostSampleRetention:
    @staticmethod
    def prune() -> int:
        """Remove samples, and workers last seen, before the retention."""
        from app.domain.models import HostSample, Worker

        cutoff = timezone.now() - timedelta(days=settings.HOST_SAMPLE_RETENTION_DAYS)
        deleted, _ = HostSample.objects.filter(taken_at__lt=cutoff).delete()
        Worker.objects.filter(last_seen__lt=cutoff).delete()
        return deleted
