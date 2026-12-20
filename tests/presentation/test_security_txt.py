import re
from datetime import datetime, timedelta, timezone

from django.test import TestCase, override_settings


class SecurityTxtTests(TestCase):
    """/.well-known/security.txt tells anyone where to report a security problem (RFC 9116)."""

    def get(self):
        return self.client.get("/.well-known/security.txt")

    def fields(self, response):
        return [tuple(line.split(": ", 1)) for line in response.content.decode().splitlines()]

    def test_served_as_plain_text_without_signing_in(self):
        response = self.get()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain; charset=utf-8")

    def test_lists_every_contact(self):
        with override_settings(GITGRIT_SECURITY_CONTACTS=["mailto:security@example.com", "https://example.com/report"]):
            fields = self.fields(self.get())

        self.assertIn(("Contact", "mailto:security@example.com"), fields)
        self.assertIn(("Contact", "https://example.com/report"), fields)

    def test_expires_less_than_a_year_ahead(self):
        expires = dict(self.fields(self.get()))["Expires"]

        self.assertRegex(expires, r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        when = datetime.strptime(expires, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        self.assertGreater(when, now + timedelta(days=30))
        self.assertLess(when, now + timedelta(days=365))

    def test_canonical_is_its_own_address(self):
        fields = dict(self.fields(self.get()))

        self.assertTrue(re.match(r"^https?://[^/]+/\.well-known/security\.txt$", fields["Canonical"]))

    def test_only_get(self):
        self.assertEqual(self.client.post("/.well-known/security.txt").status_code, 405)
