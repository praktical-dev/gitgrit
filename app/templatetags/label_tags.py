"""A standard's label as every screen shows it: its picture, then its name.
``label`` is a workspace's own (``StandardLabel``) or a library label's name."""
from django import template

from app.application.marketplace_library import label_catalogue

register = template.Library()


def _shown(label) -> dict:
    name = getattr(label, "name", label)
    return {"name": name, "picture": label_catalogue().picture_path(name, getattr(label, "picture", ""))}


@register.inclusion_tag("partials/label_chip.html")
def label_chip(label, filters=False):
    """With ``filters``, a button that filters the table it is in by the label."""
    return {**_shown(label), "filters": filters}


@register.inclusion_tag("partials/label_picture.html")
def label_picture(label):
    """Its picture alone, where the name is shown another way; or nothing."""
    return _shown(label)
