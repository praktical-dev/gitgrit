from __future__ import annotations

import hashlib
import logging

from app.application.evidence.evidence_file_content import EvidenceFileContent
from app.domain.evidence import SourceUnreadable
from app.domain.models import Evidence
from app.infrastructure import archives, upload_storage
from app.infrastructure.evidence import PlatformSource
from app.infrastructure.platform_client import get_platform_client

logger = logging.getLogger(__name__)

# Bigger files are shown around the span only.
MAX_LINES = 3000
WINDOW = 200


class EvidenceFile:
    """The whole file an evidence item points at, read again now at the
    revision the run read, and whether it is still the file the verifier
    hashed: the proof in full, for a reader who wants more than the lines
    kept around the span."""

    def read(self, evidence: Evidence, path: str = "") -> EvidenceFileContent:
        """``path``: one of the files a glob matched; else the item's own."""
        project = evidence.execution.project
        path = path or evidence.path
        if evidence.scope != "repository":
            path = project.location.to_repository(path)
        try:
            text = self._text(project, path, evidence.revision)
        except SourceUnreadable as exc:
            return EvidenceFileContent(error=str(exc))
        except Exception:
            logger.exception("Reading the file of evidence %s", evidence.pk)
            return EvidenceFileContent(error="The file could not be read right now.")
        if text is None:
            return EvidenceFileContent(error=f"{path} is not in the repository at {evidence.revision[:12]}.")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        lines = text.replace("\r\n", "\n").split("\n")
        if len(lines) > 1 and lines[-1] == "":
            lines.pop()
        first = 1
        if len(lines) > MAX_LINES:
            centre = evidence.observed_start_line or evidence.start_line or 1
            first = max(1, centre - WINDOW)
            lines = lines[first - 1 : first - 1 + 2 * WINDOW]
        return EvidenceFileContent(
            text="\n".join(lines),
            first_line=first,
            sha256=digest,
            matches_record=(digest == evidence.content_sha256) if evidence.content_sha256 else None,
            truncated=first > 1 or len(lines) >= 2 * WINDOW,
        )

    @staticmethod
    def _text(project, path: str, revision: str) -> str | None:
        if project.is_artifact:
            commit = project.artifact_commits.filter(sha=revision).first()
            if commit is None:
                raise SourceUnreadable("That upload is no longer stored.")
            data = archives.read_file(upload_storage.read_archive(commit.archive_key), path)
            if data is None:
                return None
            try:
                return data.decode("utf-8")
            except UnicodeDecodeError:
                raise SourceUnreadable(f"{path} is not a text file.") from None
        client = get_platform_client(project.platform_connection)
        return PlatformSource(client, project.full_path, revision).read(path)
