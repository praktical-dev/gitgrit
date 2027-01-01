from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.domain.delivery.deployment_event import DeploymentEvent
from app.domain.delivery.deployment_strategy import DeploymentStrategy

# A deployment recorded from a push webhook is keyed by its commit, as
# "push:<sha>": the webhook does not carry the id the platform's activity
# list gives the same push, which the hourly sync records it under.
WEBHOOK_PREFIX = "push:"


@dataclass(frozen=True)
class BranchPush:
    """A push to a branch, as a webhook told it: the branch, the commit it
    left at the branch's tip, and when it was pushed.

    Rules:

    1. A push to the default branch is a deployment when the project counts
       those pushes (``DEFAULT_BRANCH``), or detects its strategy (``AUTO``)
       and the last sync found nothing better than the default branch.
    2. It is recorded from the webhook alone, as ``push:<sha>``. When the
       hourly sync finds the same push, its row replaces this one
       (``DeploymentRefresh``), so a push never counts twice.
    """

    branch: str
    sha: str
    pushed_at: datetime

    def is_deployment(self, strategy: str, detected: str, default_branch: str) -> bool:
        if not default_branch or self.branch != default_branch:
            return False
        if strategy == DeploymentStrategy.DEFAULT_BRANCH:
            return True
        return strategy == DeploymentStrategy.AUTO and detected == DeploymentStrategy.DEFAULT_BRANCH

    def as_deployment(self) -> DeploymentEvent:
        return DeploymentEvent(
            strategy=DeploymentStrategy.DEFAULT_BRANCH, external_id=WEBHOOK_PREFIX + self.sha,
            sha=self.sha, deployed_at=self.pushed_at, ref=self.branch,
        )
