"""Read-only SEO audit for public Atlas Travel content."""
from __future__ import annotations

from django.core.management.base import BaseCommand

from apps.core.seo_quality import (
    completeness_for, duplicate_groups, slug_issues, normalize,
)
from apps.destinations.models import Destination
from apps.packages.models import Package
from apps.hotels.models import Hotel
from apps.experiences.models import Activity
from apps.cms.models import BlogPost


MODELS = [
    ("Destination", Destination),
    ("Package", Package),
    ("Hotel", Hotel),
    ("Activity", Activity),
    ("BlogPost", BlogPost),
]


class Command(BaseCommand):
    help = "Report bilingual SEO completeness, duplicates and slug issues without changing data."

    def handle(self, *args, **options):
        collected = []
        for label, model in MODELS:
            items = list(model.objects.all())
            public_items = [o for o in items if completeness_for(o)["public"]]
            complete_en = sum(1 for o in public_items if completeness_for(o)["complete_en"])
            complete_bn = sum(1 for o in public_items if completeness_for(o)["complete_bn"])
            with_missing = sum(1 for o in public_items if completeness_for(o)["missing"])
            self.stdout.write(
                f"{label}: total={len(items)} public={len(public_items)} "
                f"complete_en={complete_en} complete_bn={complete_bn} "
                f"with_missing={with_missing}"
            )
            collected.append((label, model, items, public_items))

        # Duplicate metadata (within each model).
        for label, model, items, public_items in collected:
            values = list(model.objects.values_list("meta_title", flat=True))
            dup = duplicate_groups(values)
            self.stdout.write(f"{label} duplicate meta_title: {len(dup)} groups")

        # Slug issues.
        for label, model, items, public_items in collected:
            issues = 0
            seen = set()
            for slug in model.objects.values_list("slug", flat=True):
                if slug in seen:
                    issues += 1
                seen.add(slug)
                if slug_issues(slug):
                    issues += 1
            self.stdout.write(f"{label} slug issues: {issues}")

        blocking = []
        warnings = []
        informational = []

        # BLOCKING: public records with invalid, empty, reserved or duplicate slugs.
        for label, model, items, public_items in collected:
            seen = set()
            for obj in sorted(public_items, key=lambda o: o.pk):
                issues = list(slug_issues(obj.slug))
                if obj.slug in seen:
                    issues.append("duplicate")
                seen.add(obj.slug)
                if issues:
                    blocking.append(
                        f"{label} #{obj.pk} slug '{obj.slug}': {', '.join(issues)}"
                    )

        # WARNING: public records with missing SEO fields.
        for label, model, items, public_items in collected:
            for obj in sorted(public_items, key=lambda o: o.pk):
                missing = completeness_for(obj)["missing"]
                if missing:
                    warnings.append(
                        f"{label} #{obj.pk}: missing {', '.join(missing)}"
                    )

        # WARNING: duplicate metadata among public records.
        for label, model, items, public_items in collected:
            groups = duplicate_groups([o.meta_title for o in public_items])
            for group in groups:
                warnings.append(
                    f"{label}: duplicate meta_title group ({len(group)} public records): "
                    f"{normalize(group[0])}"
                )

        # INFORMATIONAL: non-public records are excluded from public SEO checks.
        for label, model, items, public_items in collected:
            non_public = len(items) - len(public_items)
            if non_public:
                informational.append(
                    f"{label}: {non_public} non-public record(s) excluded from public SEO requirements"
                )

        self.stdout.write("\nBLOCKING:")
        if blocking:
            for entry in blocking:
                self.stdout.write(f"- {entry}")
        else:
            self.stdout.write("- None")

        self.stdout.write("\nWARNING:")
        if warnings:
            for entry in warnings:
                self.stdout.write(f"- {entry}")
        else:
            self.stdout.write("- None")

        self.stdout.write("\nINFORMATIONAL:")
        if informational:
            for entry in informational:
                self.stdout.write(f"- {entry}")
        else:
            self.stdout.write("- None")
