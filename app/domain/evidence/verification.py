from __future__ import annotations

from dataclasses import dataclass

from app.domain.evidence.verification_state import VerificationState


@dataclass(frozen=True)
class Verification:
    """The verifier's finding on one item: its state, what the location
    really holds (``observed``: the lines there, or the matching paths), the
    lines it read, a hash of the file it read, and a note saying why."""

    state: VerificationState
    note: str = ""
    observed: str = ""
    observed_start_line: int | None = None
    observed_end_line: int | None = None
    content_sha256: str = ""

    @property
    def verified(self) -> bool:
        return self.state is VerificationState.VERIFIED
