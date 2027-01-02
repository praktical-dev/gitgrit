"""Rule 5: what a standard answers."""
from django.test import SimpleTestCase

from app.domain.scoring import StandardRunStatus as Status
from app.domain.standards import StandardResult


class StandardResultTests(SimpleTestCase):
    def test_passed_and_failed_keep_their_score(self):
        passed = StandardResult.of({"passed": True, "score": 90, "message": "ok", "details": {"n": 1}})
        self.assertEqual((passed.status, passed.score, passed.message, passed.details), (Status.PASSED, 90, "ok", {"n": 1}))
        self.assertEqual(StandardResult.of({"passed": False, "score": 30}).status, Status.FAILED)

    def test_nothing_to_check_has_no_score(self):
        result = StandardResult.of({"applicable": False, "passed": True, "score": 100, "message": "no CronJobs"})
        self.assertEqual((result.status, result.score, result.message), (Status.SKIPPED, 0, "no CronJobs"))

    def test_an_error_beats_everything(self):
        result = StandardResult.of({"passed": True, "applicable": False, "details": {"error": True}})
        self.assertEqual(result.status, Status.ERROR)

    def test_something_that_is_no_result_never_passes(self):
        for returned in (None, True, [], "passed"):
            with self.subTest(returned=returned):
                self.assertEqual(StandardResult.of(returned).status, Status.ERROR)

    def test_a_score_stays_between_0_and_100(self):
        for given, kept in ((250, 100), (-5, 0), ("high", 0), (None, 0), (79.9, 79), (float("inf"), 0)):
            with self.subTest(given=given):
                self.assertEqual(StandardResult.of({"passed": True, "score": given}).score, kept)
