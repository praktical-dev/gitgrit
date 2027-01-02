"""The Marketplace by label, and the label's picture on every screen that lists standards."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from model_bakery import baker

from app.application import marketplace_service
from app.domain.models import MarketplaceStandard, Membership, Tenant
from tests.presentation.test_smart_tables import NON_MANIFEST_STORAGES

DOCKER = "app/images/labels/docker.webp"


@override_settings(STORAGES=NON_MANIFEST_STORAGES)
class MarketplacePagesTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="ada", email="ada@example.com", password="x")
        self.tenant = Tenant.objects.create(name="Acme", slug="acme")
        Membership.objects.create(user=self.user, tenant=self.tenant)
        self.client.force_login(self.user)
        for slug, name, labels in (
            ("no-leaks", "No Leaks", ["security", "secrets"]),
            ("small-images", "Small Images", ["docker", "security"]),
        ):
            MarketplaceStandard.objects.create(slug=slug, name=name, code="x = 1", suggested_labels=labels)

    def page(self, name, *args, **query):
        response = self.client.get(reverse(name, args=args), query)
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_the_front_page_shows_pictured_labels_in_use_and_no_standards(self):
        page = self.page("marketplace_browse")
        self.assertLess(page.index("?q=label:security"), page.index("?q=label:docker"))
        self.assertIn(DOCKER, page)
        self.assertNotIn("?q=label:secrets", page)
        self.assertNotIn("?q=label:django", page)
        self.assertNotIn("No Leaks", page)

    def test_explore_shows_every_standard_and_its_labels_pictures(self):
        page = self.page("marketplace_explore", q="label:docker")
        self.assertIn("No Leaks", page)
        self.assertIn("Small Images", page)
        self.assertIn(DOCKER, page)
        self.assertIn('value="label:docker"', page)

    def test_a_search_from_the_front_page_starts_the_filter(self):
        self.assertIn('value="leaks&quot;&gt;&lt;b&gt;"', self.page("marketplace_explore", q='leaks"><b>'))

    def test_an_installed_standard_brings_its_labels_pictures_and_guidance(self):
        MarketplaceStandard.objects.filter(slug="small-images").update(
            description="Big images are slow.", remediation="Use a smaller base.", references=["https://example.com/images"]
        )
        standard, _ = marketplace_service.install_standard(self.tenant, self.user, "small-images")
        project = baker.make("app.Project", tenant=self.tenant, name="shop", platform_connection__tenant=self.tenant)
        self.assertIn(DOCKER, self.page("standard_list"))
        picker = self.client.get(reverse("project_standards", args=[project.pk]), {"embed": "tab"}, headers={"HX-Request": "true"})
        self.assertIn(DOCKER, picker.content.decode())
        for page in (
            self.page("marketplace_standard_preview", "small-images"),
            self.page("standard_detail", standard.pk),
            self.page("standard_version_detail", standard.versions.get().pk),
        ):
            self.assertIn(DOCKER, page)
            self.assertIn("Big images are slow.", page)
            self.assertIn("Use a smaller base.", page)
            self.assertIn('href="https://example.com/images"', page)
