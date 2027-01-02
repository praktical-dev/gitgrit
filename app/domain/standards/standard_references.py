from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit

from app.domain.standards.invalid_standard import InvalidStandard


class InvalidReference(InvalidStandard):
    def __init__(self, line: str):
        super().__init__(f"“{line}” isn't a web address. Start it with https://")


@dataclass(frozen=True)
class StandardReferences:
    """Where to read more about a standard: web addresses."""

    addresses: tuple[str, ...] = ()

    @classmethod
    def parse(cls, text: str) -> StandardReferences:
        """The addresses in ``text``, one per line."""
        return cls.of(text.splitlines())

    @classmethod
    def of(cls, lines) -> StandardReferences:
        """Each address once, in order. They become links, so only http and
        https are let in."""
        addresses = []
        for line in (line.strip() for line in lines):
            if not line or line in addresses:
                continue
            try:
                parts = urlsplit(line)
            except ValueError:
                raise InvalidReference(line) from None
            if parts.scheme not in ("http", "https") or not parts.netloc:
                raise InvalidReference(line)
            addresses.append(line)
        return cls(tuple(addresses))

    def to_list(self) -> list[str]:
        return list(self.addresses)
