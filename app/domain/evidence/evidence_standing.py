from __future__ import annotations

from enum import StrEnum


class EvidenceStanding(StrEnum):
    """How well a result's evidence holds up (rule 4)."""

    VERIFIED = "verified"
    PARTIAL = "partial"
    CONTESTED = "contested"
    UNSUPPORTED = "unsupported"

    @property
    def label(self) -> str:
        return {
            EvidenceStanding.VERIFIED: "Evidence verified",
            EvidenceStanding.PARTIAL: "Partly verified",
            EvidenceStanding.CONTESTED: "Evidence contradicted",
            EvidenceStanding.UNSUPPORTED: "No evidence",
        }[self]

    @property
    def description(self) -> str:
        return {
            EvidenceStanding.VERIFIED: "GitGrit re-read every cited location and each says what the evidence claims.",
            EvidenceStanding.PARTIAL: "Some cited locations could not be read back to check them.",
            EvidenceStanding.CONTESTED: "At least one cited location does not say what the evidence claims.",
            EvidenceStanding.UNSUPPORTED: "The standard recorded no evidence for this result.",
        }[self]
