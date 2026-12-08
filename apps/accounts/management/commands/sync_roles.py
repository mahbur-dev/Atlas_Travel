"""Create/refresh role groups and their permissions from the RBAC registry.

The registry in ``apps.core.roles`` is the single source of truth, so running
this command is the only supported way to change who can do what.

    python manage.py sync_roles           # apply
    python manage.py sync_roles --check   # exit 1 if the database has drifted
    python manage.py sync_roles --report  # print the matrix as Markdown
"""
from __future__ import annotations

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core.roles import (
    CUSTOMER_ROLES,
    ROLE_APP_ACCESS,
    ROLE_CUSTOM_PERMISSIONS,
    STAFF_ROLES,
)

LEVELS = {
    "F": ("view", "add", "change", "delete"),
    "W": ("view", "add", "change"),
    "R": ("view",),
}


class Command(BaseCommand):
    help = "Synchronise role groups and permissions with apps.core.roles."

    def add_arguments(self, parser):
        parser.add_argument("--check", action="store_true",
                            help="Report drift and exit non-zero without changing anything.")
        parser.add_argument("--report", action="store_true",
                            help="Print the RBAC matrix as Markdown.")

    def handle(self, *args, **options):
        if options["report"]:
            self.stdout.write(self._report())
            return

        desired = self._desired_permissions()
        drift = self._drift(desired)
        if options["check"]:
            for group_name, missing, extra in drift:
                if missing:
                    self.stdout.write(f"{group_name}: missing {len(missing)} permissions")
                if extra:
                    self.stdout.write(f"{group_name}: extra {len(extra)} permissions")
            if drift:
                raise CommandError(f"{len(drift)} group(s) drifted from the registry.")
            self.stdout.write(self.style.SUCCESS("Roles are in sync with the registry."))
            return

        with transaction.atomic():
            for role_code, role_label in {**STAFF_ROLES, **CUSTOMER_ROLES}.items():
                group, _ = Group.objects.get_or_create(name=role_code)
                group.permissions.set(sorted(desired[role_code], key=lambda p: p.pk))
                self.stdout.write(
                    f"{role_code:<20} {role_label:<20} {group.permissions.count():>3} permissions"
                )
        self.stdout.write(self.style.SUCCESS("Role groups synchronised."))

    # -- helpers -----------------------------------------------------------
    def _desired_permissions(self) -> dict[str, set[Permission]]:
        by_codename = {
            (p.content_type.app_label, p.codename): p
            for p in Permission.objects.select_related("content_type")
        }
        desired: dict[str, set[Permission]] = {}

        for role_code in STAFF_ROLES:
            perms: set[Permission] = set()
            for app_label, level in ROLE_APP_ACCESS.get(role_code, {}).items():
                for action in LEVELS[level]:
                    for (ct_app, codename), perm in by_codename.items():
                        if ct_app != app_label:
                            continue
                        if codename.startswith(f"{action}_"):
                            perms.add(perm)
            for codename in ROLE_CUSTOM_PERMISSIONS.get(role_code, set()):
                matches = [p for (_, code), p in by_codename.items() if code == codename]
                perms.update(matches)
            desired[role_code] = perms

        for role_code in CUSTOMER_ROLES:
            desired[role_code] = set()
        return desired

    def _drift(self, desired):
        drift = []
        for role_code, perms in desired.items():
            group = Group.objects.filter(name=role_code).first()
            current = set(group.permissions.all()) if group else set()
            missing = perms - current
            extra = current - perms
            if missing or extra:
                drift.append((role_code, missing, extra))
        return drift

    def _report(self) -> str:
        apps = sorted({app for access in ROLE_APP_ACCESS.values() for app in access})
        header = "| App | " + " | ".join(STAFF_ROLES) + " |"
        divider = "|---" * (len(STAFF_ROLES) + 1) + "|"
        lines = [header, divider]
        for app_label in apps:
            cells = [ROLE_APP_ACCESS.get(role, {}).get(app_label, "—") for role in STAFF_ROLES]
            lines.append(f"| {app_label} | " + " | ".join(cells) + " |")
        lines.append("")
        lines.append("| Custom permission | " + " | ".join(STAFF_ROLES) + " |")
        lines.append(divider)
        custom = sorted({c for perms in ROLE_CUSTOM_PERMISSIONS.values() for c in perms})
        for codename in custom:
            cells = ["✓" if codename in ROLE_CUSTOM_PERMISSIONS.get(role, set()) else "—"
                     for role in STAFF_ROLES]
            lines.append(f"| {codename} | " + " | ".join(cells) + " |")
        return "\n".join(lines)
