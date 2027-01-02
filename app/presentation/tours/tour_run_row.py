from __future__ import annotations

from app.domain.models import TourRun
from app.domain.tours import RunResult, StepOutcome, TourCatalog
from app.presentation.tours.step_guides import STEP_GUIDES


class TourRunRow:
    """One go through a tour, as a row of the statistics, and its steps."""

    def __init__(self, run: TourRun):
        self.run = run
        self._tour = TourCatalog.named(run.tour)
        self._steps = {step.key: step for step in run.steps.all()}

    @property
    def tour(self) -> str:
        return self.run.tour.capitalize()

    @property
    def result(self) -> str:
        words = {
            RunResult.FINISHED: "Finished",
            RunResult.ENDED: "Ended early",
            RunResult.ABANDONED: "Abandoned",
            RunResult.IN_PROGRESS: "In progress",
        }
        return words[self.run.result]

    @property
    def stopped_at(self) -> str:
        """The step they left the tour at, for one that is not finished."""
        if self.run.result == RunResult.FINISHED:
            return ""
        left = (StepOutcome.ENDED_HERE, StepOutcome.OPEN)
        return next((title for title, step in self.steps if step.outcome in left), "")

    @property
    def seconds(self) -> float:
        return sum(step.seconds for step in self._steps.values())

    @property
    def steps(self) -> list[tuple]:
        """Every step they came to: its title and what became of it."""
        titles = STEP_GUIDES.get(self.run.tour, {})
        order = self._tour.steps if self._tour else ()
        return [(titles[s.key].title, self._steps[s.key]) for s in order if s.key in self._steps]
