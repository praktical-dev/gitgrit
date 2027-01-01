from __future__ import annotations

from enum import StrEnum


class Supports(StrEnum):
    """Which way an evidence item points: towards the standard passing, or
    failing (rule 1)."""

    PASS = "pass"
    FAIL = "fail"

    @property
    def label(self) -> str:
        return "Supports pass" if self is Supports.PASS else "Supports fail"
