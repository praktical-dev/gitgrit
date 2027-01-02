"""A workspace chooses pictures for its own labels, and writes guidance for its own standards."""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from app.domain.models import Membership, Standard, StandardLabel, Tenant
from tests.presentation.test_smart_tables import NON_MANIFEST_STORAGES

PYTHON = "app/images/labels/python.webp"
CODE = 'def evaluate(project):\n    return {"passed": True, "score": 100, "message": "OK", "details": {}}\n'


@override_settings(STORAGES=NON_MANIFEST_STORAGES)
class WorkspaceStandardTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="ada", email="ada@example.com", password="x")
        self.tenant = Tenant.objects.create(name="Acme", slug="acme")
        Membership.objects.create(user=user, tenant=self.tenant)
        self.client.force_login(user)
        self.label = StandardLabel.objects.create(tenant=self.tenant, name="platform")
        self.standard = Standard.objects.create(tenant=self.tenant, name="Uses our library", code=CODE)
        self.standard.labels.add(self.label)

    def choose(self, label, picture):
        return self.client.post(reverse("choose_label_picture", args=[label.pk]), {"picture": picture})

    def listed(self):
        page = self.client.get(reverse("standard_list")).content.decode()
        return page[page.index("data-smart-row"):]

    def test_a_chosen_picture_shows_wherever_the_label_does(self):
        self.assertNotIn(PYTHON, self.listed())
        response = self.choose(self.label, "python")
        self.assertIn("smart-table:reload", response["HX-Trigger"])
        self.assertIn(PYTHON, self.listed())
        self.assertIn(PYTHON, self.client.get(reverse("standard_detail", args=[self.standard.pk])).content.decode())
        self.choose(self.label, "")
        self.assertNotIn(PYTHON, self.listed())

    def test_only_the_librarys_pictures_and_the_workspaces_labels(self):
        self.assertEqual(self.choose(self.label, "../logo").status_code, 400)
        self.assertEqual(self.choose(self.label, "secrets").status_code, 400)
        other = StandardLabel.objects.create(tenant=Tenant.objects.create(name="Other", slug="other"), name="theirs")
        self.assertEqual(self.choose(other, "python").status_code, 404)
        self.assertNotIn("theirs", self.client.get(reverse("label_pictures")).content.decode())

    def edit(self, **data):
        return self.client.post(
            reverse("edit_standard", args=[self.standard.pk]), {"name": self.standard.name, "code": CODE, "enabled": "on", **data}
        )

    def test_guidance_is_written_versioned_and_brought_back(self):
        self.edit(description="Why", remediation="Use it", references="https://example.com/library")
        first = self.standard.versions.get()
        self.edit(description="Why", remediation="Something else")
        self.standard.refresh_from_db()
        self.assertEqual((self.standard.remediation, self.standard.references), ("Something else", []))
        self.client.post(reverse("revert_standard_version", args=[first.pk]))
        self.standard.refresh_from_db()
        self.assertEqual(
            (self.standard.remediation, self.standard.references), ("Use it", ["https://example.com/library"])
        )

    def test_an_address_that_is_not_one_is_sent_back(self):
        response = self.edit(references="javascript:alert(1)")
        self.assertContains(response, "a web address")
        self.assertContains(response, "javascript:alert(1)</textarea>")
        self.standard.refresh_from_db()
        self.assertEqual(self.standard.references, [])
