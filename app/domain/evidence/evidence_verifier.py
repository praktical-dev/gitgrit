from __future__ import annotations

import fnmatch
import hashlib

from app.domain.evidence.evidence_item import EvidenceItem
from app.domain.evidence.evidence_kind import EvidenceKind
from app.domain.evidence.evidence_limits import LIMITS, EvidenceLimits
from app.domain.evidence.file_list import FileList
from app.domain.evidence.path_scope import PathScope
from app.domain.evidence.quote_reading import QuoteReading
from app.domain.evidence.source import Source
from app.domain.evidence.source_unreadable import SourceUnreadable
from app.domain.evidence.verification import Verification
from app.domain.evidence.verification_state import VerificationState as State


class EvidenceVerifier:
    """Checks evidence items against the files themselves (rule 3).

    Given the project's files (and, for a project inside a monorepo, the
    repository's) at the commit the run read, it decides each item on what
    the files say, never on what the item says about them."""

    def __init__(self, sources: dict[PathScope, Source], limits: EvidenceLimits = LIMITS):
        self._sources = sources
        self._limits = limits
        self._listing: dict[PathScope, list[str]] = {}
        self._file_lists: dict[PathScope, FileList] = {}

    def verify(self, item: EvidenceItem) -> Verification:
        source = self._sources.get(item.scope)
        if source is None:
            return Verification(State.UNVERIFIABLE, note=f"No {item.scope.value} files to check against.")
        try:
            if item.kind is EvidenceKind.QUOTE:
                return self._quote(source, item)
            return self._presence(item)
        except SourceUnreadable as exc:
            return Verification(State.UNVERIFIABLE, note=str(exc) or "The file could not be read.")

    def _files(self, scope: PathScope) -> list[str]:
        if scope not in self._listing:
            self._listing[scope] = list(self._sources[scope].files())
        return self._listing[scope]

    def _file_list(self, scope: PathScope) -> FileList:
        if scope not in self._file_lists:
            self._file_lists[scope] = FileList.of(self._files(scope), self._limits.max_listed_files)
        return self._file_lists[scope]

    def _presence(self, item: EvidenceItem) -> Verification:
        files = self._files(item.scope)
        if item.is_glob:
            matches = [f for f in files if fnmatch.fnmatchcase(f, item.path)]
        else:
            matches = [f for f in files if f == item.path]
        observed = "\n".join(matches[: self._limits.max_matches])
        if item.kind is EvidenceKind.FILE_PRESENT:
            if matches:
                return Verification(State.VERIFIED, note=self._found(matches), observed=observed)
            return Verification(State.MISMATCH, note=f"No file matches {item.path} at this commit.")
        if matches:
            return Verification(State.MISMATCH, note=self._found(matches), observed=observed)
        return Verification(
            State.VERIFIED,
            note=f"None of the {len(files)} files matches {item.path}.",
            file_list=self._file_list(item.scope),
        )

    @staticmethod
    def _found(matches: list[str]) -> str:
        return "Found " + (matches[0] if len(matches) == 1 else f"{len(matches)} matching files") + "."

    def _quote(self, source: Source, item: EvidenceItem) -> Verification:
        text = source.read(item.path)
        if text is None:
            return Verification(State.MISMATCH, note=f"{item.path} does not exist at this commit.")
        found = QuoteReading(item, text, hashlib.sha256(text.encode("utf-8")).hexdigest(), self._limits)
        if item.span is not None:
            return found.at_span(item.span)
        if item.start_line is not None:
            return found.at_lines()
        return found.anywhere()

