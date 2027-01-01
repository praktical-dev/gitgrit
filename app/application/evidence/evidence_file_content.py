from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EvidenceFileContent:
    """A file read for a proof: its text (from ``first_line``), its SHA-256
    now, and whether that is the hash the verifier recorded (None when none
    was). ``error`` says why there is no text."""

    text: str = ""
    first_line: int = 1
    sha256: str = ""
    matches_record: bool | None = None
    truncated: bool = False
    error: str = ""
