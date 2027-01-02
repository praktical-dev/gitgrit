from __future__ import annotations

from enum import StrEnum


class PathScope(StrEnum):
    """What an evidence path is relative to (rule 2)."""

    PROJECT = "project"
    REPOSITORY = "repository"
