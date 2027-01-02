from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from app.application.tours.workspace_facts import WorkspaceFacts
from app.domain.models import Membership, TourRun, TourRunStep
from app.domain.tours import RunResult, Tour, TourJournal

# A tab can stay in view while its owner is at lunch.
LONGEST_STRETCH_SECONDS = 30 * 60


class TourRecorder:
    """Keeps a member's go through a tour (``TourRun``) for the statistics.
    The tour itself never reads it: where a member is lives on the
    ``Membership``."""

    def __init__(self, membership: Membership):
        self._membership = membership

    def spent(self, tour: Tour, step_key: str, seconds: float) -> None:
        """The member was on a step for ``seconds`` since the last word."""
        self._note(tour, step_key, seconds)

    def moved_on(self, tour: Tour, step_key: str, seconds: float, *, finished: bool) -> TourRun | None:
        return self._note(
            tour,
            step_key,
            seconds,
            lambda journal: journal.moved_on_from(step_key),
            closed_as=RunResult.FINISHED if finished else "",
        )

    def ended(self, tour: Tour, step_key: str, seconds: float) -> TourRun | None:
        return self._note(
            tour,
            step_key,
            seconds,
            lambda journal: journal.ended_at(step_key),
            closed_as=RunResult.ENDED,
        )

    def starting_again(self) -> None:
        self._open_runs().update(closed_as=RunResult.ENDED)

    def _note(self, tour, step_key, seconds, happened=None, closed_as="") -> TourRun | None:
        if not tour.has(step_key):
            return None
        with transaction.atomic():
            # One at a time for a member: two tabs may have something to tell.
            Membership.objects.select_for_update().get(pk=self._membership.pk)
            run = self._open_run(tour)
            kept = {step.key: step for step in run.steps.all()}
            journal = TourJournal(tour, {key: step.outcome for key, step in kept.items()})
            journal.saw(step_key)
            journal.settle(WorkspaceFacts.of(self._membership))
            if happened:
                happened(journal)
            for key, outcome in journal.outcomes.items():
                step = kept.get(key) or TourRunStep(run=run, key=key)
                spent = min(max(seconds, 0), LONGEST_STRETCH_SECONDS) if key == step_key else 0
                if step.pk and step.outcome == outcome and not spent:
                    continue
                step.outcome = outcome
                step.seconds += spent
                step.save()
            run.last_seen_at = timezone.now()
            run.closed_as = closed_as
            run.save(update_fields=["last_seen_at", "closed_as"])
        return run

    def _open_run(self, tour: Tour) -> TourRun:
        """The member's open run of ``tour``, or a new one."""
        open_run = self._open_runs().filter(tour=tour.key).first()
        if open_run:
            return open_run
        self._open_runs().update(closed_as=RunResult.ENDED)
        return TourRun.objects.create(
            user_id=self._membership.user_id, tenant_id=self._membership.tenant_id, tour=tour.key
        )

    def _open_runs(self):
        return TourRun.objects.filter(
            user_id=self._membership.user_id, tenant_id=self._membership.tenant_id, closed_as=""
        )
