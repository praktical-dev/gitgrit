from __future__ import annotations

from datetime import datetime

from app.domain.delivery import DeploymentEvent, DeploymentStrategy
from app.domain.models import ArtifactCommit, Project


class UploadedVersions:
    """A project of uploaded builds ships what it uploads: each version
    uploaded to its default branch is a delivery. Uploading the same bytes
    again is the same version, so it counts once, when first uploaded."""

    strategy = DeploymentStrategy.UPLOADS

    def __init__(self, project: Project):
        self._project = project

    def find(self, since: datetime) -> list[DeploymentEvent]:
        versions = ArtifactCommit.objects.filter(
            project=self._project, branch=self._project.default_branch, created_at__gte=since
        )
        return [
            DeploymentEvent(
                strategy=self.strategy,
                external_id=version.sha,
                sha=version.sha,
                deployed_at=version.created_at,
                ref=version.branch,
            )
            for version in versions
        ]
