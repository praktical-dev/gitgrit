from __future__ import annotations

from app.application.delivery import DeploymentSource, SourceUnavailable
from app.domain.delivery import DeploymentStrategy
from app.infrastructure.delivery.reported_deployments import ReportedDeployments
from app.infrastructure.delivery.uploaded_versions import UploadedVersions
from app.models import Project


class UploadedBuildSources:
    """Deployment sources for a project of uploaded builds: the versions
    uploaded to it, or what a pipeline reports to the GitGrit API."""

    def __init__(self, project: Project):
        self._project = project

    def for_strategy(self, strategy: DeploymentStrategy) -> DeploymentSource:
        if strategy is DeploymentStrategy.UPLOADS:
            return UploadedVersions(self._project)
        if strategy is DeploymentStrategy.REPORTED:
            return ReportedDeployments()
        raise SourceUnavailable(
            f"{strategy.label} needs a Git repository; this project's versions are uploaded."
        )
