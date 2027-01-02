from django.templatetags.static import static
from django.urls import reverse

from app.application.marketplace_library import label_catalogue


def label_picture_url(label) -> str:
    """Where a label's picture is; blank without one. ``label`` is a
    workspace's own (``StandardLabel``) or a library label's name."""
    uploaded = getattr(label, "uploaded_picture_id", None)
    if uploaded:
        return reverse("uploaded_label_picture", args=[uploaded])
    path = label_catalogue().picture_path(getattr(label, "name", label), getattr(label, "picture", ""))
    return static(path) if path else ""
