from __future__ import annotations

import logging
from typing import Callable

from app.application.delivery.delivery_sync_request import DeliverySyncRequest
from app.application.delivery.deployment_refresh import DeploymentRefresh
from app.application.delivery.pull_request_refresh import PullRequestRefresh
from app.domain.delivery import BranchPush, DeploymentStrategy, PullRequestFacts
from app.domain.events import DomainEvent
from app.models import Project

# Reads a pull request out of a webhook payload; None when it has none.
PullRequestReader = Callable[[dict], PullRequestFacts | None]
# Reads a branch push out of a webhook payload; None when it lacks one.
PushReader = Callable[[dict], BranchPush | None]

logger = logging.getLogger(__name__)

# Platform events that may mean a deployment happened or finished.
DEPLOY_EVENTS = {"release", "deployment", "deployment_status", "workflow_run"}


class DeliveryWebhook:
    """Webhook events that mean a deployment ask for a sync straight away,
    so the Delivery tab shows it within seconds instead of at the project's
    next scheduled slot: a release, a deployment's status, a finished
    workflow run, or a push to the deploy branch of a project that counts
    those pushes as its deployments. Other pushes wait for the schedule:
    syncing on every push spent the platform's rate limit and the worker's
    time. Two events are recorded from their payload alone, with no API call
    and no sync: a pull request, and a push to the default branch of a
    project whose deployments are those pushes (``BranchPush``)."""

    @classmethod
    def receive(cls, event: DomainEvent, projects, read_pull_request: PullRequestReader | None = None,
                read_push: PushReader | None = None) -> int:
        """Record the event's pull request or default-branch deployment, if
        any, and ask for a sync of each project the event touches; says how
        many syncs were asked for."""
        pull_request = read_pull_request(event.raw_payload) if read_pull_request and event.event_type == "pull_request" else None
        push = read_push(event.raw_payload) if read_push and event.event_type == "push" and not event.deleted else None
        asked = 0
        for project in projects:
            if pull_request is not None:
                PullRequestRefresh.record(project, [pull_request])
            if push is not None:
                cls._record_push(project, push)
            if cls._touches(event, project):
                DeliverySyncRequest.send(project)
                asked += 1
        return asked

    @staticmethod
    def _record_push(project: Project, push: BranchPush) -> None:
        delivery = getattr(project, "delivery", None)
        strategy = delivery.strategy if delivery else DeploymentStrategy.AUTO
        detected = delivery.detected_strategy if delivery else ""
        if push.is_deployment(strategy, detected, project.default_branch):
            DeploymentRefresh.record(project, [push.as_deployment()])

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
