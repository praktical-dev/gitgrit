from __future__ import annotations

from collections import Counter, defaultdict
from statistics import mean, median

from app.application.tours.step_statistics import StepStatistics
from app.domain.tours import RunResult, StopReason, Tour, TourCatalog


class TourStatistics:
    """The totals of one tour over some of its runs (``TourRun``)."""

    def __init__(self, tour: Tour, runs: list):
        self.tour = tour
        self._runs = runs
        self._results = Counter(run.result for run in runs)

    @classmethod
    def of_each_tour(cls, runs) -> list[TourStatistics]:
        """For every tour that ``runs``, a queryset, has any of."""
        by_tour = defaultdict(list)
        for run in runs.prefetch_related("steps"):
            by_tour[run.tour].append(run)
        return [cls(tour, by_tour[tour.key]) for tour in TourCatalog.every() if by_tour[tour.key]]

    @property
    def started(self) -> int:
        return len(self._runs)

    @property
    def finished(self) -> int:
        return self._results[RunResult.FINISHED]

    @property
    def ended(self) -> int:
        return self._results[RunResult.ENDED]

    @property
    def abandoned(self) -> int:
        return self._results[RunResult.ABANDONED]

    @property
    def in_progress(self) -> int:
        return self._results[RunResult.IN_PROGRESS]

    @property
    def ratings(self) -> int:
        return len(self._ratings)

    @property
    def average_rating(self) -> float | None:
        return mean(self._ratings) if self._ratings else None

    @property
    def median_seconds(self) -> float | None:
        """Of the finished runs: an unfinished one says nothing about how
        long the tour takes."""
        times = [
            sum(step.seconds for step in run.steps.all())
            for run in self._runs
            if run.result == RunResult.FINISHED
        ]
        return median(times) if times else None

    @property
    def stop_reasons(self) -> list[tuple[str, int]]:
        count = Counter(run.stop_reason for run in self._runs if run.stop_reason)
        return [(StopReason(reason).label, number) for reason, number in count.most_common()]

    @property
    def steps(self) -> list[StepStatistics]:
        by_key = defaultdict(list)
        for run in self._runs:
            for step in run.steps.all():
                by_key[step.key].append(step)
        return [StepStatistics.of(step.key, by_key[step.key]) for step in self.tour.steps]

    @property
    def _ratings(self) -> list[int]:
        return [run.rating for run in self._runs if run.rating]
