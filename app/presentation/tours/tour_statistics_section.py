from __future__ import annotations

from django.utils import timezone

from app.application.tours import TourStatistics
from app.domain.models import TourRun
from app.presentation.tours.statistics_period import StatisticsPeriod
from app.presentation.tours.step_guides import STEP_GUIDES
from app.presentation.tours.tour_run_row import TourRunRow

ROWS_SHOWN = 100


class TourStatisticsSection:
    """The admin dashboard's Guided tour section: the tours themselves,
    newest first, then their totals."""

    def __init__(self, period: StatisticsPeriod):
        self.period = period
        self.periods = StatisticsPeriod.every()
        self._runs = TourRun.objects.filter(started_at__gte=period.start(timezone.now()))

    @property
    def rows(self) -> list[TourRunRow]:
        runs = self._runs.select_related("user", "tenant").prefetch_related("steps")
        return [TourRunRow(run) for run in runs.order_by("-started_at")[:ROWS_SHOWN]]

    @property
    def count(self) -> int:
        return self._runs.count()

    @property
    def totals(self) -> list[dict]:
        return [
            {
                "name": f"{statistics.tour.key.capitalize()} tour",
                "s": statistics,
                "steps": [
                    (STEP_GUIDES[statistics.tour.key][step.key].title, step)
                    for step in statistics.steps
                ],
            }
            for statistics in TourStatistics.of_each_tour(self._runs)
        ]
