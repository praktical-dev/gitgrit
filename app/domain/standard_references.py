"""Where to read more about a standard: web addresses, one per line."""
from __future__ import annotations

from urllib.parse import urlsplit


class InvalidReference(ValueError):
    def __init__(self, line: str):
        super().__init__(f"“{line}” isn't a web address. Start it with https://")


def parse(text: str) -> list[str]:
    """The addresses in ``text``, each once, in order. They become links, so
    only http and https are let in."""
    references = []
    for line in (line.strip() for line in text.splitlines()):
        if not line or line in references:
            continue
        try:
            parts = urlsplit(line)
        except ValueError:
            raise InvalidReference(line) from None
        if parts.scheme not in ("http", "https") or not parts.netloc:
            raise InvalidReference(line)
        references.append(line)
    return references
