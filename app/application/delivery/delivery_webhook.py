from __future__ import annotations

import logging
from typing import Callable

from app.application.delivery.delivery_sync_request import DeliverySyncRequest
from app.application.delivery.pull_request_refresh import PullRequestRefresh
from app.domain.delivery import DeploymentStrategy, PullRequestFacts
from app.domain.events import DomainEvent
from app.models import Project

# Reads a pull request out of a webhook payload; None when it has none.
PullRequestReader = Callable[[dict], PullRequestFacts | None]

logger = logging.getLogger(__name__)

# Platform events that may mean a deployment happened or finished.
DEPLOY_EVENTS = {"release", "deployment", "deployment_status", "workflow_run"}


class DeliveryWebhook:
    """Webhook events that mean a deployment ask for a sync straight away,
    so the Delivery tab shows it within seconds instead of at the project's
    next scheduled slot: a release, a deployment's status, a finished
    workflow run, or a push to the deploy branch of a project that counts
    those pushes as its deployments. Other pushes, the default branch's
    included, wait for the schedule: syncing on every push spent the
    platform's rate limit and the worker's time. A pull request event is
    recorded from its payload alone, with no API call."""

    @classmethod
    def receive(cls, event: DomainEvent, projects, read_pull_request: PullRequestReader | None = None) -> int:
        """Record the event's pull request, if any, and ask for a sync of
        each project the event touches; says how many syncs were asked for."""
        pull_request = read_pull_request(event.raw_payload) if read_pull_request and event.event_type == "pull_request" else None
        asked = 0
        for project in projects:
            if pull_request is not None:
                PullRequestRefresh.record(project, [pull_request])
            if cls._touches(event, project):
                DeliverySyncRequest.send(project)
                asked += 1
        return asked

    @staticmethod
    def _touches(event: DomainEvent, project: Project) -> bool:
        if event.event_type in DEPLOY_EVENTS:
            return True
        if event.event_type != "push" or event.deleted or not event.ref:
            return False
        delivery = getattr(project, "delivery", None)
        if delivery is None or delivery.strategy != DeploymentStrategy.DEPLOY_BRANCH or not delivery.deploy_branch:
            return False
        return event.ref.removeprefix("refs/heads/") == delivery.deploy_branch
