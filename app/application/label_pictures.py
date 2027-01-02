from __future__ import annotations

import hashlib

from app.application.errors import NotFoundError
from app.application.marketplace_library import label_catalogue
from app.domain.label_pictures import check_file_size
from app.domain.models import LabelPicture, StandardLabel
from app.infrastructure import upload_storage
from app.infrastructure.label_picture_file import LabelPictureFile


class LabelPictures:
    """The pictures a workspace gives its labels: the library's, and those it
    uploads, which any of its labels can wear and no other workspace sees."""

    def __init__(self, tenant) -> None:
        self.tenant = tenant

    def labels(self):
        return StandardLabel.objects.filter(tenant=self.tenant).order_by("name")

    def uploaded(self):
        return LabelPicture.objects.filter(tenant=self.tenant)

    def choose(self, pk, picture: str) -> StandardLabel:
        """``picture`` names a label of the library that has one; blank goes
        back to the label's own."""
        label = self._label(pk)
        if picture and picture not in {pictured.name for pictured in label_catalogue().pictured}:
            raise ValueError("No such picture.")
        return self._wear(label, picture=picture)

    def choose_uploaded(self, pk, picture_pk) -> StandardLabel:
        return self._wear(self._label(pk), uploaded=self._uploaded(picture_pk))

    def upload(self, pk, file, user) -> StandardLabel:
        """Keep a small copy of ``file`` and put it on the label. The same
        picture uploaded again is the one the workspace has."""
        label = self._label(pk)
        check_file_size(file.size)
        content = LabelPictureFile.small_copy(file.read())
        sha = hashlib.sha256(content).hexdigest()
        upload_storage.save_file(upload_storage.label_picture_key(self.tenant.pk, sha), content)
        picture, _ = LabelPicture.objects.get_or_create(tenant=self.tenant, sha=sha, defaults={"uploaded_by": user})
        return self._wear(label, uploaded=picture)

    def content(self, picture_pk) -> bytes:
        return upload_storage.read_file(self._uploaded(picture_pk).file_key)

    def remove(self, picture_pk) -> None:
        """Labels that wore it go back to their own; its file goes with it."""
        self._uploaded(picture_pk).delete()

    @staticmethod
    def _wear(label: StandardLabel, picture: str = "", uploaded: LabelPicture | None = None) -> StandardLabel:
        label.picture, label.uploaded_picture = picture, uploaded
        label.save(update_fields=["picture", "uploaded_picture"])
        return label

    def _label(self, pk) -> StandardLabel:
        label = self.labels().filter(pk=pk).first()
        if label is None:
            raise NotFoundError("No such label.")
        return label

    def _uploaded(self, pk) -> LabelPicture:
        picture = self.uploaded().filter(pk=pk).first()
        if picture is None:
            raise NotFoundError("No such picture.")
        return picture
