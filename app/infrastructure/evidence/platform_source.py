from __future__ import annotations

import requests

from app.domain.evidence import SourceUnreadable
from app.infrastructure.incomplete_tree import IncompleteTree


class PlatformSource:
    """A repository on GitHub or GitLab at one revision, read through the
    workspace's own connection (``PlatformClient``), never the sandbox's."""

    def __init__(self, client, full_path: str, revision: str = ""):
        self._client = client
        self._full_path = full_path
        self._revision = revision
        self._files: list[str] | None = None

    def files(self) -> list[str]:
        if self._files is None:
            try:
                self._files = list(self._client.get_tree(self._full_path, ref=self._revision, whole=True))
            except (requests.RequestException, IncompleteTree) as exc:
                raise SourceUnreadable(f"Could not list the repository's files: {exc}") from None
        return self._files

    def read(self, path: str) -> str | None:
        try:
            text = self._client.get_file_content(self._full_path, path, ref=self._revision)
        except requests.RequestException as exc:
            raise SourceUnreadable(f"Could not read {path}: {exc}") from None
        if text is None and path in set(self.files()):
            # There, but the platform would not hand it over as text
            # (binary, or too large for its contents API).
            raise SourceUnreadable(f"{path} could not be read as text.")
        return text
