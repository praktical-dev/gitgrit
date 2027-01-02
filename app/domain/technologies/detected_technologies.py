from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DetectedTechnologies:
    """What a project's files showed at one commit: each technology in use and
    the file that shows it."""

    found: Mapping[str, str] = field(default_factory=dict)
    # Names the files that were opened to look for Kubernetes: while they are
    # the same files, the answer is kept instead of reading them all again.
    manifests_seen: str = ""

    @property
    def names(self) -> list[str]:
        return list(self.found)

    def to_dict(self) -> dict:
        return {"found": dict(self.found), "manifests_seen": self.manifests_seen}

    @classmethod
    def from_dict(cls, data: dict | None) -> DetectedTechnologies | None:
        """None when the project's files were never looked at (rule 3)."""
        if data is None:
            return None
        return cls(found=dict(data.get("found") or {}), manifests_seen=data.get("manifests_seen") or "")
