"""Seconds as people read them on the runtime dashboards."""

from __future__ import annotations


def seconds_text(value: float | None) -> str:
    if value is None:
        return "not recorded"
    if value < 1:
        return f"{round(value * 1000)} ms"
    if value < 60:
        return f"{int(value)} s" if value == int(value) else f"{value:.1f} s"
    if value < 3600:
        minutes, seconds = divmod(round(value), 60)
        return f"{minutes} min {seconds:02d} s"
    hours, rest = divmod(round(value), 3600)
    return f"{hours} h {rest // 60:02d} min"
