from __future__ import annotations

import posixpath
from dataclasses import dataclass

from app.domain.evidence.evidence_kind import EvidenceKind
from app.domain.evidence.evidence_limits import LIMITS, EvidenceLimits
from app.domain.evidence.invalid_evidence import InvalidEvidence
from app.domain.evidence.path_scope import PathScope
from app.domain.evidence.supports import Supports


@dataclass(frozen=True)
class EvidenceItem:
    """One claim about the files a run read (rule 1), as the standard made
    it. ``path`` is a file path, or a glob (``README*``) for a present or
    absent file. A quote names the lines it was read at; without them the
    verifier finds them."""

    kind: EvidenceKind
    supports: Supports
    path: str
    claim: str = ""
    quote: str = ""
    start_line: int | None = None
    end_line: int | None = None
    scope: PathScope = PathScope.PROJECT

    @property
    def is_glob(self) -> bool:
        return any(c in self.path for c in "*?[")

    @property
    def lines_label(self) -> str:
        """``L12`` or ``L12-L14``; empty without lines."""
        if self.start_line is None:
            return ""
        if self.end_line in (None, self.start_line):
            return f"L{self.start_line}"
        return f"L{self.start_line}-L{self.end_line}"

    @classmethod
    def from_dict(cls, raw, limits: EvidenceLimits = LIMITS) -> EvidenceItem:
        """Read an item the sandbox sent back. Untrusted: anything malformed
        raises ``InvalidEvidence``; overlong text is cut to the limits."""
        if not isinstance(raw, dict):
            raise InvalidEvidence("An evidence item must be an object.")
        try:
            kind = EvidenceKind(str(raw.get("kind") or EvidenceKind.QUOTE))
        except ValueError:
            raise InvalidEvidence(f"Unknown evidence kind {raw.get('kind')!r}.") from None
        try:
            supports = Supports(str(raw.get("supports") or "").lower())
        except ValueError:
            raise InvalidEvidence("Evidence must support 'pass' or 'fail'.") from None
        try:
            scope = PathScope(str(raw.get("scope") or PathScope.PROJECT))
        except ValueError:
            raise InvalidEvidence(f"Unknown path scope {raw.get('scope')!r}.") from None
        path = cls._path(raw.get("path"), limits)
        quote = str(raw.get("quote") or "")[: limits.max_quote_chars]
        start, end = cls._lines(raw.get("start_line"), raw.get("end_line"), limits)
        if kind is EvidenceKind.QUOTE and not quote.strip():
            raise InvalidEvidence(f"A quote from {path} needs the quoted text.")
        if kind is EvidenceKind.QUOTE and any(c in path for c in "*?["):
            raise InvalidEvidence("A quote names one file, not a pattern.")
        return cls(
            kind=kind,
            supports=supports,
            path=path,
            claim=str(raw.get("claim") or "").strip()[: limits.max_claim_chars],
            quote=quote if kind is EvidenceKind.QUOTE else "",
            start_line=start if kind is EvidenceKind.QUOTE else None,
            end_line=end if kind is EvidenceKind.QUOTE else None,
            scope=scope,
        )

    @staticmethod
    def _path(raw, limits: EvidenceLimits) -> str:
        text = str(raw or "").strip().replace("\\", "/")
        parts = [p for p in text.split("/") if p not in ("", ".")]
        if not parts:
            raise InvalidEvidence("Evidence needs a path.")
        if ".." in parts:
            raise InvalidEvidence("An evidence path cannot leave the project ('..').")
        path = posixpath.join(*parts)
        if len(path) > limits.max_path_chars:
            raise InvalidEvidence(f"An evidence path is at most {limits.max_path_chars} characters.")
        return path

    @staticmethod
    def _lines(start, end, limits: EvidenceLimits) -> tuple[int | None, int | None]:
        def number(value):
            if value in (None, ""):
                return None
            try:
                n = int(value)
            except (TypeError, ValueError):
                raise InvalidEvidence(f"A line number must be a number, not {value!r}.") from None
            if n < 1:
                raise InvalidEvidence("Line numbers count from 1.")
            return n

        start, end = number(start), number(end)
        if start is None:
            return None, None
        end = start if end is None else end
        if end < start:
            raise InvalidEvidence("A quote's end line comes before its start line.")
        if end - start + 1 > limits.max_span_lines:
            raise InvalidEvidence(f"A quote spans at most {limits.max_span_lines} lines.")
        return start, end

    def to_dict(self) -> dict:
        return {
            "kind": self.kind.value,
            "supports": self.supports.value,
            "path": self.path,
            "claim": self.claim,
            "quote": self.quote,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "scope": self.scope.value,
        }
