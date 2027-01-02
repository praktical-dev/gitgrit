import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def inline_code(text):
    """Plain text with what stands between `backticks` shown as code."""
    return mark_safe(re.sub(r"`([^`\n]+)`", r"<code>\1</code>", str(escape(text or ""))))
