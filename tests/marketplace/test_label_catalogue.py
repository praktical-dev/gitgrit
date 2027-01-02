"""Which picture a label wears."""
from django.test import SimpleTestCase

from app.application.marketplace_library import LabelCatalogue, LibraryLabel

SECURITY = "app/images/labels/security.webp"
DOCKER = "app/images/labels/docker.webp"


class LabelCatalogueTests(SimpleTestCase):
    def setUp(self):
        self.catalogue = LabelCatalogue([
            LibraryLabel("security", "Security", picture="security.webp"),
            LibraryLabel("docker", "Docker", picture="docker.webp"),
            LibraryLabel("cost", "Cost"),
        ])

    def test_a_label_wears_its_own_picture_however_it_is_written(self):
        self.assertEqual(self.catalogue.picture_path("docker"), DOCKER)
        self.assertEqual(self.catalogue.picture_path("Docker"), DOCKER)

    def test_the_picture_a_workspace_chose_comes_first(self):
        self.assertEqual(self.catalogue.picture_path("platform", "security"), SECURITY)
        self.assertEqual(self.catalogue.picture_path("docker", "security"), SECURITY)

    def test_without_a_picture_it_is_just_a_name(self):
        for name in ("cost", "platform"):
            self.assertEqual(self.catalogue.picture_path(name), "")

    def test_a_choice_the_library_no_longer_has_falls_back(self):
        self.assertEqual(self.catalogue.picture_path("docker", "gone"), DOCKER)
        self.assertEqual(self.catalogue.picture_path("docker", "cost"), DOCKER)
