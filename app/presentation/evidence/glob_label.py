from __future__ import annotations

import re

# One letter in both cases, as a standard writes a case-blind glob: [Ll].
_EITHER_CASE = re.compile(r"\[([A-Za-z])([A-Za-z])\]")


class GlobLabel:
    """A path or glob as a person reads it: ``[Ll][Ii][Cc]*`` is
    ``LIC*``, any case."""

    @staticmethod
    def readable(text: str) -> str:
        """``text`` with each [Ll] written as its capital."""
        return _EITHER_CASE.sub(
            lambda m: m[1].upper() if m[1].lower() == m[2].lower() else m[0], text
        )

    @classmethod
    def of(cls, text: str) -> str:
        """The readable form, saying so when the case does not matter."""
        readable = cls.readable(text)
        return readable if readable == text else f"{readable} (any case)"
