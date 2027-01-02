"""The sandbox reads a downloaded commit's files from the directory the host
mounts at /repository, and the rest from the platform."""
import json
import sys
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from tests.support import TmpPathMixin

SANDBOX_DIR = Path(__file__).resolve().parents[1] / "sandbox_image"
if str(SANDBOX_DIR) not in sys.path:
    sys.path.insert(0, str(SANDBOX_DIR))

from providers.downloaded import DownloadedProvider  # noqa: E402
from providers.factory import create_provider  # noqa: E402
from providers.github import GitHubProvider  # noqa: E402


class DownloadedProviderTests(TmpPathMixin, SimpleTestCase):
    def setUp(self):
        super().setUp()
        (self.tmp_path / "files/src").mkdir(parents=True)
        (self.tmp_path / "files/src/app.py").write_bytes(b"a\r\nb")
        (self.tmp_path / "files/logo.png").write_bytes(b"\x89PNG\xff")
        (self.tmp_path / "secret").write_text("outside")
        (self.tmp_path / "files.json").write_text(json.dumps(["big.json", "logo.png", "src/app.py"]))
        self.platform = mock.Mock()
        self.platform.get_file_content.return_value = "from the platform"
        self.provider = DownloadedProvider(self.platform, root=str(self.tmp_path))

    def test_files_are_read_without_the_platform(self):
        self.assertEqual(self.provider.list_files(), ["big.json", "logo.png", "src/app.py"])
        self.assertEqual(self.provider.get_file_content("src/app.py"), "a\r\nb", "as the platform hands it over")
        self.assertEqual(self.provider.get_file_content("./src/app.py"), "a\r\nb")
        self.assertEqual(self.provider.get_file_size("src/app.py"), 4)
        for path in ("missing", "logo.png", "src", "../secret"):
            self.assertIsNone(self.provider.get_file_content(path), path)
        self.platform.get_file_content.assert_not_called()

    def test_a_file_that_was_not_kept_comes_from_the_platform(self):
        self.assertEqual(self.provider.get_file_content("big.json"), "from the platform")
        self.platform.get_file_content.assert_called_once_with("big.json")

    def test_what_is_not_a_file_comes_from_the_platform(self):
        for question in ("get_languages", "get_members", "get_contributors", "get_default_branch", "get_topics",
                         "get_metadata"):
            self.assertIs(getattr(self.provider, question)(), getattr(self.platform, question).return_value)

    def test_the_factory_uses_it_only_when_a_commit_is_mounted(self):
        given = {"platform": "github", "project_id": "1", "access_token": "t", "full_path": "acme/shop"}
        self.assertIsInstance(create_provider(**given), GitHubProvider)
        with mock.patch("providers.downloaded.REPOSITORY_ROOT", str(self.tmp_path)), mock.patch.object(
            DownloadedProvider, "is_there", return_value=True
        ), mock.patch.object(DownloadedProvider.__init__, "__defaults__", (str(self.tmp_path),)):
            provider = create_provider(**given)
        self.assertIsInstance(provider, DownloadedProvider)
        self.assertIsInstance(provider.platform, GitHubProvider)
