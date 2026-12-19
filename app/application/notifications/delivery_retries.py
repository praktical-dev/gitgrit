"""Try a failed notification delivery again later, as a new job.

The rule (``app.domain.notifications.delivery_retry``) says whether and
when; this defers the job. The failed job itself ends ``failed`` (or, for
``deliver_notification``, ``succeeded`` with FAILED delivery rows), so a
``doing`` job never goes back to ``todo``.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from app.domain.notifications.delivery_retry import DeliveryRetry

logger = logging.getLogger(__name__)


class DeliveryRetries:
    @staticmethod
    def after_failure(task, attempt: int, **kwargs) -> timedelta | None:
        """Defer ``task`` again with ``kwargs`` and the next attempt, when
        the rule allows one; returns the delay, or None when it gave up."""
        retry = DeliveryRetry(attempt)
        if retry.delay is None:
            logger.warning("%s: attempt %s failed, the last one; not trying again", task.name, attempt)
            return None
        task.configure(schedule_in={"seconds": int(retry.delay.total_seconds())}).defer(
            **kwargs, attempt=retry.next_attempt
        )
        logger.warning("%s: attempt %s failed; trying again in %s", task.name, attempt, retry.delay)
        return retry.delay
