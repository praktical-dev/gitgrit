from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from app.domain.tours.tour_step import TourStep
from app.domain.tours.workspace_fact import WorkspaceFact


@dataclass(frozen=True)
class Tour:
    """A tour's steps, in order. Where a member is in it follows from the
    steps they moved on from (``passed``) and what is true of the workspace
    (``facts``), so work done outside the tour counts too."""

    key: str
    steps: tuple[TourStep, ...]

    def has(self, step_key: str) -> bool:
        return any(step.key == step_key for step in self.steps)

    def number_of(self, step: TourStep) -> int:
        return self.steps.index(step) + 1

    def current(self, passed: Collection[str], facts: frozenset[WorkspaceFact]) -> TourStep | None:
        """The step the member is on, or None when the tour is over: the
        first open step that is possible now, else the undone one the open
        steps are waiting for, even if the member put it off (rule 3)."""
        open_steps = [s for s in self.steps if s.key not in passed and not s.is_done(facts)]
        for step in open_steps:
            if step.is_possible(facts):
                return step
        return self._holding_up(open_steps, facts)

    def _holding_up(self, open_steps, facts) -> TourStep | None:
        """The first undone step that ``open_steps`` need, directly or
        through the steps in between."""
        missing = {need for step in open_steps for need in step.needs - facts}
        for step in reversed(self.steps):
            if step.achieves in missing:
                missing |= step.needs - facts
        return next((s for s in self.steps if s.achieves in missing), None)
