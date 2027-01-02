from __future__ import annotations

import hashlib
import logging
import shutil
import tarfile
import tempfile
import time
from pathlib import Path

from app.infrastructure.commit_files.downloaded_commit import DownloadedCommit

logger = logging.getLogger(__name__)


class CommitDownload:
    """Downloads commits under ``parent``, a directory the sandbox can mount."""

    PREFIX = "repository-"
    # A file over this is read through the API: few standards read one, and
    # evidence in it can't be verified either way.
    MAX_FILE_BYTES = 2 * 1024 * 1024
    # It stops here and keeps what it has; the rest is read through the API.
    MAX_KEPT_BYTES = 200 * 1024 * 1024
    MAX_READ_BYTES = 1024 * 1024 * 1024
    MAX_SECONDS = 60
    # A worker that was killed could not clean up. No job takes this long.
    LEFT_BEHIND_SECONDS = 6 * 60 * 60

    def __init__(self, parent: str | Path):
        self._parent = Path(parent)

    def fetch(self, client, full_path: str, sha: str) -> DownloadedCommit | None:
        """None when it can't be had: everything is read through the API."""
        self._parent.mkdir(parents=True, exist_ok=True)
        self._remove_left_behind()
        directory = Path(tempfile.mkdtemp(prefix=self.PREFIX, dir=self._parent))
        directory.chmod(0o755)  # the sandbox's user must be able to read it
        commit = DownloadedCommit(directory)
        try:
            ids = client.get_file_ids(full_path, sha)
            if not ids:
                raise ValueError("the platform lists no files")
            commit.write_listing(ids)
            with client.open_archive(full_path, sha) as archive:
                self._keep(archive, ids, commit)
        except Exception:
            logger.warning("Could not download %s at %s", full_path, sha, exc_info=True)
            commit.remove()
            return None
        return commit

    def _keep(self, archive, ids: dict[str, str], commit: DownloadedCommit) -> None:
        deadline = time.monotonic() + self.MAX_SECONDS
        kept = read = 0
        seen: set[str] = set()
        # As it arrives: the archive itself is never on disk or whole in memory.
        with tarfile.open(fileobj=archive, mode="r|gz") as members:
            for member in members:
                read += member.size
                if read > self.MAX_READ_BYTES or kept > self.MAX_KEPT_BYTES or time.monotonic() > deadline:
                    logger.info("Stopped a download early: %s bytes kept of %s read", kept, read)
                    return
                # Everything is in one folder named after the repository.
                path = member.name.partition("/")[2]
                if not member.isfile() or member.size > self.MAX_FILE_BYTES or path not in ids:
                    continue
                # Two names a disk that ignores case can't tell apart.
                if path.casefold() in seen:
                    continue
                seen.add(path.casefold())
                content = members.extractfile(member).read()
                if self._id_of(content, ids[path]) == ids[path]:
                    commit.write(path, content)
                    kept += len(content)

    @staticmethod
    def _id_of(content: bytes, like: str) -> str:
        """Git's id for a file with this content, in the repository's own
        kind (SHA-1, or SHA-256 in newer repositories)."""
        kind = hashlib.sha256 if len(like) == 64 else hashlib.sha1
        return kind(b"blob %d\0" % len(content) + content).hexdigest()

    def _remove_left_behind(self) -> None:
        before = time.time() - self.LEFT_BEHIND_SECONDS
        for directory in self._parent.glob(f"{self.PREFIX}*"):
            try:
                if directory.stat().st_mtime < before:
                    shutil.rmtree(directory, ignore_errors=True)
            except FileNotFoundError:
                continue
