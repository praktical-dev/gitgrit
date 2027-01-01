"""Filters for the runtime dashboards."""

from django import template

from app.presentation.runtimes.durations import seconds_text
from app.presentation.runtimes.sizes import megabytes_text

register = template.Library()


@register.filter
def secs(value):
    """Seconds as text; "not recorded" for None."""
    return seconds_text(value)


@register.filter
def mb(value):
    return megabytes_text(value)


@register.filter
def pct(value):
    return "not recorded" if value is None else f"{round(value)}%"


@register.filter
def share(value):
    return "—" if value is None else f"{round(100 * value)}%"


@register.filter
def ai_word(value):
    return {True: "AI", False: "Not AI"}.get(value, "not recorded")
