from __future__ import annotations

from datetime import datetime, timedelta
from enum import StrEnum

# Nobody comes back to a tour after this long without a sign of them.
ABANDONED_AFTER = timedelta(days=7)


class RunResult(StrEnum):
    """How one go through a tour came out."""

    IN_PROGRESS = "in_progress"
    FINISHED = "finished"
    ENDED = "ended"
    ABANDONED = "abandoned"

    @classmethod
    def of(cls, closed_as: str, last_seen: datetime, now: datetime) -> RunResult:
        """``closed_as`` is how the member closed it, or "" while it is open."""
        if closed_as:
            return cls(closed_as)
        return cls.ABANDONED if now - last_seen > ABANDONED_AFTER else cls.IN_PROGRESS
