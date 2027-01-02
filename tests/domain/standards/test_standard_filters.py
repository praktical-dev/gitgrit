"""Rule 4: which projects and changes a standard is for."""
from django.test import SimpleTestCase

from app.domain.standards import (
    BranchFilter,
    EventFilter,
    FilterSubject,
    InvalidStandard,
    LanguageFilter,
    StandardFilters,
    TechnologyFilter,
)


class EventFilterTests(SimpleTestCase):
    def test_runs_on_the_events_chosen(self):
        pushes = EventFilter(("push",))
        self.assertTrue(pushes.lets_through(FilterSubject(event="push")))
        self.assertFalse(pushes.lets_through(FilterSubject(event="tag")))

    def test_no_event_chosen_means_no_event_runs_it(self):
        self.assertFalse(EventFilter().lets_through(FilterSubject(event="push")))

    def test_a_run_someone_asked_for_is_no_event(self):
        self.assertTrue(EventFilter().lets_through(FilterSubject()))


class BranchFilterTests(SimpleTestCase):
    def test_matches_the_name_without_its_prefix(self):
        main = BranchFilter("^main$")
        self.assertTrue(main.lets_through(FilterSubject(ref="refs/heads/main")))
        self.assertFalse(main.lets_through(FilterSubject(ref="dev")))

    def test_a_pull_request_is_judged_by_the_branch_it_goes_into(self):
        self.assertTrue(BranchFilter("^main$").lets_through(FilterSubject(ref="dev", target_ref="main")))

    def test_no_filter_or_no_branch_lets_through(self):
        self.assertTrue(BranchFilter().lets_through(FilterSubject(ref="dev")))
        self.assertTrue(BranchFilter("^main$").lets_through(FilterSubject()))

    def test_a_broken_pattern_matches_nothing(self):
        with self.assertLogs("app.domain.standards.filters.branch_filter", "WARNING"):
            self.assertFalse(BranchFilter("main(").lets_through(FilterSubject(ref="main")))


class LanguageFilterTests(SimpleTestCase):
    def test_one_language_in_common_is_enough_whatever_its_case(self):
        self.assertTrue(LanguageFilter(("PYTHON", "Go")).lets_through(FilterSubject(languages=["Python", "YAML"])))
        self.assertFalse(LanguageFilter(("Rust",)).lets_through(FilterSubject(languages=["Python"])))

    def test_no_filter_matches_every_project(self):
        self.assertTrue(LanguageFilter().lets_through(FilterSubject(languages=[])))

    def test_no_languages_differs_from_not_known(self):
        self.assertFalse(LanguageFilter(("Python",)).lets_through(FilterSubject(languages=[])))
        self.assertTrue(LanguageFilter(("Python",)).lets_through(FilterSubject(languages=None)))


class TechnologyFilterTests(SimpleTestCase):
    def test_one_technology_in_common_is_enough(self):
        either = TechnologyFilter(("Terraform", "Kubernetes"))
        self.assertTrue(either.lets_through(FilterSubject(technologies=["Kubernetes"])))
        self.assertFalse(either.lets_through(FilterSubject(technologies=["Docker"])))

    def test_a_project_not_looked_at_yet_may_use_any(self):
        self.assertTrue(TechnologyFilter(("Kubernetes",)).lets_through(FilterSubject(technologies=None)))
        self.assertFalse(TechnologyFilter(("Kubernetes",)).lets_through(FilterSubject(technologies=[])))

    def test_only_technologies_gitgrit_can_detect(self):
        with self.assertRaisesMessage(InvalidStandard, "“Kubernets” isn't a technology GitGrit knows"):
            TechnologyFilter(("Kubernets",)).check()


class StandardFiltersTests(SimpleTestCase):
    filters = StandardFilters.of(["push"], "^main$", ["Python"], ["Django"])
    fits = {"event": "push", "ref": "main", "languages": ["Python"], "technologies": ["Django"]}

    def test_all_must_let_it_through(self):
        self.assertTrue(self.filters.let_through(FilterSubject(**self.fits)))
        for other in ({"event": "tag"}, {"ref": "dev"}, {"languages": ["Go"]}, {"technologies": ["Docker"]}):
            with self.subTest(other):
                self.assertFalse(self.filters.let_through(FilterSubject(**self.fits | other)))

    def test_for_a_project_whatever_the_change(self):
        self.assertTrue(self.filters.are_for_project(FilterSubject(**self.fits | {"event": "tag", "ref": "dev"})))
        self.assertFalse(self.filters.are_for_project(FilterSubject(**self.fits | {"technologies": []})))

    def test_says_why_it_is_not_for_a_project(self):
        why = lambda **more: self.filters.why_not_for_project(FilterSubject(**self.fits | more))  # noqa: E731
        self.assertEqual(why(), "")
        self.assertEqual(why(languages=[]), "This project has no Python code.")
        self.assertEqual(why(technologies=["Docker"]), "This project doesn't use Django.")

    def test_says_when_only_the_project_does_not_fit(self):
        self.assertTrue(self.filters.only_miss_the_project(FilterSubject(**self.fits | {"languages": ["Go"]})))
        self.assertTrue(self.filters.only_miss_the_project(FilterSubject(**self.fits | {"technologies": []})))
        self.assertFalse(self.filters.only_miss_the_project(FilterSubject(**self.fits)))
        self.assertFalse(
            self.filters.only_miss_the_project(FilterSubject(**self.fits | {"technologies": [], "ref": "dev"}))
        )

    def test_stored_and_read_back_the_same(self):
        self.assertEqual(StandardFilters.from_criteria(self.filters.to_criteria()), self.filters)
        self.assertEqual(StandardFilters.from_criteria(None), StandardFilters())
        self.assertNotIn("technologies", StandardFilters.of(["push"]).to_criteria())
