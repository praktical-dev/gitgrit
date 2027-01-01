"""A request to check one commit (CI's ``gitgrit check``, or a webhook
after CI asked): the commit's newest check answers it when it is still going
or ended in a verdict, and expects every standard the request names; a check
that ended with no score does not, so asking again retries it."""
from django.test import SimpleTestCase

from app.domain.importance import Importance
from app.domain.scoring import (
    CheckRun,
    CommitCheckRequest,
    ExpectedStandards,
    StandardRunResult,
    StandardRunStatus,
)

PASSED, FAILED, ERROR, RUNNING = (
    StandardRunStatus.PASSED,
    StandardRunStatus.FAILED,
    StandardRunStatus.ERROR,
    StandardRunStatus.RUNNING,
)


def check(*results, expected=("lint", "docs")):
    return CheckRun(
        commit_sha="a" * 40,
        expected=ExpectedStandards(tuple(expected)),
        results=tuple(
            StandardRunResult(standard_id=name, standard_name=name, status=status, standard_score=100,
                              importance=Importance.REQUIRED)
            for name, status in results
        ),
    )


ASK = CommitCheckRequest()


class CommitCheckRequestTests(SimpleTestCase):
    def test_a_check_still_going_answers_it(self):
        assert ASK.answered_by(check(("lint", PASSED), ("docs", RUNNING)))

    def test_a_scored_check_answers_it(self):
        assert ASK.answered_by(check(("lint", PASSED), ("docs", PASSED)))

    def test_a_failed_check_answers_it_the_same_commit_fails_again(self):
        assert ASK.answered_by(check(("lint", PASSED), ("docs", FAILED)))

    def test_a_check_with_no_score_is_retried(self):
        assert not ASK.answered_by(check(("lint", PASSED), ("docs", ERROR)))
        assert not ASK.answered_by(check(("lint", PASSED)))  # docs never ran

    def test_a_webhook_that_would_run_more_needs_a_new_check(self):
        webhook = CommitCheckRequest(needed=("lint", "docs", "license"))
        assert not webhook.answered_by(check(("lint", PASSED), ("docs", PASSED)))

    def test_a_check_expecting_more_than_needed_still_answers(self):
        webhook = CommitCheckRequest(needed=("lint",))
        assert webhook.answered_by(check(("lint", PASSED), ("docs", PASSED)))

    def test_no_check_or_one_expecting_nothing_answers_nothing(self):
        assert not ASK.answered_by(None)
        assert not ASK.answered_by(check(expected=()))
