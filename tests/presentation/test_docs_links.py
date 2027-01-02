"""The app links to the website of its own environment (DOCS_URL)."""
import re

from django.test import TestCase, override_settings
from django.urls import reverse
from model_bakery import baker

STAGING = "https://staging.gitgrit.dev"


class TestDocsLinks(TestCase):
    def setUp(self):
        self.client.force_login(baker.make("app.Membership", role="owner").user)

    def test_production_is_the_default(self):
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn('href="https://gitgrit.dev/getting-started/quickstart/"', html)
        self.assertIn('href="https://gitgrit.dev/legal/privacy/"', html)

    @override_settings(DOCS_URL=STAGING)
    def test_no_page_leaves_staging(self):
        pages = [self.client.get(reverse(name)) for name in ("dashboard", "connect_agent")]
        self.client.logout()
        pages.append(self.client.get(reverse("home")))
        for page in pages:
            html = page.content.decode()
            self.assertIn(f'href="{STAGING}/', html)
            self.assertEqual(re.findall(r'https://gitgrit\.dev[^"<]*', html), [])
