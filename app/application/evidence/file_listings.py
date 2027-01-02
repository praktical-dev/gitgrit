from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from app.domain.evidence import FileList
from app.domain.models import FileListing


class FileListings:
    """The file lists kept for "absent" evidence: each distinct list once per
    workspace, for as long as evidence or a saved report cites it."""

    @staticmethod
    def keep(tenant_id, files: FileList) -> FileListing:
        listing, _ = FileListing.objects.get_or_create(
            tenant_id=tenant_id,
            sha256=files.sha256,
            defaults={"total": files.total, "paths": "\n".join(files.paths)},
        )
        return listing

    @staticmethod
    def drop_unused() -> int:
        """Delete the lists nothing cites any more. A new one is left alone:
        the run that made it may still be saving its evidence."""
        day_ago = timezone.now() - timedelta(days=1)
        unused = FileListing.objects.filter(evidence=None, report_copies=None, created_at__lt=day_ago)
        _, by_model = unused.delete()
        return by_model.get(FileListing._meta.label, 0)
