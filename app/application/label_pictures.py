from __future__ import annotations

from app.application.errors import NotFoundError
from app.application.marketplace_library import label_catalogue
from app.domain.models import StandardLabel


class LabelPictures:
    """The pictures a workspace gives its labels, chosen from the library's."""

    def __init__(self, tenant) -> None:
        self.tenant = tenant

    def labels(self):
        return StandardLabel.objects.filter(tenant=self.tenant).order_by("name")

    def choose(self, pk, picture: str) -> StandardLabel:
        """``picture`` names a label of the library that has one; blank goes
        back to the label's own."""
        label = self.labels().filter(pk=pk).first()
        if label is None:
            raise NotFoundError("No such label.")
        if picture and picture not in {pictured.name for pictured in label_catalogue().pictured}:
            raise ValueError("No such picture.")
        label.picture = picture
        label.save(update_fields=["picture"])
        return label
