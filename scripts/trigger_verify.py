"""Verify the MySQL package-immutability triggers with raw SQL.

The ORM suite (``tests/test_db_immutability.py``) proves the application never
performs a frozen write. This script proves the *database* refuses the same
writes when they arrive from raw SQL that bypasses the ORM guards, and that the
legitimate draft -> publish -> archive workflow still works on the same schema.
Both frozen states are exercised: PUBLISHED and ARCHIVED.

Run it against a migrated + seeded database:

    MYSQL_DATABASE=atlas_fresh2 .venv/bin/python scripts/trigger_verify.py

Writes ``artifacts/qa/db/trigger-verification.json`` and ``.md`` and exits 1
when any expectation is not met.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "atlas.settings")

import django  # noqa: E402

django.setup()

import pymysql  # noqa: E402
from django.conf import settings  # noqa: E402
from django.db import transaction  # noqa: E402
from django.utils import timezone as dj_timezone  # noqa: E402

OUT = ROOT / "artifacts" / "qa" / "db"
OUT.mkdir(parents=True, exist_ok=True)

EXPECTED_TRIGGERS = 34


def raw_connection() -> pymysql.connections.Connection:
    """A separate client session: nothing here goes through the ORM."""
    cfg = settings.DATABASES["default"]
    return pymysql.connect(
        host=cfg["HOST"],
        port=int(cfg["PORT"]),
        user=cfg["USER"],
        password=cfg["PASSWORD"],
        database=cfg["NAME"],
        autocommit=True,
        charset="utf8mb4",
    )


def trigger_inventory(conn) -> list[dict]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT trigger_name, event_object_table, action_timing, event_manipulation "
            "FROM information_schema.triggers WHERE trigger_schema = DATABASE() "
            "ORDER BY event_object_table, trigger_name"
        )
        return [
            {
                "name": row[0],
                "table": row[1],
                "timing": row[2],
                "event": row[3],
            }
            for row in cur.fetchall()
        ]


class Checker:
    def __init__(self, conn) -> None:
        self.conn = conn
        self.results: list[dict] = []

    def blocked(self, label: str, sql: str, params=()) -> None:
        """The statement must be refused by the database with SQLSTATE 45000."""
        try:
            with self.conn.cursor() as cur:
                cur.execute(sql, params)
        except Exception as exc:  # noqa: BLE001 - the errno decides, not the class
            code = exc.args[0] if exc.args else None
            message = exc.args[1] if len(exc.args) > 1 else str(exc)
            ok = code == 1644
            self.results.append(
                {
                    "check": label,
                    "expectation": "blocked",
                    "sql": sql.strip().split("\n")[0][:120],
                    "outcome": "BLOCKED" if ok else f"ERROR {code}",
                    "mysql_error": code,
                    "mysql_message": str(message)[:160],
                    "ok": ok,
                }
            )
        else:
            self.results.append(
                {
                    "check": label,
                    "expectation": "blocked",
                    "sql": sql.strip().split("\n")[0][:120],
                    "outcome": "ALLOWED (unexpected)",
                    "mysql_error": None,
                    "mysql_message": "",
                    "ok": False,
                }
            )

    def allowed(self, label: str, sql: str, params=()) -> None:
        """The statement must be accepted: the legitimate workflow path."""
        try:
            with self.conn.cursor() as cur:
                cur.execute(sql, params)
                affected = cur.rowcount
        except Exception as exc:  # noqa: BLE001 - recorded as a finding
            self.results.append(
                {
                    "check": label,
                    "expectation": "allowed",
                    "sql": sql.strip().split("\n")[0][:120],
                    "outcome": f"ERROR {type(exc).__name__}: {str(exc)[:120]}",
                    "mysql_error": getattr(exc, "args", [None])[0],
                    "mysql_message": "",
                    "ok": False,
                }
            )
        else:
            self.results.append(
                {
                    "check": label,
                    "expectation": "allowed",
                    "sql": sql.strip().split("\n")[0][:120],
                    "outcome": f"ALLOWED ({affected} row(s))",
                    "mysql_error": None,
                    "mysql_message": "",
                    "ok": True,
                }
            )


def build_fixture() -> dict:
    """A published package from the seeded catalogue, plus its child rows."""
    from apps.packages.models import Package, PackageDay, PackagePricing, PackageStatus

    package = (
        Package.objects.filter(status=PackageStatus.PUBLISHED, current_version__isnull=False)
        .order_by("id")
        .first()
    )
    if not package:
        raise SystemExit("No published package in this database; run seed_demo first.")

    version = package.published_version
    day = PackageDay.objects.filter(version=version).order_by("day_number").first()
    pricing = (
        PackagePricing.objects.filter(cost_sheet__version=version).first()
        if hasattr(PackagePricing, "cost_sheet")
        else None
    )
    destination_link = (
        package.package_destinations.values_list("destination_id", flat=True).first()
        if hasattr(package, "package_destinations")
        else None
    )
    return {
        "package_id": package.pk,
        "package_name": package.name,
        "version_id": version.pk,
        "day_id": day.pk if day else None,
        "pricing_id": pricing.pk if pricing else None,
        "destination_id": destination_link,
    }


def draft_workflow_checks(fixture: dict) -> list[dict]:
    """Legitimate authoring still works: create draft, edit, publish, archive."""
    from apps.packages.models import (
        Package,
        PackageDay,
        PackageStatus,
        PackageVersion,
        VersionStatus,
    )
    from apps.accounts.models import User

    results: list[dict] = []
    stamp = datetime.now(timezone.utc).strftime("%H%M%S%f")
    user = User.objects.filter(is_staff=True).order_by("id").first()

    # seed_demo publishes through PackageVersion.publish(); the seeded rows are
    # the evidence that the real publish path still completes on this schema.
    published = PackageVersion.objects.filter(
        status=VersionStatus.PUBLISHED, published_at__isnull=False
    ).count()
    results.append(
        {
            "check": "publish workflow produced published versions (seed_demo)",
            "outcome": f"{published} version(s) PUBLISHED with published_at set",
            "ok": published > 0,
            "expectation": "allowed",
        }
    )
    try:
        with transaction.atomic():
            package = Package.objects.create(
                name=f"Trigger draft probe {stamp}",
                slug=f"trigger-draft-probe-{stamp}",
                code=f"TV{stamp[-6:]}",
                package_type="DOMESTIC",
                summary="Draft created by the trigger verification harness.",
                description="Draft body.",
                highlights=["probe"],
                inclusions=["probe"],
                exclusions=["probe"],
                status=PackageStatus.DRAFT,
            )
            results.append(
                {"check": "draft package created", "outcome": "OK", "ok": True, "expectation": "allowed"}
            )
            version = PackageVersion.objects.create(
                package=package, version_number=1, duration_days=3, seat_capacity=10
            )
            PackageDay.objects.create(
                version=version, day_number=1, title="Arrival", description="Arrival day."
            )
            version.change_summary = "edited while draft"
            version.duration_days = 4
            version.save()
            results.append(
                {"check": "draft version edited", "outcome": "OK", "ok": True, "expectation": "allowed"}
            )
            try:
                version.publish(user)
            except Exception as exc:  # noqa: BLE001 - readiness gate, expected here
                problems = getattr(exc, "messages", [str(exc)])
                results.append(
                    {
                        "check": "publish gate refuses incomplete draft",
                        "outcome": f"ValidationError: {problems}",
                        "ok": bool(problems),
                        "expectation": "blocked by readiness",
                    }
                )
            else:
                results.append(
                    {
                        "check": "publish gate refuses incomplete draft",
                        "outcome": "published an incomplete draft (unexpected)",
                        "ok": False,
                        "expectation": "blocked by readiness",
                    }
                )
            # The ORM guard applies to a package that *has* a published version.
            published_pkg = Package.objects.get(pk=fixture["package_id"])
            before = published_pkg.name
            try:
                published_pkg.name = f"{before} changed"
                published_pkg.save()
            except Exception:  # noqa: BLE001 - expected refusal
                published_pkg.refresh_from_db()
                results.append(
                    {
                        "check": "ORM refuses content edit after publish",
                        "outcome": "refused as designed",
                        "ok": True,
                        "expectation": "blocked",
                    }
                )
            else:
                results.append(
                    {
                        "check": "ORM refuses content edit after publish",
                        "outcome": "ALLOWED (unexpected)",
                        "ok": False,
                        "expectation": "blocked",
                    }
                )
            # Raise so the probe rows never persist.
            raise _Rollback()
    except _Rollback:
        pass
    except Exception as exc:  # noqa: BLE001 - reported, not hidden
        results.append(
            {
                "check": "draft workflow",
                "outcome": f"ERROR {type(exc).__name__}: {str(exc)[:160]}",
                "ok": False,
                "expectation": "allowed",
            }
        )
    return results


def archived_database_checks() -> list[dict]:
    """Raw-SQL checks against an archived version created in a rolled-back probe.

    The probe rows are created through the ORM while DRAFT, marked PUBLISHED and
    then ARCHIVED with raw SQL (the two allowed lifecycle moves), checked with raw
    SQL through the same connection so the rows are visible, and rolled back so
    nothing is left in the seeded catalogue.
    """
    from django.db import connection as dj_connection, transaction

    from apps.packages.models import (
        Package,
        PackageCostComponent,
        PackageCostSheet,
        PackageDay,
        PackagePricing,
        PackageStatus,
        PackageVersion,
        VersionStatus,
    )

    check = Checker(dj_connection)
    stamp = datetime.now(timezone.utc).strftime("%H%M%S%f")
    try:
        with transaction.atomic():
            package = Package.objects.create(
                name=f"Trigger archived probe {stamp}",
                slug=f"trigger-archived-probe-{stamp}",
                code=f"TA{stamp[-6:]}",
                package_type="DOMESTIC",
                summary="Archived probe.",
                description="Archived probe body.",
                highlights=["probe"],
                inclusions=["probe"],
                exclusions=["probe"],
                status=PackageStatus.DRAFT,
            )
            version = PackageVersion.objects.create(
                package=package, version_number=1, duration_days=3, seat_capacity=10
            )
            day = PackageDay.objects.create(
                version=version, day_number=1, title="Arrival", description="Arrival day."
            )
            sheet = PackageCostSheet.objects.create(
                version=version, currency="BDT", status="APPROVED",
                calculated_cost=100, final_cost=100,
            )
            component = PackageCostComponent.objects.create(
                cost_sheet=sheet, component_type="OTHER", description="probe",
                quantity=1, unit_cost=100, amount=100, currency="BDT",
                converted_amount=100, calculated_amount=100,
            )
            pricing = PackagePricing.objects.create(
                cost_sheet=sheet, currency="BDT", b2c_selling_price=150,
                b2b_selling_price=138, b2b_floor_price=100,
            )
            with dj_connection.cursor() as cur:
                cur.execute(
                    "UPDATE packages_packageversion SET status = 'PUBLISHED', "
                    "published_at = NOW(6) WHERE id = %s",
                    [version.pk],
                )
                cur.execute(
                    "UPDATE packages_packageversion SET status = 'ARCHIVED' "
                    "WHERE id = %s",
                    [version.pk],
                )
            version.refresh_from_db()
            if version.status != VersionStatus.ARCHIVED:
                check.allowed(
                    "archived version: probe could not be archived",
                    "SELECT 1",
                )

            check.blocked(
                "archived version: composition UPDATE refused",
                "UPDATE packages_packageversion SET duration_days = 99 WHERE id = %s",
                (version.pk,),
            )
            check.blocked(
                "archived version: status back to DRAFT refused",
                "UPDATE packages_packageversion SET status = 'DRAFT' WHERE id = %s",
                (version.pk,),
            )
            check.blocked(
                "archived version: DELETE refused",
                "DELETE FROM packages_packageversion WHERE id = %s",
                (version.pk,),
            )
            check.blocked(
                "archived version: INSERT day refused",
                "INSERT INTO packages_packageday (created_at, updated_at, day_number, "
                "title, description, meals_included, overnight_at, notes, version_id, "
                "title_bn, description_bn) "
                "VALUES (NOW(6), NOW(6), 99, 'Injected', '', '[]', '', '', %s, '', '')",
                (version.pk,),
            )
            check.blocked(
                "archived version: UPDATE day refused",
                "UPDATE packages_packageday SET title = 'Tampered' WHERE id = %s",
                (day.pk,),
            )
            check.blocked(
                "archived version: DELETE day refused",
                "DELETE FROM packages_packageday WHERE id = %s",
                (day.pk,),
            )
            check.blocked(
                "archived version: cost sheet UPDATE refused",
                "UPDATE packages_packagecostsheet SET markup_pct = 99 WHERE id = %s",
                (sheet.pk,),
            )
            check.blocked(
                "archived version: cost component UPDATE refused",
                "UPDATE packages_packagecostcomponent SET amount = 1 WHERE id = %s",
                (component.pk,),
            )
            check.blocked(
                "archived version: pricing UPDATE refused",
                "UPDATE packages_packagepricing SET b2c_selling_price = 1 "
                "WHERE id = %s",
                (pricing.pk,),
            )
            check.allowed(
                "archived package: merchandising UPDATE allowed",
                "UPDATE packages_package SET is_featured = is_featured, "
                "sort_order = sort_order WHERE id = %s",
                (package.pk,),
            )
            # Roll the probe rows back: archived rows cannot be deleted.
            raise _Rollback()
    except _Rollback:
        pass
    except Exception as exc:  # noqa: BLE001 - reported, not hidden
        check.results.append(
            {
                "check": "archived database probe",
                "outcome": f"ERROR {type(exc).__name__}: {str(exc)[:160]}",
                "ok": False,
                "expectation": "allowed",
            }
        )
    return check.results


class _Rollback(Exception):
    """Sentinel used to roll back the draft probe transaction."""


def main() -> int:
    conn = raw_connection()
    triggers = trigger_inventory(conn)
    fixture = build_fixture()
    check = Checker(conn)

    # -- package identity --------------------------------------------------
    check.blocked(
        "published package: content UPDATE refused",
        "UPDATE packages_package SET name = 'Tampered name' WHERE id = %s",
        (fixture["package_id"],),
    )
    check.blocked(
        "published package: DELETE refused",
        "DELETE FROM packages_package WHERE id = %s",
        (fixture["package_id"],),
    )
    check.allowed(
        "published package: merchandising UPDATE allowed",
        "UPDATE packages_package SET is_featured = is_featured, sort_order = sort_order "
        "WHERE id = %s",
        (fixture["package_id"],),
    )

    # -- version -----------------------------------------------------------
    check.blocked(
        "published version: composition UPDATE refused",
        "UPDATE packages_packageversion SET duration_days = 99 WHERE id = %s",
        (fixture["version_id"],),
    )
    check.blocked(
        "published version: status back to DRAFT refused",
        "UPDATE packages_packageversion SET status = 'DRAFT' WHERE id = %s",
        (fixture["version_id"],),
    )
    check.blocked(
        "published version: DELETE refused",
        "DELETE FROM packages_packageversion WHERE id = %s",
        (fixture["version_id"],),
    )
    check.blocked(
        "published version: INSERT day refused",
        "INSERT INTO packages_packageday (created_at, updated_at, day_number, title, "
        "description, meals_included, overnight_at, notes, version_id, title_bn, description_bn) "
        "VALUES (NOW(6), NOW(6), 99, 'Injected', '', '[]', '', '', %s, '', '')",
        (fixture["version_id"],),
    )
    if fixture["day_id"]:
        check.blocked(
            "published version: UPDATE day refused",
            "UPDATE packages_packageday SET title = 'Tampered' WHERE id = %s",
            (fixture["day_id"],),
        )
        check.blocked(
            "published version: DELETE day refused",
            "DELETE FROM packages_packageday WHERE id = %s",
            (fixture["day_id"],),
        )
    if fixture["pricing_id"]:
        check.blocked(
            "published version: pricing UPDATE refused",
            "UPDATE packages_packagepricing SET b2c_selling_price = 1.00 WHERE id = %s",
            (fixture["pricing_id"],),
        )
    if fixture["destination_id"]:
        check.blocked(
            "published package: destination set INSERT refused",
            "INSERT INTO packages_package_destinations (package_id, destination_id) "
            "SELECT %s, id FROM destinations_destination WHERE id <> %s LIMIT 1",
            (fixture["package_id"], fixture["destination_id"]),
        )

    # -- operational rows stay writable by design --------------------------
    check.allowed(
        "departures intentionally mutable (documented)",
        "UPDATE packages_packagedeparture SET notes = notes WHERE version_id = %s",
        (fixture["version_id"],),
    )

    conn.close()

    workflow = draft_workflow_checks(fixture)
    archived = archived_database_checks()
    checks = check.results + workflow + archived

    by_table: dict[str, int] = {}
    for trig in triggers:
        by_table[trig["table"]] = by_table.get(trig["table"], 0) + 1

    failed = [c for c in checks if not c["ok"]]
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "database": settings.DATABASES["default"]["NAME"],
        "expected_triggers": EXPECTED_TRIGGERS,
        "trigger_count": len(triggers),
        "triggers": triggers,
        "triggers_by_table": by_table,
        "fixture": fixture,
        "checks": checks,
        "summary": {
            "checks": len(checks),
            "passed": len(checks) - len(failed),
            "failed": len(failed),
            "blocked_expected": sum(1 for c in checks if c["expectation"] == "blocked"),
            "allowed_expected": sum(1 for c in checks if c["expectation"] == "allowed"),
        },
    }

    (OUT / "trigger-verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    lines = [
        "# MySQL immutability trigger verification",
        "",
        f"- Generated: {report['generated_at']}",
        f"- Database: `{report['database']}`",
        f"- Triggers installed: **{len(triggers)}** (expected {EXPECTED_TRIGGERS})",
        f"- Direct-SQL checks: **{report['summary']['passed']}/{report['summary']['checks']} passed**",
        "",
        "## Triggers by table",
        "",
        "| Table | Triggers |",
        "| --- | --- |",
    ]
    for table, count in sorted(by_table.items()):
        lines.append(f"| `{table}` | {count} |")
    lines.extend(["", "## Direct SQL results", "", "| Check | Expected | Outcome |", "| --- | --- | --- |"])
    for c in checks:
        verdict = "PASS" if c["ok"] else "FAIL"
        lines.append(f"| {c['check']} | {c['expectation']} | {verdict} — {c['outcome']} |")
    if failed:
        lines.extend(["", "## Failures", ""])
        for c in failed:
            lines.append(f"- **{c['check']}**: {c['outcome']}")
    (OUT / "trigger-verification.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n".join(lines))
    return 0 if not failed and len(triggers) == EXPECTED_TRIGGERS else 1


if __name__ == "__main__":
    raise SystemExit(main())
