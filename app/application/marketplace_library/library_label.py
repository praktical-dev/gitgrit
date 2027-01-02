from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LibraryLabel:
    """A label GitGrit knows: what to call it, and its picture if it has one.
    A workspace's own label of the same name is the same label."""

    name: str
    title: str
    description: str = ""
    picture: str = ""

    @property
    def picture_path(self) -> str:
        """The picture as a static file; blank without one."""
        return f"app/images/labels/{self.picture}" if self.picture else ""
