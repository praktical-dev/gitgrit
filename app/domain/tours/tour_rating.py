from __future__ import annotations

LOWEST, HIGHEST = 1, 5


class TourRating:
    """How useful someone found a tour, from 1 (not useful) to 5 (very)."""

    SCALE = tuple(range(LOWEST, HIGHEST + 1))

    @classmethod
    def read(cls, raw: object) -> int | None:
        """The rating in ``raw``, or None when it is not one: a rating is
        never guessed or rounded into the scale."""
        text = str(raw or "")
        return int(text) if text.isascii() and text.isdigit() and int(text) in cls.SCALE else None
