from __future__ import annotations

from dataclasses import dataclass

from app.domain.evidence.file_list import FileList
from app.domain.evidence.verification_state import VerificationState


@dataclass(frozen=True)
class Verification:
    """The verifier's finding on one item: its state, what the location
    really holds (``observed``: the whole lines there, or the matching
    paths), the exact span within them when there is one, the lines around
    it (``context``, the proof a reader sees), a hash of the file it read,
    the files it looked through when none matched, and a note saying why."""

    state: VerificationState
    note: str = ""
    observed: str = ""
    observed_start_line: int | None = None
    observed_end_line: int | None = None
    observed_start_column: int | None = None
    observed_end_column: int | None = None
    context: str = ""
    context_start_line: int | None = None
    content_sha256: str = ""
    file_list: FileList | None = None

    @property
    def verified(self) -> bool:
        return self.state is VerificationState.VERIFIED
