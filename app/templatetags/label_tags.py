"""A standard's label as every screen shows it: its picture, then its name.
``label`` is a workspace's own (``StandardLabel``) or a library label's name."""
from django import template

from app.presentation.label_picture_url import label_picture_url

register = template.Library()


def _shown(label) -> dict:
    return {"name": getattr(label, "name", label), "picture": label_picture_url(label)}


@register.inclusion_tag("partials/label_chip.html")
def label_chip(label, filters=False):
    """With ``filters``, a button that filters the table it is in by the label."""
    return {**_shown(label), "filters": filters}


@register.inclusion_tag("partials/label_picture.html")
def label_picture(label):
    """Its picture alone, where the name is shown another way; or nothing."""
    return _shown(label)
