from __future__ import annotations

import re

_UNITS = {"": 1 / (1024 * 1024), "b": 1 / (1024 * 1024), "k": 1 / 1024, "m": 1, "g": 1024}


class MemorySize:
    """A Docker-style memory size ("128m", "1g", "512M") in whole megabytes."""

    @staticmethod
    def megabytes(text: str | int) -> int:
        if isinstance(text, int):
            return text
        match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([bkmg]?)b?\s*", str(text).lower())
        if not match:
            raise ValueError(f"not a memory size: {text!r}")
        return max(1, round(float(match.group(1)) * _UNITS[match.group(2)]))
