"""A commit downloaded once for a job: only files that are exactly the
commit's are kept, and it can only ever fall back to the API."""
import hashlib
import io
import os
import tarfile
import time
from contextlib import contextmanager
from unittest import mock

from django.test import SimpleTestCase

from app.domain.evidence import SourceUnreadable
from app.infrastructure.commit_files import CommitDownload, DownloadedSource
from tests.support import TmpPathMixin

SHA = "a" * 40


def blob_id(content: bytes, kind=hashlib.sha1) -> str:
    return kind(b"blob %d\0" % len(content) + content).hexdigest()


class FakePlatform:
    """A repository of ``files``, whose archive holds ``archived`` instead
    where that differs, and ``links``."""

    def __init__(self, files, archived=None, links=(), kind=hashlib.sha1):
        self.ids = {path: blob_id(content, kind) for path, content in files.items()}
        self.ids |= {path: blob_id(target.encode(), kind) for path, target in links}
        self.archived = {**files, **(archived or {})}
        self.links = links

    def get_file_ids(self, full_path, ref):
        return self.ids

    @contextmanager
    def open_archive(self, full_path, sha):
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w:gz") as tar:
            for path, content in self.archived.items():
                if content is None:
                    continue
                info = tarfile.TarInfo(f"acme-shop-aaaa/{path}")
                info.size = len(content)
                tar.addfile(info, io.BytesIO(content))
            for path, target in self.links:
                info = tarfile.TarInfo(f"acme-shop-aaaa/{path}")
                info.type, info.linkname = tarfile.SYMTYPE, target
                tar.addfile(info)
        yield io.BytesIO(out.getvalue())


class CommitDownloadTests(TmpPathMixin, SimpleTestCase):
    def fetch(self, platform):
        return CommitDownload(self.tmp_path).fetch(platform, "acme/shop", SHA)

    def kept(self, commit):
        return {path for path in commit.paths if commit.kept(path)}

    def test_keeps_the_commits_files_without_the_archives_folder(self):
        commit = self.fetch(FakePlatform({"README.md": b"# Shop", "src/app.py": b"print(1)"}))
        self.assertEqual(commit.paths, ["README.md", "src/app.py"])
        self.assertEqual(commit.kept("src/app.py").read_bytes(), b"print(1)")
        self.assertIsNone(commit.kept("nope"))

    def test_what_the_archive_leaves_out_or_rewrites_is_listed_but_not_kept(self):
        files = {"a.py": b"1", "tests/t.py": b"2", "version.txt": b"$Format:%H$"}
        commit = self.fetch(FakePlatform(files, archived={"tests/t.py": None, "version.txt": b"aaaa"}))
        self.assertEqual(commit.paths, ["a.py", "tests/t.py", "version.txt"])
        self.assertEqual(self.kept(commit), {"a.py"})

    def test_links_large_files_and_files_the_commit_does_not_have_are_not_kept(self):
        platform = FakePlatform(
            {"a.py": b"1", "big.bin": b"x" * 50}, archived={"../../evil": b"x", "extra": b"x"},
            links=[("link", "/etc/passwd")],
        )
        with mock.patch.object(CommitDownload, "MAX_FILE_BYTES", 10):
            commit = self.fetch(platform)
        self.assertEqual(commit.paths, ["a.py", "big.bin", "link"])
        self.assertEqual(self.kept(commit), {"a.py"})
        self.assertEqual(
            sorted(p.name for p in self.tmp_path.rglob("*") if p.is_file()), ["a.py", "files.json"]
        )

    def test_never_writes_outside_its_directory_whatever_the_platform_lists(self):
        self.assertIsNone(self.fetch(FakePlatform({"../../evil": b"x"})))
        self.assertEqual(list(self.tmp_path.rglob("evil")), [])

    def test_stops_at_its_limit_and_keeps_what_it_has(self):
        files = {f"{i}.txt": bytes([65 + i]) * 10 for i in range(5)}
        with mock.patch.object(CommitDownload, "MAX_KEPT_BYTES", 15):
            commit = self.fetch(FakePlatform(files))
        self.assertEqual(len(commit.paths), 5)
        self.assertEqual(self.kept(commit), {"0.txt", "1.txt"})

    def test_a_repository_with_sha256_ids(self):
        commit = self.fetch(FakePlatform({"a.py": b"1"}, kind=hashlib.sha256))
        self.assertEqual(self.kept(commit), {"a.py"})

    def test_a_failure_leaves_nothing_behind(self):
        broken = FakePlatform({"a.py": b"1"})
        broken.open_archive = mock.Mock(side_effect=RuntimeError("429"))
        self.assertIsNone(self.fetch(broken))
        self.assertEqual(list(self.tmp_path.iterdir()), [])

    def test_clears_what_a_killed_worker_left_and_nothing_else(self):
        for name, hours in (("repository-old", 7), ("repository-running", 1), ("commit-old", 7)):
            (self.tmp_path / name).mkdir()
            then = time.time() - hours * 3600
            os.utime(self.tmp_path / name, (then, then))
        self.fetch(FakePlatform({"a.py": b"1"})).remove()
        self.assertEqual(sorted(p.name for p in self.tmp_path.iterdir()), ["commit-old", "repository-running"])

    def test_evidence_reads_what_was_kept_and_asks_the_platform_for_the_rest(self):
        commit = self.fetch(FakePlatform({"a.py": b"1", "logo": b"\xff\xfe", "b.py": b"2"}, archived={"b.py": None}))
        platform = mock.Mock()
        platform.read.return_value = "from the platform"
        source = DownloadedSource(commit, platform)
        self.assertEqual((source.read("a.py"), source.read("missing")), ("1", None))
        platform.read.assert_not_called()
        self.assertEqual(source.read("b.py"), "from the platform")
        with self.assertRaises(SourceUnreadable):
            source.read("logo")
