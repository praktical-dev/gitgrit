from __future__ import annotations

from dataclasses import dataclass, field

from app.domain import importance


@dataclass(frozen=True)
class LibraryStandard:
    """One standard of the library, as the marketplace stores it."""

    slug: str
    name: str
    description: str
    code: str
    remediation: str = ""
    recommended_importance: str = importance.DEFAULT.value
    criteria: dict = field(default_factory=dict)
    suggested_labels: list[str] = field(default_factory=list)
    controls: dict[str, list[str]] = field(default_factory=dict)
    references: list[str] = field(default_factory=list)
    test_cases: list[dict] = field(default_factory=list)
    author: str = "GitGrit"

    @property
    def content(self) -> dict:
        """What a new version of the standard is made of: everything but the
        slug, which names it."""
        return {name: getattr(self, name) for name in self.__dataclass_fields__ if name != "slug"}
