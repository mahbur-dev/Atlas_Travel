"""Mark the imported catalogue packages as customer-facing sample packages.

The catalogue content in ``content/catalogue/*.json`` is the source of truth for
which packages are sample/demo content. This command only sets ``is_sample`` on
matching package rows; it never changes status, pricing, versions or any other
field, and it never publishes anything.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.packages.models import Package


DEFAULT_DIR = Path(settings.BASE_DIR) / "content" / "catalogue"


class Command(BaseCommand):
    help = "Mark imported catalogue packages as sample (customer-facing, enquiry-only)."

    def add_arguments(self, parser):
        parser.add_argument("--dir", default=str(DEFAULT_DIR))
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        directory = Path(options["dir"])
        if not directory.is_dir():
            raise CommandError(f"Directory not found: {directory}")

        slugs: set[str] = set()
        for path in sorted(directory.glob("*.json")):
            if path.name in {"images_manifest.json", "wiki_titles.json"}:
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            for spec in data.get("packages", []):
                if spec.get("slug"):
                    slugs.add(spec["slug"])

        if not slugs:
            raise CommandError("No catalogue package slugs found.")

        queryset = Package.objects.filter(slug__in=slugs)
        found = queryset.count()
        missing = len(slugs) - found

        if options["dry_run"]:
            self.stdout.write(
                f"Would mark {found} package(s) as sample "
                f"({missing} catalogue slugs not present in the database)."
            )
            return

        with transaction.atomic():
            updated = queryset.update(is_sample=True)

        self.stdout.write(self.style.SUCCESS(
            f"Marked {updated} package(s) as sample "
            f"({missing} catalogue slugs not present in the database)."
        ))
