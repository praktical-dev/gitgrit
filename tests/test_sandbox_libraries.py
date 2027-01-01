"""The libraries standards can import: customers' code relies on them."""
from pathlib import Path

from django.test import SimpleTestCase

REQUIREMENTS = Path(__file__).resolve().parent.parent / "sandbox_image" / "requirements.txt"


class SandboxLibrariesTests(SimpleTestCase):
    def test_standards_can_still_read_yaml(self):
        """It once came with another package, and was gone together with it."""
        self.assertRegex(REQUIREMENTS.read_text(), r"(?m)^pyyaml==")
