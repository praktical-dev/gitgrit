from __future__ import annotations

from functools import cached_property

from django.db import transaction

from app.application.tours.tour_recorder import TourRecorder
from app.application.tours.workspace_facts import WorkspaceFacts
from app.domain.models import Membership, Project, TourRun
from app.domain.tours import Tour, TourCatalog, TourStatus, TourStep
from app.domain.workspace_roles import ADMIN, OWNER


class MemberTour:
    """One member's guided tour of one workspace: where they are in it, and
    moving on, ending it and starting it again."""

    def __init__(self, membership: Membership):
        self._membership = membership
        # The record of the go that just closed, for asking what they thought of it.
        self.closed_run: TourRun | None = None

    @classmethod
    def offer_to(cls, membership: Membership) -> None:
        """Offer a tour to someone who just joined."""
        cls(membership)._start(cls._tour_for(membership))

    @cached_property
    def tour(self) -> Tour | None:
        """The running tour, or None. Someone who manages a workspace with no
        projects and was never offered a tour is on the setup tour already:
        nothing is stored until they take a step."""
        status = self._membership.tour_status
        if status == TourStatus.RUNNING:
            return TourCatalog.named(self._membership.tour)
        if status == TourStatus.NOT_OFFERED and self._manages(self._membership):
            if not self._has_projects(self._membership):
                return self._tour_for(self._membership)
        return None

    @cached_property
    def step(self) -> TourStep | None:
        if self.tour is None:
            return None
        return self.tour.current(self._membership.tour_passed, WorkspaceFacts.of(self._membership))

    def move_on_from(self, step_key: str, seconds: float = 0) -> MemberTour:
        """The member is through with a step, or puts it off. Returns their
        tour as it is then. An unknown step, or no running tour, changes
        nothing. ``seconds`` is how long they were on it since last told."""
        with transaction.atomic():
            membership = Membership.objects.select_for_update().get(pk=self._membership.pk)
            now = MemberTour(membership)
            if now.tour is None or not now.tour.has(step_key):
                return now
            if step_key not in membership.tour_passed:
                membership.tour_passed = [*membership.tour_passed, step_key]
            membership.tour = now.tour.key
            membership.tour_status = TourStatus.RUNNING
            moved = MemberTour(membership)
            if moved.step is None:
                membership.tour_status = TourStatus.FINISHED
            moved._save()
            over = membership.tour_status == TourStatus.FINISHED
            run = TourRecorder(membership).moved_on(now.tour, step_key, seconds, finished=over)
        after = MemberTour(membership)
        after.closed_run = run if over else None
        return after

    def spent(self, step_key: str, seconds: float) -> None:
        """They were on a step for a while."""
        if self.tour:
            TourRecorder(self._membership).spent(self.tour, step_key, seconds)

    def end(self, seconds: float = 0) -> None:
        if self.tour is None:
            return
        if self.step:
            recorder = TourRecorder(self._membership)
            self.closed_run = recorder.ended(self.tour, self.step.key, seconds)
        self._membership.tour = self.tour.key
        self._membership.tour_status = TourStatus.ENDED
        self._save()

    def start_again(self) -> MemberTour:
        """From the first step: the setup tour while there are no projects
        or theirs was never finished, else the teammate tour."""
        TourRecorder(self._membership).starting_again()
        unfinished = self._membership.tour_status in (TourStatus.RUNNING, TourStatus.ENDED)
        tour = TourCatalog.named(self._membership.tour) if unfinished else None
        self._start(tour or self._tour_for(self._membership))
        return MemberTour(self._membership)

    def _start(self, tour: Tour) -> None:
        self._membership.tour = tour.key
        self._membership.tour_status = TourStatus.RUNNING
        self._membership.tour_passed = []
        self._save()

    def _save(self) -> None:
        self._membership.save(update_fields=["tour", "tour_status", "tour_passed"])

    @classmethod
    def _tour_for(cls, membership: Membership) -> Tour:
        return TourCatalog.for_member(
            manages=cls._manages(membership), has_projects=cls._has_projects(membership)
        )

    @staticmethod
    def _manages(membership: Membership) -> bool:
        return membership.role in (OWNER, ADMIN)

    @staticmethod
    def _has_projects(membership: Membership) -> bool:
        return Project.objects.filter(tenant_id=membership.tenant_id).exists()
