from enum import StrEnum


class Technology(StrEnum):
    """What a standard can ask for, named as people write it. Languages are
    not here: they have their own filter, from the platform."""

    DJANGO = "Django"
    DOCKER = "Docker"
    COMPOSE = "Docker Compose"
    GITHUB_ACTIONS = "GitHub Actions"
    GITLAB_CI = "GitLab CI"
    KUBERNETES = "Kubernetes"
    OPENAPI = "OpenAPI"
    TERRAFORM = "Terraform"

    @classmethod
    def known(cls, names) -> list[str]:
        """``names`` that are technologies, in the order they are listed here."""
        wanted = {str(n).strip().lower() for n in names or ()}
        return [t.value for t in cls if t.value.lower() in wanted]
