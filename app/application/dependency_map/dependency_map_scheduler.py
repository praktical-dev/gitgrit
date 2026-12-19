from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from app.application.dependency_map.dependency_map_queue import DependencyMapQueue
from app.application.dependency_map.dependency_map_settings import DependencyMapSettings

logger = logging.getLogger(__name__)


class DependencyMapScheduler:
    """At each workspace's due time, queues a check of every project with a
    repository: the job guesses only when the default branch moved (rule 2).
    The background worker calls ``run_due`` every few minutes; any number of
    workers may (row locks, skipping the ones another holds)."""

    def run_due(self, now=None) -> int:
        """Queue the checks of every due workspace and move it to its next
        time. A worker that was down runs a due workspace once, not once per
        missed time. Returns how many projects were queued."""
        from app.domain.models import DependencyMapSetting, Platform, Project, Tenant

        now = now or timezone.now()
        for tenant in Tenant.objects.filter(dependency_map_setting__isnull=True):
            DependencyMapSettings.of(tenant)  # every workspace is on by default
        with transaction.atomic():
            due = list(
                DependencyMapSetting.objects.select_for_update(skip_locked=True)
                .filter(enabled=True, next_run_at__lte=now)
            )
            for setting in due:
                setting.advance(now)
            DependencyMapSetting.objects.bulk_update(due, ["next_run_at", "last_run_at"])
        queued = 0
        for setting in due:
            ids = Project.objects.filter(tenant_id=setting.tenant_id).exclude(
                platform=Platform.ARTIFACT
            ).values_list("pk", flat=True)
            for project_id in ids:
                queued += DependencyMapQueue.enqueue(project_id, only_if_changed=True)
        if queued:
            logger.info("Queued %d dependency-map check(s)", queued)
        return queued
