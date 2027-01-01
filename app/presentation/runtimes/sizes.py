"""Memory as people read it on the runtime dashboards."""

from __future__ import annotations


def megabytes_text(value: float | None) -> str:
    if value is None:
        return "not recorded"
    return f"{value / 1024:.1f} GB" if value >= 1024 else f"{round(value)} MB"
