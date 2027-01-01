from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ProjectGuess:
    """One project's last guess, as stored: raw, before any summary."""

    project_id: str
    project: str
    status: str
    status_label: str
    guessed_at: datetime | None
    commit: str
    model: str
    error: str
