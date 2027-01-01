"""When a notification that failed to go out is tried again.

Rules:

1. Every call to an outside system (email through SES or SMTP, a team alert
   through SNS) gives up after ``CALL_TIMEOUT_SECONDS``, so one slow
   service holds a core worker slot for seconds, not minutes.
2. A delivery that failed or timed out is tried again later, as a new job:
   1 minute after the first attempt, then 5, then 30. After
   ``MOST_ATTEMPTS`` attempts it is not tried again; the failed job (and,
   for a notification, its FAILED delivery row) is the record.
3. A retry is never Procrastinate's retry (that moves a ``doing`` job back
   to ``todo``, see tests/application/test_job_zombie_invariants.py): the
   failed job ends ``failed`` and a new job is deferred for later.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

CALL_TIMEOUT_SECONDS = 10
DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30))
MOST_ATTEMPTS = len(DELAYS) + 1


@dataclass(frozen=True)
class DeliveryRetry:
    """The retry after attempt ``attempt`` (1 for the first) failed."""

    attempt: int

    @property
    def next_attempt(self) -> int | None:
        """The attempt to defer, or None when this was the last."""
        return self.attempt + 1 if self.attempt < MOST_ATTEMPTS else None

    @property
    def delay(self) -> timedelta | None:
        """How long to wait before the next attempt, or None for no more."""
        if self.next_attempt is None:
            return None
        return DELAYS[max(0, self.attempt - 1)]
