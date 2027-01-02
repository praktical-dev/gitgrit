"""Where uploaded files live, artifact projects' archives and labels'
pictures: Django's ``uploads`` storage (``settings.STORAGES``), keyed by
workspace, then by what the file is for and the hash of its content."""
from __future__ import annotations

import logging

from django.core.files.base import ContentFile
from django.core.files.storage import storages

logger = logging.getLogger(__name__)


def _storage():
    return storages["uploads"]


def archive_key(tenant_id, project_id, sha: str) -> str:
    return f"{tenant_id}/{project_id}/{sha}"


def label_picture_key(tenant_id, sha: str) -> str:
    return f"{tenant_id}/label-pictures/{sha}"


def save_file(key: str, data: bytes) -> None:
    """Store ``data`` under ``key``. The hash in a key names its content, so
    a file already stored under it is left as is."""
    storage = _storage()
    if not storage.exists(key):
        saved = storage.save(key, ContentFile(data))
        if saved != key:  # lost a race to an identical upload: keep one copy
            storage.delete(saved)


def read_file(key: str) -> bytes:
    with _storage().open(key, "rb") as f:
        return f.read()


def delete_file(key: str) -> None:
    """Remove the file under ``key``. A failure is logged, not raised: what it
    belonged to is already gone, so nothing would retry it."""
    try:
        _storage().delete(key)
    except Exception:
        logger.exception("Could not delete uploaded file %s", key)
