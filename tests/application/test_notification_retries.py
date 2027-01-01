"""A notification that fails to go out is tried again later, as a new job,
and every outside call gives up after 10 s."""
from __future__ import annotations

from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, TestCase, override_settings

from app import tasks
from app.application.notifications.delivery_retries import DeliveryRetries


class DeliveryRetriesTests(SimpleTestCase):
    def test_a_failure_defers_the_next_attempt_later(self):
        task = mock.Mock()
        task.name = "send_email"

        delay = DeliveryRetries.after_failure(task, 1, template="t", to=["a@example.com"], context={})

        self.assertEqual(delay, timedelta(minutes=1))
        task.configure.assert_called_once_with(schedule_in={"seconds": 60})
        task.configure.return_value.defer.assert_called_once_with(
            template="t", to=["a@example.com"], context={}, attempt=2
        )

    def test_the_last_attempt_defers_nothing(self):
        task = mock.Mock()
        task.name = "send_email"

        self.assertIsNone(DeliveryRetries.after_failure(task, 4, template="t", to=[], context={}))
        task.configure.assert_not_called()


class SendEmailRetryTests(SimpleTestCase):
    def test_a_failed_send_fails_its_job_and_tries_again_later(self):
        with mock.patch("app.infrastructure.mailer.send_templated", side_effect=TimeoutError("timed out")), \
             mock.patch.object(DeliveryRetries, "after_failure") as retry:
            with self.assertRaises(TimeoutError):
                tasks.send_email.func(template="t", to=["a@example.com"], context={"x": 1}, attempt=2)
        retry.assert_called_once_with(tasks.send_email, 2, template="t", to=["a@example.com"], context={"x": 1})

    def test_a_sent_email_is_not_tried_again(self):
        with mock.patch("app.infrastructure.mailer.send_templated"), \
             mock.patch.object(DeliveryRetries, "after_failure") as retry:
            tasks.send_email.func(template="t", to=["a@example.com"], context={})
        retry.assert_not_called()

    def test_a_failed_team_alert_tries_again_later(self):
        with mock.patch("app.infrastructure.team_alerts.publish", side_effect=OSError("down")), \
             mock.patch.object(DeliveryRetries, "after_failure") as retry:
            with self.assertRaises(OSError):
                tasks.post_team_alert.func(subject="s", message="m")
        retry.assert_called_once_with(tasks.post_team_alert, 1, subject="s", message="m")


class DeliverNotificationRetryTests(TestCase):
    def test_failed_channels_are_tried_again_later(self):
        with mock.patch("app.application.notifications.dispatcher.dispatch", return_value=["email"]), \
             mock.patch.object(DeliveryRetries, "after_failure") as retry:
            tasks.deliver_notification.func(notification_id="n1", attempt=3)
        retry.assert_called_once_with(tasks.deliver_notification, 3, notification_id="n1")

    def test_a_delivery_with_no_failure_is_not_tried_again(self):
        with mock.patch("app.application.notifications.dispatcher.dispatch", return_value=[]), \
             mock.patch.object(DeliveryRetries, "after_failure") as retry:
            tasks.deliver_notification.func(notification_id="n1")
        retry.assert_not_called()


class OutsideCallTimeoutTests(SimpleTestCase):
    def test_email_gives_up_after_ten_seconds_over_smtp_and_ses_and_tries_once(self):
        self.assertEqual(settings.EMAIL_TIMEOUT, 10)
        self.assertEqual(settings.AWS_SES_CONFIG.read_timeout, 10)
        self.assertEqual(settings.AWS_SES_CONFIG.retries, {"total_max_attempts": 1})

    @override_settings(GITGRIT_ALERTS_SNS_TOPIC_ARN="arn:aws:sns:eu-north-1:000000000000:alerts")
    def test_a_team_alert_gives_up_after_ten_seconds_and_tries_once(self):
        from app.infrastructure import team_alerts

        with mock.patch("boto3.client") as client:
            team_alerts.publish("subject", "message")
        config = client.call_args.kwargs["config"]
        self.assertEqual(config.read_timeout, 10)
        self.assertEqual(config.retries, {"total_max_attempts": 1})
