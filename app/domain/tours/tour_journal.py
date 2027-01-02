from __future__ import annotations

from collections.abc import Mapping

from app.domain.tours.step_outcome import StepOutcome
from app.domain.tours.tour import Tour
from app.domain.tours.workspace_fact import WorkspaceFact


class TourJournal:
    """What became of each step in one go through a tour.

    Rules:
    1. A step that asks for something is done once that is true of the
       workspace, even if it was put off before. True before the tour showed
       the step, it was already done: the member never had to do it.
    2. Moving on from a step that asks for something puts it off. Moving on
       from any other step means it was read.
    3. Ending the tour leaves the step it was ended at unfinished.
    """

    def __init__(self, tour: Tour, outcomes: Mapping[str, str] | None = None):
        self._steps = {step.key: step for step in tour.steps}
        self.outcomes = {key: StepOutcome(value) for key, value in (outcomes or {}).items()}

    def saw(self, step_key: str) -> None:
        if step_key in self._steps and self.outcomes.get(step_key) in (None, StepOutcome.ALREADY_DONE):
            self.outcomes[step_key] = StepOutcome.OPEN

    def settle(self, facts: frozenset[WorkspaceFact]) -> None:
        for key, step in self._steps.items():
            if not step.is_done(facts):
                continue
            if key not in self.outcomes:
                self.outcomes[key] = StepOutcome.ALREADY_DONE
            elif self.outcomes[key] in (StepOutcome.OPEN, StepOutcome.PUT_OFF):
                self.outcomes[key] = StepOutcome.DONE

    def moved_on_from(self, step_key: str) -> None:
        if self.outcomes.get(step_key) is StepOutcome.OPEN:
            asks = self._steps[step_key].asks_for_action
            self.outcomes[step_key] = StepOutcome.PUT_OFF if asks else StepOutcome.READ

    def ended_at(self, step_key: str) -> None:
        if self.outcomes.get(step_key) in (StepOutcome.OPEN, StepOutcome.PUT_OFF):
            self.outcomes[step_key] = StepOutcome.ENDED_HERE
