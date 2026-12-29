"""Import the researched Atlas tour-package catalogue as DRAFT packages.

The content lives in ``content/catalogue/*.json``. The command is idempotent:
it never updates or deletes an existing package, destination or country, and it
never publishes anything. Prices, cost sheets, departures and hotel contracts
are deliberately left unset so the owner can review and confirm them before
publication (ON REQUEST until then).
"""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.destinations.models import Country, Destination
from apps.packages.models import (
    Package,
    PackageCategory,
    PackageDay,
    PackageStatus,
    PackageType,
    PackageVersion,
    VersionStatus,
)

DEFAULT_DIR = Path(settings.BASE_DIR) / "content" / "catalogue"

REQUIRED_PACKAGE_FIELDS = (
    "slug", "code", "name", "category", "summary", "description", "highlights",
    "inclusions", "exclusions", "best_season", "traveller_types",
    "accommodation", "important_information", "days", "meta_title",
    "meta_description", "hero_image_alt", "image_query", "sources",
)
REQUIRED_DESTINATION_FIELDS = (
    "slug", "name", "short_description", "description", "best_season",
    "hero_image_alt", "image_query",
)


def load_country_files(directory: Path) -> list[dict]:
    metadata_files = {"images_manifest.json", "wiki_titles.json"}
    files = sorted(
        path for path in directory.glob("*.json")
        if path.name not in metadata_files
    )
    if not files:
        raise CommandError(f"No catalogue JSON files found in {directory}.")
    return [(path.name, json.loads(path.read_text(encoding="utf-8"))) for path in files]


def compose_terms(spec: dict) -> str:
    parts = [f"Best travel season: {spec['best_season']}"]
    parts.append("Suitable travellers: " + ", ".join(spec["traveller_types"]))
    parts.append(f"Accommodation: {spec['accommodation']}")
    for line in spec["important_information"]:
        parts.append(f"Important travel information: {line}")
    parts.append(
        "Prices, availability and all listed services are confirmed by an Atlas "
        "travel designer before booking (ON REQUEST until dated cost sheets are "
        "approved). Entry rules, visa requirements, opening hours and seasonal "
        "conditions can change; verify them with official sources before travel."
    )
    return "\n\n".join(parts)


