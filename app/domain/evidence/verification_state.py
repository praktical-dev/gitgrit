from __future__ import annotations

from enum import StrEnum


class VerificationState(StrEnum):
    """What GitGrit found when it re-read an evidence item's location (rule 3)."""

    PENDING = "pending"
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    UNVERIFIABLE = "unverifiable"

    @property
    def label(self) -> str:
        return {
            VerificationState.PENDING: "Not checked yet",
            VerificationState.VERIFIED: "Verified",
            VerificationState.MISMATCH: "Mismatch",
            VerificationState.UNVERIFIABLE: "Unverifiable",
        }[self]
