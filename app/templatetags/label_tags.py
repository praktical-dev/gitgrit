from django import template

from app.application.marketplace_library import label_catalogue

register = template.Library()


@register.inclusion_tag("partials/standard_picture.html")
def standard_picture(labels, size="small"):
    """The picture that stands for a standard with these ``labels`` (names, or
    a workspace's own labels), ``small`` in a list or ``large`` by a title."""
    return {"label": label_catalogue().picture_for(getattr(label, "name", label) for label in labels), "size": size}
