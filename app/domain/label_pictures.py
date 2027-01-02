"""The pictures a workspace uploads for its labels: what is accepted.

- A PNG, JPG or WebP. Not SVG: it is a document that can carry scripts.
- Small enough to handle while the person waits, as a file and once opened.
- Only a small copy is kept, so nothing else in the file (where a photo was
  taken, say) is.
"""
from __future__ import annotations

FORMATS = ("PNG", "JPEG", "WEBP")
MAX_MEGABYTES = 2
MAX_PIXELS = 16_000_000


class PictureRejected(ValueError):
    """Its message is for the person who uploaded."""


def check_file_size(size: int) -> None:
    if size > MAX_MEGABYTES * 1024 * 1024:
        raise PictureRejected(f"That picture is over {MAX_MEGABYTES} MB. Try a smaller one.")


def check_dimensions(width: int, height: int) -> None:
    if width * height > MAX_PIXELS:
        raise PictureRejected("That picture has too many pixels. Try a smaller one.")
