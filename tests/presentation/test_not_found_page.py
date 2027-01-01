"""An address that doesn't exist shows GitGrit's own 404 page, with a way back."""
from django.test import TestCase, override_settings
from model_bakery import baker


@override_settings(DEBUG=False)
class NotFoundPageTests(TestCase):
    def setUp(self):
        self.user = baker.make("app.User", is_superuser=True)

    def test_signed_out(self):
        response = self.client.get("/no-such-page/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertNotContains(response, "another workspace", status_code=404)

    def test_signed_in(self):
        tenant = baker.make("app.Tenant", name="Home", slug="home")
        baker.make("app.Membership", user=self.user, tenant=tenant, role="owner")
        self.client.force_login(self.user)

        response = self.client.get("/no-such-page/")

        self.assertContains(response, "Go to the dashboard", status_code=404)
        self.assertContains(response, "another workspace", status_code=404)
