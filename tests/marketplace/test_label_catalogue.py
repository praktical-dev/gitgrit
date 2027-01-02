"""Which picture stands for a standard."""
from django.test import SimpleTestCase

from app.application.marketplace_library import LabelCatalogue, LibraryLabel


class LabelCatalogueTests(SimpleTestCase):
    def setUp(self):
        self.catalogue = LabelCatalogue([
            LibraryLabel("security", "Security", picture="security.webp"),
            LibraryLabel("docker", "Docker", picture="docker.webp"),
            LibraryLabel("cost", "Cost"),
        ])

    def picture(self, *names):
        label = self.catalogue.picture_for(names)
        return label and label.picture

    def test_the_most_specific_label_gives_the_picture(self):
        self.assertEqual(self.picture("security", "docker"), "docker.webp")
        self.assertEqual(self.picture("docker", "security"), "docker.webp")

    def test_labels_without_a_picture_are_passed_over(self):
        self.assertEqual(self.picture("cost", "security", "our-own"), "security.webp")
        self.assertIsNone(self.picture("cost", "our-own"))
        self.assertIsNone(self.picture())

    def test_a_workspace_may_write_the_name_its_own_way(self):
        self.assertEqual(self.picture("Docker"), "docker.webp")
