from __future__ import annotations

from enum import StrEnum


class EvidenceKind(StrEnum):
    """The one claim an evidence item makes about the files (rule 1)."""

    QUOTE = "quote"
    FILE_PRESENT = "file_present"
    FILE_ABSENT = "file_absent"

    @property
    def label(self) -> str:
        return {
            EvidenceKind.QUOTE: "Quoted lines",
            EvidenceKind.FILE_PRESENT: "File present",
            EvidenceKind.FILE_ABSENT: "File absent",
        }[self]
