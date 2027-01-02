"""What became of each step of a tour, and how a tour came out (app.domain.tours)."""
from datetime import UTC, datetime, timedelta

from django.test import SimpleTestCase

from app.domain.tours import SETUP, RunResult, StepOutcome, TourJournal, TourRating
from app.domain.tours import WorkspaceFact as Fact


def journal(outcomes=None, saw=()):
    made = TourJournal(SETUP, outcomes)
    for key in saw:
        made.saw(key)
    return made


class TestTourJournal(SimpleTestCase):
    def test_a_step_done_while_the_tour_shows_it_is_done(self):
        steps = journal(saw=["standards"])
        steps.settle(frozenset({Fact.HAS_STANDARDS}))
        self.assertEqual(steps.outcomes, {"standards": StepOutcome.DONE})

    def test_a_step_done_before_the_tour_got_there_was_already_done(self):
        steps = journal(saw=["menu"])
        steps.settle(frozenset({Fact.HAS_STANDARDS}))
        self.assertEqual(steps.outcomes["standards"], StepOutcome.ALREADY_DONE)

    def test_moving_on_reads_a_step_or_puts_it_off(self):
        steps = journal(saw=["menu", "connect"])
        steps.moved_on_from("menu")
        steps.moved_on_from("connect")
        self.assertEqual(steps.outcomes, {"menu": StepOutcome.READ, "connect": StepOutcome.PUT_OFF})

    def test_a_step_put_off_and_done_later_is_done(self):
        steps = journal({"connect": "put_off"})
        steps.settle(frozenset({Fact.HAS_CONNECTION}))
        self.assertEqual(steps.outcomes["connect"], StepOutcome.DONE)

    def test_ending_marks_the_step_it_happened_at(self):
        steps = journal({"menu": "read"}, saw=["standards"])
        steps.ended_at("standards")
        self.assertEqual(steps.outcomes, {"menu": StepOutcome.READ, "standards": StepOutcome.ENDED_HERE})

    def test_a_late_word_changes_nothing_about_a_step_that_is_over(self):
        steps = journal({"standards": "done"}, saw=["standards", "unknown"])
        self.assertEqual(steps.outcomes, {"standards": StepOutcome.DONE})


class TestRunResult(SimpleTestCase):
    now = datetime(2027, 1, 20, tzinfo=UTC)

    def test_an_open_run_is_abandoned_after_a_week_without_a_sign(self):
        for days, expected in ((7, RunResult.IN_PROGRESS), (8, RunResult.ABANDONED)):
            self.assertIs(RunResult.of("", self.now - timedelta(days=days), self.now), expected)

    def test_a_closed_run_stays_as_it_was_closed(self):
        long_ago = self.now - timedelta(days=90)
        self.assertIs(RunResult.of("finished", long_ago, self.now), RunResult.FINISHED)


class TestTourRating(SimpleTestCase):
    def test_only_whole_numbers_on_the_scale_are_ratings(self):
        self.assertEqual([TourRating.read(raw) for raw in ("1", "5", 3)], [1, 5, 3])
        for raw in ("", None, "0", "6", "4.5", "-1", "good", "²"):
            self.assertIsNone(TourRating.read(raw), raw)
