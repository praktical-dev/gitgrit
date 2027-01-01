from __future__ import annotations

from app.domain.models import Project


class ProjectContent:
    """A project as a report writes it down."""

    @staticmethod
    def of(project: Project) -> dict:
        return {
            "id": str(project.pk),
            "name": project.name,
            "workspace": project.tenant.name,
            "platform": project.platform,
            "repository": project.repository_label,
            "root_path": project.root_path,
            "default_branch": project.default_branch,
            "web_url": project.web_url,
            "lifecycle": project.lifecycle,
        }

    @staticmethod
    def read(data: dict) -> Project:
        """The project as it was written down, not saved: what links into its
        repository need, even once the project has gone."""
        return Project(
            id=data["id"],
            name=data["name"],
            platform=data["platform"],
            root_path=data["root_path"],
            default_branch=data["default_branch"],
            web_url=data["web_url"],
            lifecycle=data["lifecycle"],
        )
