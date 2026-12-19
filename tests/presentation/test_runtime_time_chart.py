"""The runtime charts: values on the vertical axis, in units, and numbered
markers where a worker's settings changed."""
from datetime import datetime, timedelta, timezone

from django.test import SimpleTestCase

from app.presentation.runtimes.durations import seconds_text
from app.presentation.runtimes.time_chart import TimeChart

T0 = datetime(2026, 12, 1, tzinfo=timezone.utc)


def chart(values, **kw):
    starts = [T0 + timedelta(hours=i) for i in range(len(values))]
    return TimeChart(starts=starts, stacks=[(v,) for v in values], colours=("bg-primary",),
                     tips=[""] * len(values), **kw)


class AxisTests(SimpleTestCase):
    def test_the_top_and_the_middle_in_the_charts_unit(self):
        assert chart([30, 120, 60], unit=seconds_text).axis == ("2 min 00 s", "1 min 00 s")

    def test_a_fixed_scale_is_the_top(self):
        assert chart([10, 20], scale_max=100, unit=lambda v: f"{v:.0f}%").axis == ("100%", "50%")

    def test_an_empty_chart_has_no_axis(self):
        assert chart([0, 0]).axis == ()


class MarkerTests(SimpleTestCase):
    def test_a_change_is_marked_in_the_middle_of_its_bar_and_numbered(self):
        c = chart([1, 2, 3, 4], markers=[(T0 + timedelta(hours=2, minutes=10), "jobs at once 1 → 2")])
        [marker] = c.markers
        assert (marker.number, marker.x, marker.text) == (1, 62.5, "jobs at once 1 → 2")

    def test_a_change_before_the_chart_is_left_out(self):
        assert chart([1, 2], markers=[(T0 - timedelta(days=1), "old")]).markers == ()
