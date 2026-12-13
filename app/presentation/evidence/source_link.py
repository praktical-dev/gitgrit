from __future__ import annotations

from urllib.parse import quote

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
        if project.platform == Platform.GITLAB:
            url = f"{base}/-/blob/{revision}/{quote(path)}"
            anchor = f"#L{start}" + (f"-{end}" if end and end != start else "") if start else ""
        else:
            url = f"{base}/blob/{revision}/{quote(path)}"
            anchor = f"#L{start}" + (f"-L{end}" if end and end != start else "") if start else ""
        return url + anchor
