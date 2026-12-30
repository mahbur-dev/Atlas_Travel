"""Report package publish readiness for every package.

This command is read-only: it never writes, publishes or deletes anything. It
exists so operators can see which packages still need business data (itinerary,
cost sheet, pricing, departures, ...) before they can be published.

Usage::

    python manage.py package_readiness
    python manage.py package_readiness --only-incomplete
    python manage.py package_readiness --format json
"""
from __future__ import annotations

import json
from collections import OrderedDict

from django.core.management.base import BaseCommand

from apps.packages.models import Package
from apps.packages.readiness import version_readiness


class Command(BaseCommand):
    help = "Report publish readiness for every package (read-only)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--only-incomplete", action="store_true",
            help="Show only packages that are not ready to publish.",
        )
        parser.add_argument(
            "--format", choices=("text", "json"), default="text",
            help="Output format.",
        )

    def handle(self, *args, **options):
        rows = []
        for package in Package.objects.order_by("code", "name").prefetch_related(
            "versions", "versions__days", "versions__cost_sheet",
            "versions__cost_sheet__pricing", "versions__departures",
            "versions__hotel_components",
        ):
            versions = list(package.versions.order_by("-version_number"))
            if not versions:
                rows.append({
                    "package": package.code or str(package.pk),
                    "name": package.name,
                    "version": None,
                    "ready": False,
                    "problems": ["The package has no versions."],
                    "is_sample": package.is_sample,
                    "status": package.status,
                })
                continue
            version = versions[0]
            result = version_readiness(version)
            rows.append({
                "package": package.code or str(package.pk),
                "name": package.name,
                "version": version.version_number,
                "ready": result["ready"],
                "problems": result["problems"],
                "is_sample": package.is_sample,
                "status": package.status,
            })

        if options["only_incomplete"]:
            rows = [row for row in rows if not row["ready"]]

        if options["format"] == "json":
            self.stdout.write(json.dumps(rows, indent=2, default=str))
            return

        ready_count = sum(1 for row in rows if row["ready"])
        total = len(rows)
        self.stdout.write(f"Package readiness report: {ready_count}/{total} ready")
        self.stdout.write("-" * 80)
        for row in rows:
            state = "READY" if row["ready"] else "INCOMPLETE"
            self.stdout.write(
                f"{row['package']:<12} {state:<11} v{row['version']}  "
                f"{row['name'][:40]}"
            )
            for problem in row["problems"]:
                self.stdout.write(f"    - {problem}")
        self.stdout.write("-" * 80)
        self.stdout.write(
            f"Ready: {ready_count}  Incomplete: {total - ready_count}"
        )
