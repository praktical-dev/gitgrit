"""An instance stays out of search engines unless GITGRIT_SEARCH_INDEXING is on.

Staging was crawled and Google listed it as a copy of app.gitgrit.dev; a
self-hosted installation is private. Only a public instance turns indexing on.
"""

from django.test import TestCase, override_settings


class SearchIndexingMiddlewareTests(TestCase):
    def test_noindex_by_default(self):
        response = self.client.get("/accounts/login/")
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")

    def test_noindex_on_redirects_and_errors_too(self):
        self.assertEqual(
            self.client.get("/no-such-page/")["X-Robots-Tag"], "noindex, nofollow"
        )
        self.assertEqual(
            self.client.get("/settings/")["X-Robots-Tag"], "noindex, nofollow"
        )

    @override_settings(SEARCH_INDEXING=True)
    def test_indexable_when_turned_on(self):
        response = self.client.get("/accounts/login/")
        self.assertNotIn("X-Robots-Tag", response)
