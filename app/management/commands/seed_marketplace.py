from django.core.management.base import BaseCommand
from django.db import transaction

from app.application.marketplace_library import MarketplaceLibrary
from app.domain.models import MarketplaceStandard


class Command(BaseCommand):
    help = "Seed the marketplace's standards from its library (app/fixtures/marketplace)"

    @transaction.atomic
    def handle(self, *args, **options):
        library = MarketplaceLibrary()
        self._seed_standards(library)
        self.stdout.write(self.style.SUCCESS(f"\nDone. {len(library.standards)} standards loaded."))

    def _seed_standards(self, library) -> None:
        """A standard whose content changed gets a new version, which
        workspaces are then offered."""
        existing = {s.slug: s for s in MarketplaceStandard.objects.all()}
        for standard in library.standards:
            stored = existing.get(standard.slug)
            if stored is None:
                MarketplaceStandard.objects.create(
                    slug=standard.slug, version=1, **standard.content
                )
                self.stdout.write(f"  Created: {standard.name} v1")
                continue
            changed = any(getattr(stored, name) != value for name, value in standard.content.items())
            if changed:
                for name, value in standard.content.items():
                    setattr(stored, name, value)
                stored.version += 1
                stored.save()
            self.stdout.write(f"  {'Updated' if changed else 'Unchanged'}: {stored.name} v{stored.version}")
