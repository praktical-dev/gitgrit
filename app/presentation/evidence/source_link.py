from __future__ import annotations

from urllib.parse import quote

from app.domain.evidence import EvidenceKind
from app.domain.models import Evidence, Platform, Project


class SourceLink:
    """The URL of an evidence location on its Git platform, at the revision
    the run read: ``…/blob/<sha>/<path>#L3-L4``. Empty for an artifact
    project (its files are shown inline) and for a glob."""

    @staticmethod
    def of(evidence: Evidence, project: Project) -> str:
        if project.is_artifact or not project.web_url or evidence.item.is_glob:
            return ""
        path = evidence.path
        if evidence.scope != "repository":
            path = project.location.to_repository(path)
        revision = quote(evidence.revision or project.default_branch, safe="")
        base = project.web_url.rstrip("/")
        start = evidence.observed_start_line or evidence.start_line
        end = evidence.observed_end_line or evidence.end_line
        span = evidence.span
        if project.platform == Platform.GITLAB:
            # GitLab anchors lines only.
            url = f"{base}/-/blob/{revision}/{quote(path)}"
            anchor = f"#L{start}" + (f"-{end}" if end and end != start else "") if start else ""
        else:
            url = f"{base}/blob/{revision}/{quote(path)}"
            if span is not None:
                # GitHub's code view selects a span from cursor to cursor.
                anchor = f"#L{span.start_line}C{span.start_column}-L{span.end_line}C{span.end_column}"
            else:
                anchor = f"#L{start}" + (f"-L{end}" if end and end != start else "") if start else ""
        return url + anchor

    @staticmethod
    def to_file(evidence: Evidence, project: Project, path: str) -> str:
        """One of the files a glob matched, at the same revision."""
        match = Evidence(
            kind=EvidenceKind.FILE_PRESENT, supports=evidence.supports, scope=evidence.scope, path=path,
            revision=evidence.revision,
        )
        return SourceLink.of(match, project)
