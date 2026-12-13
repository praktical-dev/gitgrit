from __future__ import annotations

import fnmatch
import hashlib

from app.domain.evidence.evidence_item import EvidenceItem
from app.domain.evidence.evidence_kind import EvidenceKind
from app.domain.evidence.evidence_limits import LIMITS, EvidenceLimits
from app.domain.evidence.path_scope import PathScope
from app.domain.evidence.quote_text import QuoteText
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
            State.VERIFIED, note=f"None of the {len(files)} files matches {item.path}."
        )

    @staticmethod
    def _found(matches: list[str]) -> str:
        return "Found " + (matches[0] if len(matches) == 1 else f"{len(matches)} matching files") + "."

    def _quote(self, source: Source, item: EvidenceItem) -> Verification:
        text = source.read(item.path)
        if text is None:
            return Verification(State.MISMATCH, note=f"{item.path} does not exist at this commit.")
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        quote = QuoteText.of(item.quote)
        total = QuoteText.line_count(text)
        if item.start_line is not None:
            if item.end_line > total:
                found = quote.locate(text)
                return self._elsewhere(item, text, digest, found, f"{item.path} has only {total} lines.")
            at_lines = QuoteText.lines_of(text, item.start_line, item.end_line)
            if quote.found_in(QuoteText.of(at_lines)):
                return Verification(
                    State.VERIFIED,
                    note=f"{item.path} {item.lines_label} holds the quoted text.",
                    observed=at_lines[: self._limits.max_quote_chars],
                    observed_start_line=item.start_line,
                    observed_end_line=item.end_line,
                    content_sha256=digest,
                )
            return self._elsewhere(
                item, text, digest, quote.locate(text), f"{item.path} {item.lines_label} says something else.",
                at=(item.start_line, item.end_line),
            )
        found = quote.locate(text)
        if found is None:
            return Verification(
                State.MISMATCH, note=f"The quoted text is not in {item.path}.", content_sha256=digest
            )
        return Verification(
            State.VERIFIED,
            note=f"Found the quoted text in {item.path} at L{found[0]}" + (f"-L{found[1]}." if found[1] != found[0] else "."),
            observed=QuoteText.lines_of(text, *found)[: self._limits.max_quote_chars],
            observed_start_line=found[0],
            observed_end_line=found[1],
            content_sha256=digest,
        )

    def _elsewhere(self, item, text, digest, found, problem, at=None) -> Verification:
        """A quote not at its lines: a mismatch, showing what is really at
        those lines and where (if anywhere) the quoted text is."""
        if found is not None:
            where = f"L{found[0]}" + (f"-L{found[1]}" if found[1] != found[0] else "")
            note = f"{problem} The quoted text is at {where}."
        else:
            note = f"{problem} The quoted text is nowhere in the file."
        lines = at or found
        return Verification(
            State.MISMATCH,
            note=note,
            observed=QuoteText.lines_of(text, *lines)[: self._limits.max_quote_chars] if lines else "",
            observed_start_line=lines[0] if lines else None,
            observed_end_line=lines[1] if lines else None,
            content_sha256=digest,
        )
