"""When a failed notification delivery is tried again
(``app.domain.notifications.delivery_retry``)."""
from datetime import timedelta

from django.test import SimpleTestCase

from app.domain.notifications.delivery_retry import CALL_TIMEOUT_SECONDS, MOST_ATTEMPTS, DeliveryRetry


class DeliveryRetryTests(SimpleTestCase):
    def test_an_outside_call_gives_up_after_ten_seconds(self):
        self.assertEqual(CALL_TIMEOUT_SECONDS, 10)

    def test_a_failure_is_tried_again_after_one_then_five_then_thirty_minutes(self):
        self.assertEqual(
            [(DeliveryRetry(n).next_attempt, DeliveryRetry(n).delay) for n in (1, 2, 3)],
            [(2, timedelta(minutes=1)), (3, timedelta(minutes=5)), (4, timedelta(minutes=30))],
        )

    def test_after_the_last_attempt_it_is_not_tried_again(self):
        self.assertEqual(MOST_ATTEMPTS, 4)
        self.assertIsNone(DeliveryRetry(4).next_attempt)
        self.assertIsNone(DeliveryRetry(4).delay)
