"""The guided tours' rules (app.domain.tours)."""
from django.test import SimpleTestCase

from app.domain.tours import SETUP, TEAMMATE, TourCatalog
from app.domain.tours import WorkspaceFact as Fact


def at(tour, passed=(), facts=()):
    step = tour.current(passed, frozenset(facts))
    return step.key if step else None


class TestWhichTour(SimpleTestCase):
    def test_someone_who_manages_an_empty_workspace_sets_it_up(self):
        self.assertIs(TourCatalog.for_member(manages=True, has_projects=False), SETUP)

    def test_everyone_else_is_shown_what_is_there(self):
        self.assertIs(TourCatalog.for_member(manages=False, has_projects=True), TEAMMATE)
        self.assertIs(TourCatalog.for_member(manages=True, has_projects=True), TEAMMATE)
        self.assertIs(TourCatalog.for_member(manages=False, has_projects=False), TEAMMATE)


class TestMovingThroughTheSetupTour(SimpleTestCase):
    def test_starts_with_the_menu(self):
        self.assertEqual(at(SETUP), "menu")

    def test_a_step_that_asks_for_something_is_over_when_it_is_done(self):
        self.assertEqual(at(SETUP, ["menu"]), "standards")
        self.assertEqual(at(SETUP, ["menu"], [Fact.HAS_STANDARDS]), "connect")

    def test_work_done_before_its_step_counts(self):
        facts = [Fact.HAS_STANDARDS, Fact.HAS_CONNECTION, Fact.HAS_PROJECT]
        self.assertEqual(at(SETUP, ["menu"], facts), "result")

    def test_waiting_for_a_connection_the_tour_goes_on_with_writing_a_standard(self):
        self.assertEqual(at(SETUP, ["menu", "connect"], [Fact.HAS_STANDARDS]), "write")

    def test_returns_to_the_connection_once_everything_else_waits_for_it(self):
        passed = ["menu", "connect", "agent"]
        facts = [Fact.HAS_STANDARDS, Fact.HAS_OWN_STANDARD]
        self.assertEqual(at(SETUP, passed, facts), "connect")

    def test_the_connection_arriving_resumes_with_the_project(self):
        passed = ["menu", "connect", "agent"]
        facts = [Fact.HAS_STANDARDS, Fact.HAS_OWN_STANDARD, Fact.HAS_CONNECTION]
        self.assertEqual(at(SETUP, passed, facts), "project")

    def test_over_when_every_step_is_done_or_put_off_and_nothing_waits(self):
        looks = ["menu", "result", "dashboard", "finish"]
        self.assertIsNone(at(SETUP, looks, list(Fact)))
        self.assertIsNone(at(SETUP, [s.key for s in SETUP.steps]))


class TestTheDashboard(SimpleTestCase):
    def test_is_explained_in_both_tours_once_there_is_a_project(self):
        before = ["menu", "result", "agent"]
        self.assertEqual(at(SETUP, before, set(Fact) - {Fact.AGENT_CONNECTED}), "dashboard")
        self.assertEqual(at(TEAMMATE, ["menu"], [Fact.HAS_PROJECT]), "dashboard")
        self.assertEqual(at(TEAMMATE, ["menu"]), "projects")


class TestTheTeammateTour(SimpleTestCase):
    def test_shows_a_grade_when_there_is_a_project(self):
        self.assertEqual(at(TEAMMATE, ["menu", "dashboard", "projects"], [Fact.HAS_PROJECT]), "result")

    def test_leaves_the_grade_out_when_there_is_none(self):
        self.assertEqual(at(TEAMMATE, ["menu", "projects"]), "library")
        self.assertIsNone(at(TEAMMATE, ["menu", "projects", "library", "reports", "agent", "finish"]))
