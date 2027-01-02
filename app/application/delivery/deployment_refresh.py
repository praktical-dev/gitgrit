from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from django.utils import timezone

from app.application.delivery.deployment_sources import DeploymentSources
from app.application.delivery.rate_limited import RateLimited
from app.application.delivery.source_unavailable import SourceUnavailable
from app.application.delivery.token_refused import TokenRefused
from app.domain.delivery import DeploymentEvent, DeploymentStrategy
from app.domain.delivery.branch_push import WEBHOOK_PREFIX
from app.domain.delivery.deployment_frequency import WEEKS
from app.models import DeliverySettings, Deployment, Project

# A week more than the frequency window, so a refresh late on the window's
# first day still has all of it.
LOOKBACK = timedelta(weeks=WEEKS + 1)

SourcesFor = Callable[[Project, DeliverySettings], DeploymentSources]


class DeploymentRefresh:
    """Looks for a project's deployments with its strategy (or, set to
    detect, with the first strategy that finds any) and records them.
    Recording is idempotent: a deployment found again updates in place."""

    def __init__(self, sources_for: SourcesFor, now: Callable[[], datetime] = timezone.now):
        self._sources_for = sources_for
        self._now = now

    def run(self, project: Project, settings: DeliverySettings, problems: list[str]) -> DeploymentStrategy | None:
        """Record what the strategy finds and return the strategy, or None
        when it could not be read (``problems`` says why)."""
        since = self._now() - LOOKBACK
        try:
            sources = self._sources_for(project, settings)
            strategy, events = self._find(sources, settings, since, problems, uploaded=project.is_artifact)
        except TokenRefused:
            raise
        except SourceUnavailable as unavailable:
            problems.append(str(unavailable))
            return None
        self.record(project, events)
        return strategy

    def _find(
        self,
        sources: DeploymentSources,
        settings: DeliverySettings,
        since: datetime,
        problems: list[str],
        uploaded: bool = False,
    ) -> tuple[DeploymentStrategy, list[DeploymentEvent]]:
        if settings.strategy != DeploymentStrategy.AUTO:
            chosen = DeploymentStrategy(settings.strategy)
            return chosen, sources.for_strategy(chosen).find(since)
        order = DeploymentStrategy.detection_order(uploaded)
        for strategy in order[:-1]:
            try:
                events = sources.for_strategy(strategy).find(since)
            except (RateLimited, TokenRefused):
                raise
            except SourceUnavailable as unavailable:
                problems.append(str(unavailable))
                continue
            if any(event.succeeded for event in events):
                return strategy, events
        fallback = order[-1]
        return fallback, sources.for_strategy(fallback).find(since)

    @staticmethod
    def record(project: Project, events: list[DeploymentEvent]) -> None:
        """Store deployments, updating those already found. A push a webhook
        recorded (``push:<sha>``, ``BranchPush``) gives way to the same push
        found here under the platform's own id, so it never counts twice."""
        webhook_rows = Deployment.objects.filter(
            project=project, external_id__startswith=WEBHOOK_PREFIX,
            sha__in=[e.sha for e in events if not e.external_id.startswith(WEBHOOK_PREFIX)],
        )
        webhook_rows.filter(strategy__in={e.strategy.value for e in events}).delete()
        Deployment.objects.bulk_create(
            [
                Deployment(
                    project=project,
                    strategy=event.strategy.value,
                    external_id=event.external_id,
                    sha=event.sha,
                    ref=event.ref,
                    environment=event.environment,
                    deployed_at=event.deployed_at,
                    succeeded=event.succeeded,
                )
                for event in events
            ],
            update_conflicts=True,
            unique_fields=["project", "strategy", "external_id"],
            update_fields=["sha", "ref", "environment", "deployed_at", "succeeded"],
        )
