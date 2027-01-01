"""What started a commit's check decides whether it can stand in for another
check of the same change: one check per commit for its push, its pull
request and CI's request; never a manual or scheduled run."""
from django.test import SimpleTestCase

from app.domain.scoring import CheckOrigin


class CheckOriginTests(SimpleTestCase):
    def test_a_push_check_is_a_check_of_the_change(self):
        assert CheckOrigin(event_type="push", triggered_by="dana").checks_a_change()

    def test_a_pull_request_check_is_a_check_of_the_change(self):
        assert CheckOrigin(event_type="pull_request", triggered_by="dana").checks_a_change()

    def test_ci_asking_is_a_check_of_the_change(self):
        assert CheckOrigin(event_type="manual", triggered_by="gitgrit check").checks_a_change()

    def test_a_manual_run_is_not(self):
        assert not CheckOrigin(event_type="manual", triggered_by="manual").checks_a_change()

    def test_a_scheduled_run_is_not(self):
        assert not CheckOrigin(event_type="schedule", triggered_by="schedule").checks_a_change()

    def test_other_webhook_events_are_not(self):
        assert not CheckOrigin(event_type="release", triggered_by="dana").checks_a_change()