class Command(BaseCommand):
    help = "Create DRAFT tour packages from content/catalogue/*.json (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--dir", default=str(DEFAULT_DIR),
                            help="Directory containing country JSON files.")
        parser.add_argument("--validate-only", action="store_true",
                            help="Validate content files without touching the database.")
        parser.add_argument("--dry-run", action="store_true",
                            help="Report what would be created without writing.")

    def handle(self, *args, **options):
        directory = Path(options["dir"])
        if not directory.is_dir():
            raise CommandError(f"Directory not found: {directory}")
        files = load_country_files(directory)
        validated = [(name, self._validate(name, data)) for name, data in files]

        counts = {"countries": 0, "destinations": 0, "packages": 0, "skipped": 0}
        for name, data in validated:
            if options["validate_only"]:
                continue
            try:
                with transaction.atomic():
                    self._import_country(data, counts, dry_run=options["dry_run"])
            except Exception as exc:  # noqa: BLE001
                raise CommandError(f"{name}: {exc}") from exc

        if options["validate_only"]:
            self.stdout.write(self.style.SUCCESS(
                f"Validated {len(validated)} country files, "
                f"{sum(len(d['packages']) for _, d in validated)} packages."
            ))
            return
        verb = "Would create" if options["dry_run"] else "Created"
        self.stdout.write(self.style.SUCCESS(
            f"{verb}: {counts['countries']} countries, {counts['destinations']} "
            f"destinations, {counts['packages']} draft packages. "
            f"Skipped existing packages: {counts['skipped']}."
        ))

    # -- validation ------------------------------------------------------
    def _validate(self, name: str, data: dict) -> dict:
        required_top = {"country", "destinations", "packages"}
        missing = required_top - set(data)
        if missing:
            raise CommandError(f"{name}: missing keys {sorted(missing)}")
        country = data["country"]
        for key in ("iso2", "iso3", "name", "currency_code"):
            if not country.get(key):
                raise CommandError(f"{name}: country missing {key}")
        dest_slugs: set[str] = set()
        for dest in data["destinations"]:
            for key in REQUIRED_DESTINATION_FIELDS:
                if not dest.get(key):
                    raise CommandError(f"{name}: destination missing {key}: {dest.get('slug')}")
            if dest["slug"] in dest_slugs:
                raise CommandError(f"{name}: duplicate destination slug {dest['slug']}")
            dest_slugs.add(dest["slug"])
        package_slugs: set[str] = set()
        package_codes: set[str] = set()
        for pkg in data["packages"]:
            label = pkg.get("slug", "?")
            for key in REQUIRED_PACKAGE_FIELDS:
                if not pkg.get(key):
                    raise CommandError(f"{name}: package {label} missing {key}")
            if pkg["slug"] in package_slugs:
                raise CommandError(f"{name}: duplicate package slug {label}")
            if pkg["code"] in package_codes:
                raise CommandError(f"{name}: duplicate package code {pkg['code']}")
            package_slugs.add(pkg["slug"])
            package_codes.add(pkg["code"])
            if len(pkg["summary"]) > 280:
                raise CommandError(f"{name}: {label} summary too long")
            if len(pkg["meta_title"]) > 160:
                raise CommandError(f"{name}: {label} meta_title too long")
            if len(pkg["meta_description"]) > 320:
                raise CommandError(f"{name}: {label} meta_description too long")
            for linked in pkg["destinations"]:
                if linked not in dest_slugs:
                    raise CommandError(
                        f"{name}: {label} links unknown destination {linked}"
                    )
            expected = list(range(1, len(pkg["days"]) + 1))
            if len(pkg["days"]) < 1:
                raise CommandError(f"{name}: {label} has no days")
            for index, day in enumerate(pkg["days"], start=1):
                if not day.get("title") or not day.get("description"):
                    raise CommandError(f"{name}: {label} day {index} incomplete")
            if expected != list(range(1, len(pkg["days"]) + 1)):
                raise CommandError(f"{name}: {label} day numbering invalid")
        if len(data["packages"]) != 4:
            raise CommandError(
                f"{name}: expected 4 packages, found {len(data['packages'])}"
            )
        return data

    # -- import ----------------------------------------------------------
    def _import_country(self, data: dict, counts: dict, *, dry_run: bool) -> None:
        country_spec = data["country"]
        country = Country.objects.filter(iso2=country_spec["iso2"]).first()
        if country is None:
            counts["countries"] += 1
            if not dry_run:
                country = Country.objects.create(
                    iso2=country_spec["iso2"], iso3=country_spec.get("iso3", ""),
                    name=country_spec["name"], name_bn=country_spec.get("name_bn", ""),
                    slug=country_spec.get("slug", ""), dial_code=country_spec.get("dial_code", ""),
                    currency_code=country_spec["currency_code"],
                    is_popular=bool(country_spec.get("is_popular", True)),
                    sort_order=country_spec.get("sort_order", 100),
                )
        elif country.iso3 and country_spec.get("iso3") and country.iso3 != country_spec["iso3"]:
            raise CommandError(
                f"Country {country_spec['iso2']} exists with a different ISO3 code."
            )

        destinations: dict[str, Destination] = {}
        for dest_spec in data["destinations"]:
            existing = Destination.objects.filter(slug=dest_spec["slug"]).first()
            if existing is not None:
                if existing.country_id != country.pk and country.pk:
                    raise CommandError(
                        f"Destination {dest_spec['slug']} belongs to another country."
                    )
                destinations[dest_spec["slug"]] = existing
                continue
            counts["destinations"] += 1
            if dry_run:
                continue
            image_name = f"destinations/{dest_spec['slug']}.jpg"
            has_image = (Path(settings.MEDIA_ROOT) / image_name).is_file()
            destinations[dest_spec["slug"]] = Destination.objects.create(
                name=dest_spec["name"], name_bn=dest_spec.get("name_bn", ""),
                slug=dest_spec["slug"], country=country, is_domestic=False,
                short_description=dest_spec["short_description"],
                description=dest_spec["description"],
                best_season=dest_spec["best_season"],
                average_temp_c=dest_spec.get("average_temp_c"),
                hero_image=image_name if has_image else "",
                hero_image_alt=dest_spec["hero_image_alt"],
                is_active=True, is_featured=False, sort_order=100,
                meta_title=dest_spec.get("meta_title", ""),
                meta_description=dest_spec.get("meta_description", ""),
            )

        for index, spec in enumerate(data["packages"]):
            if Package.objects.filter(slug=spec["slug"]).exists():
                counts["skipped"] += 1
                continue
            if Package.objects.filter(code=spec["code"]).exists():
                raise CommandError(
                    f"Package code {spec['code']} already belongs to another package."
                )
            counts["packages"] += 1
            if dry_run:
                continue
            if country is None:  # dry-run guards never reach here
                raise CommandError("Country was not created in dry-run mode.")
            category = PackageCategory.objects.filter(name=spec["category"]).first()
            if category is None:
                category = PackageCategory.objects.create(name=spec["category"])
            image_name = f"packages/{spec['slug']}.jpg"
            has_image = (Path(settings.MEDIA_ROOT) / image_name).is_file()
            package = Package.objects.create(
                name=spec["name"], name_bn=spec.get("name_bn", ""),
                slug=spec["slug"], code=spec["code"], category=category,
                package_type=PackageType.INTERNATIONAL,
                summary=spec["summary"], description=spec["description"],
                highlights=spec["highlights"], inclusions=spec["inclusions"],
                exclusions=spec["exclusions"], terms=compose_terms(spec),
                cancellation_policy=spec.get("cancellation_policy", []),
                hero_image=image_name if has_image else "",
                hero_image_alt=spec["hero_image_alt"],
                status=PackageStatus.DRAFT, is_featured=False, is_sample=True,
                sort_order=100 + index,
                meta_title=spec["meta_title"],
                meta_description=spec["meta_description"],
            )
            package.destinations.set(
                [destinations[slug] for slug in spec["destinations"]]
            )
            version = PackageVersion.objects.create(
                package=package, version_number=1, status=VersionStatus.DRAFT,
                change_summary="Initial researched draft for owner review",
                party_adults=spec.get("party_adults", 2),
                party_children=spec.get("party_children", 0),
                party_rooms=spec.get("party_rooms", 1),
                duration_days=len(spec["days"]),
                seat_capacity=spec.get("seat_capacity", 12),
            )
            for day_number, day in enumerate(spec["days"], start=1):
                PackageDay.objects.create(
                    version=version, day_number=day_number, title=day["title"],
                    description=day["description"],
                    meals_included=day.get("meals", []),
                    overnight_at=day.get("overnight_at", ""),
                    notes=day.get("notes", ""),
                )
