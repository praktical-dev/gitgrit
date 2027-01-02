from __future__ import annotations

import logging
import threading

from app.domain.evidence import PathScope, RootedSource, Source
from app.domain.models import Project
from app.infrastructure.commit_files import DownloadedCommit, DownloadedSource
from app.infrastructure.evidence import DirectorySource, PlatformSource
from app.infrastructure.platform_client import get_platform_client

logger = logging.getLogger(__name__)


class EvidenceSources:
    """The files the verifier reads a run's evidence against: the project's
    and its repository's, at the revision the run read. One per job, whose
    runs may go at once (``StandardEngine.run_standards``): each thread makes
    a project's platform client once and never shares it."""

    def __init__(self):
        self._local = threading.local()

    def for_run(
        self, project: Project, revision: str, commit_dir: str | None = None,
        downloaded: DownloadedCommit | None = None,
    ) -> dict[PathScope, Source]:
        """``commit_dir`` holds an artifact project's files for the run;
        a Git project is read from its platform at ``revision``, or from the
        commit ``downloaded`` for the job."""
        if project.is_artifact:
            if not commit_dir:
                return {}
            repository: Source = DirectorySource(commit_dir)
        else:
            client = self._client(project)
            if client is None:
                return {}
            repository = PlatformSource(client, project.full_path, revision)
            if downloaded:
                repository = DownloadedSource(downloaded, repository)
        return {
            PathScope.PROJECT: RootedSource(repository, project.location),
            PathScope.REPOSITORY: repository,
        }

    def _client(self, project: Project):
        clients = self._local.__dict__.setdefault("clients", {})
        key = project.platform_connection_id
        if key not in clients:
            try:
                clients[key] = get_platform_client(project.platform_connection)
            except Exception:
                logger.exception("No platform client to verify evidence for %s", project.name)
                clients[key] = None
        return clients[key]
