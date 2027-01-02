"""A workspace chooses pictures for its own labels, and writes guidance for its own standards."""
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from app.domain.models import LabelPicture, Membership, Standard, StandardLabel, Tenant
from app.infrastructure import upload_storage

PYTHON = "app/images/labels/python.webp"
CODE = 'def evaluate(project):\n    return {"passed": True, "score": 100, "message": "OK", "details": {}}\n'


class WorkspaceStandardTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(username="ada", email="ada@example.com", password="x")
        self.tenant = Tenant.objects.create(name="Acme", slug="acme")
        self.membership = Membership.objects.create(user=user, tenant=self.tenant, role="maintainer")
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

    def test_a_member_sees_the_pictures_and_changes_none(self):
        self.upload(self.label)
        picture = LabelPicture.objects.get()
        self.membership.role = "member"
        self.membership.save()
        self.assertEqual(self.client.get(reverse("uploaded_label_picture", args=[picture.pk])).status_code, 200)
        self.assertNotIn("label_pictures_modal", self.client.get(reverse("standard_list")).content.decode())
        self.choose(self.label, "python")
        self.upload(self.label, color="red")
        self.client.post(reverse("remove_label_picture", args=[picture.pk]))
        self.label.refresh_from_db()
        self.assertEqual((self.label.picture, self.label.uploaded_picture), ("", picture))
        self.assertEqual(LabelPicture.objects.count(), 1)

    def test_only_the_librarys_pictures_and_the_workspaces_labels(self):
        self.assertEqual(self.choose(self.label, "../logo").status_code, 400)
        self.assertEqual(self.choose(self.label, "secrets").status_code, 400)
        other = StandardLabel.objects.create(tenant=Tenant.objects.create(name="Other", slug="other"), name="theirs")
        self.assertEqual(self.choose(other, "python").status_code, 404)
        self.assertNotIn("theirs", self.client.get(reverse("label_pictures")).content.decode())

    def upload(self, label, color="teal", data=None):
        if data is None:
            out = BytesIO()
            Image.new("RGB", (300, 200), color).save(out, "PNG")
            data = out.getvalue()
        return self.client.post(
            reverse("upload_label_picture", args=[label.pk]), {"file": SimpleUploadedFile("logo.png", data, "image/png")}
        )

    def test_an_uploaded_picture_shows_and_other_labels_may_wear_it(self):
        response = self.upload(self.label)
        self.assertIn("smart-table:reload", response["HX-Trigger"])
        picture = LabelPicture.objects.get(tenant=self.tenant)
        address = reverse("uploaded_label_picture", args=[picture.pk])
        self.assertIn(address, self.listed())
        served = self.client.get(address)
        self.assertEqual((served.status_code, served["Content-Type"]), (200, "image/webp"))
        self.assertIn("private", served["Cache-Control"])

        other = StandardLabel.objects.create(tenant=self.tenant, name="payments")
        self.client.post(reverse("choose_label_picture", args=[other.pk]), {"uploaded": picture.pk})
        other.refresh_from_db()
        self.assertEqual(other.uploaded_picture, picture)
        self.upload(other)
        self.assertEqual(LabelPicture.objects.count(), 1)

        self.choose(self.label, "python")
        self.assertIn(PYTHON, self.listed())
        self.assertNotIn(address, self.listed())

    def test_another_workspace_neither_sees_nor_uses_it(self):
        self.upload(self.label)
        picture = LabelPicture.objects.get()
        stranger = get_user_model().objects.create_user(username="eve", email="eve@example.com", password="x")
        theirs = Tenant.objects.create(name="Other", slug="other")
        Membership.objects.create(user=stranger, tenant=theirs, role="maintainer")
        label = StandardLabel.objects.create(tenant=theirs, name="theirs")
        self.client.force_login(stranger)
        address = reverse("uploaded_label_picture", args=[picture.pk])
        self.assertEqual(self.client.get(address).status_code, 404)
        self.assertEqual(self.upload(self.label).status_code, 404)
        self.assertEqual(
            self.client.post(reverse("choose_label_picture", args=[label.pk]), {"uploaded": picture.pk}).status_code, 404
        )
        self.assertEqual(self.client.post(reverse("remove_label_picture", args=[picture.pk])).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(address).status_code, 302)

    def test_a_refused_picture_says_why_and_changes_nothing(self):
        self.choose(self.label, "python")
        self.assertContains(self.upload(self.label, data=b"not a picture"), "PNG, JPG or WebP picture we can read")
        self.assertContains(self.upload(self.label, data=b"x" * (2 * 1024 * 1024 + 1)), "over 2 MB")
        self.assertFalse(LabelPicture.objects.exists())
        self.assertIn(PYTHON, self.listed())

    def test_a_deleted_picture_takes_its_file_with_it(self):
        for delete in (
            lambda picture: self.client.post(reverse("remove_label_picture", args=[picture.pk])),
            lambda picture: self.tenant.delete(),
        ):
            self.upload(self.label)
            picture = LabelPicture.objects.get()
            self.assertTrue(upload_storage.read_file(picture.file_key))
            with self.captureOnCommitCallbacks(execute=True):
                delete(picture)
            with self.assertRaises(FileNotFoundError):
                upload_storage.read_file(picture.file_key)
            if StandardLabel.objects.filter(pk=self.label.pk).exists():
                self.label.refresh_from_db()
                self.assertIsNone(self.label.uploaded_picture)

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
