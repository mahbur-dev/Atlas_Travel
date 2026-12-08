"""Database-level immutability for published and archived package versions.

Python guards (``PackageVersion.save`` and the guarded querysets) stop every
application path, but a raw ``UPDATE`` from a database console or a maintenance
script bypasses them. This migration installs MySQL triggers so the *database*
refuses the same writes.

Rules enforced
--------------
* ``packages_packageversion``: a PUBLISHED or ARCHIVED row is frozen except for
  ``status`` (PUBLISHED → ARCHIVED only), ``published_at``, ``published_by_id``
  and ``updated_at``. A row may only become PUBLISHED from DRAFT and only with
  ``published_at`` set (``publish()`` writes both in one statement).
* Every version-owned child (days, hotel/transport/activity/meal/guide
  components, cost sheet, cost components, pricing): no INSERT into, UPDATE of
  or DELETE from a PUBLISHED **or ARCHIVED** version. The archived state is
  enforced exactly like the published state; only PUBLISHED → ARCHIVED
  (archiving the version itself) remains allowed.
* ``packages_package``: customer-visible content is frozen once the package has
  a published version; lifecycle, merchandising and the ``current_version``
  pointer stay writable. Deleting such a package is refused.
* ``packages_package_destinations``: the destination set of a package with a
  published version cannot change.

Deliberately *not* frozen: ``packages_packagedeparture``. Departures are
operational rows — seats are booked, held, released and cancelled — and the
pricing policy treats the departure override as an approved commercial lever.
That limitation is documented in ARCHITECTURE.md and PACKAGE_ENGINE.md.

MySQL fires triggers for ordinary DML but **not** for rows removed by
``ON DELETE CASCADE``; the parent-level delete guards close that gap because a
cascaded delete always starts at a row these triggers protect.

This supersedes the PUBLISHED-only child checks installed by
``packages.0004_database_immutability_triggers``: every trigger is dropped and
recreated, so a fresh database, an upgraded database and a retried migration end
in the same state. Reversing it restores the 0004 (PUBLISHED-only children)
definitions.
"""
from django.db import migrations

TRIGGERS = {}

# ---------------------------------------------------------------------------
# Column lists (kept explicit so the SQL is stable and reviewable)
# ---------------------------------------------------------------------------
VERSION_FROZEN_COLUMNS = (
    "package_id", "version_number", "change_summary", "party_adults",
    "party_children", "party_rooms", "duration_days", "seat_capacity",
    "price_book_id", "tax_pct", "is_default", "created_at",
)

PACKAGE_FROZEN_COLUMNS = (
    "name", "name_bn", "slug", "code", "category_id", "package_type",
    "summary", "summary_bn", "description", "description_bn", "highlights",
    "highlights_bn", "inclusions", "inclusions_bn", "exclusions",
    "exclusions_bn", "terms", "terms_bn", "cancellation_policy", "hero_image",
    "meta_title", "meta_description", "created_at",
)

VERSION_CHILD_TABLES = (
    "packages_packageday",
    "packages_packagehotelcomponent",
    "packages_packagetransportcomponent",
    "packages_packageactivitycomponent",
    "packages_packagemealcomponent",
    "packages_packageguidecomponent",
)

SHEET_CHILD_TABLES = (
    "packages_packagecostcomponent",
    "packages_packagepricing",
)


def _same(columns) -> str:
    return " AND ".join(f"NEW.{column} <=> OLD.{column}" for column in columns)


def _create(name: str, timing: str, table: str, body: str) -> str:
    return (
        f"CREATE TRIGGER `{name}` {timing} ON `{table}` FOR EACH ROW\n"
        f"BEGIN\n{body}\nEND"
    )


def _immutable_version_check(version_expr: str) -> str:
    return (
        "  IF EXISTS (SELECT 1 FROM packages_packageversion "
        f"WHERE id = {version_expr} AND status IN ('PUBLISHED', 'ARCHIVED')) THEN\n"
    )


def build_triggers() -> dict[str, str]:
    statements: dict[str, str] = {}

    # -- PackageVersion ----------------------------------------------------
    statements["trg_pkgversion_before_update"] = _create(
        "trg_pkgversion_before_update", "BEFORE UPDATE", "packages_packageversion",
        "  IF OLD.status IN ('PUBLISHED', 'ARCHIVED') THEN\n"
        f"    IF NOT ({_same(VERSION_FROZEN_COLUMNS)}) THEN\n"
        "      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: published package version is immutable';\n"
        "    END IF;\n"
        "    IF NEW.status NOT IN ('PUBLISHED', 'ARCHIVED') THEN\n"
        "      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: a published version can only be archived';\n"
        "    END IF;\n"
        "  END IF;\n"
        "  IF NEW.status = 'PUBLISHED' AND OLD.status <> 'PUBLISHED' THEN\n"
        "    IF OLD.status <> 'DRAFT' OR NEW.published_at IS NULL THEN\n"
        "      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: publish through PackageVersion.publish()';\n"
        "    END IF;\n"
        "  END IF;",
    )
    statements["trg_pkgversion_before_delete"] = _create(
        "trg_pkgversion_before_delete", "BEFORE DELETE", "packages_packageversion",
        "  IF OLD.status IN ('PUBLISHED', 'ARCHIVED') THEN\n"
        "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: published package version cannot be deleted';\n"
        "  END IF;",
    )
    statements["trg_pkgversion_before_insert"] = _create(
        "trg_pkgversion_before_insert", "BEFORE INSERT", "packages_packageversion",
        "  IF NEW.status = 'PUBLISHED' AND NEW.published_at IS NULL THEN\n"
        "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: publish through PackageVersion.publish()';\n"
        "  END IF;",
    )

    # -- version children --------------------------------------------------
    for table in VERSION_CHILD_TABLES:
        suffix = table.removeprefix("packages_")
        statements[f"trg_{suffix}_before_insert"] = _create(
            f"trg_{suffix}_before_insert", "BEFORE INSERT", table,
            _immutable_version_check("NEW.version_id")
            + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
            "'atlas: cannot add rows to a published package version';\n"
            "  END IF;",
        )
        statements[f"trg_{suffix}_before_update"] = _create(
            f"trg_{suffix}_before_update", "BEFORE UPDATE", table,
            _immutable_version_check("OLD.version_id")
            + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
            "'atlas: cannot change rows of a published or archived package version';\n"
            "  END IF;\n"
            "  IF NOT (NEW.version_id <=> OLD.version_id) THEN\n"
            + _immutable_version_check("NEW.version_id")
            + "      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
            "'atlas: cannot move rows into a published or archived package version';\n"
            "    END IF;\n"
            "  END IF;",
        )
        statements[f"trg_{suffix}_before_delete"] = _create(
            f"trg_{suffix}_before_delete", "BEFORE DELETE", table,
            _immutable_version_check("OLD.version_id")
            + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
            "'atlas: cannot delete rows of a published or archived package version';\n"
            "  END IF;",
        )

    # -- cost sheet --------------------------------------------------------
    statements["trg_pkgcostsheet_before_insert"] = _create(
        "trg_pkgcostsheet_before_insert", "BEFORE INSERT", "packages_packagecostsheet",
        _immutable_version_check("NEW.version_id")
        + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: cannot add a cost sheet to a published or archived package version';\n"
        "  END IF;",
    )
    statements["trg_pkgcostsheet_before_update"] = _create(
        "trg_pkgcostsheet_before_update", "BEFORE UPDATE", "packages_packagecostsheet",
        _immutable_version_check("OLD.version_id")
        + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: the cost sheet of a published or archived version is immutable';\n"
        "  END IF;",
    )
    statements["trg_pkgcostsheet_before_delete"] = _create(
        "trg_pkgcostsheet_before_delete", "BEFORE DELETE", "packages_packagecostsheet",
        _immutable_version_check("OLD.version_id")
        + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: the cost sheet of a published or archived version cannot be deleted';\n"
        "  END IF;",
    )

    # -- cost components and pricing --------------------------------------
    sheet_check = (
        "  IF EXISTS (SELECT 1 FROM packages_packagecostsheet cs "
        "JOIN packages_packageversion v ON v.id = cs.version_id "
        f"WHERE cs.id = {{sheet}} AND v.status IN ('PUBLISHED', 'ARCHIVED')) THEN\n"
    )
    for table in SHEET_CHILD_TABLES:
        suffix = table.removeprefix("packages_")
        statements[f"trg_{suffix}_before_insert"] = _create(
            f"trg_{suffix}_before_insert", "BEFORE INSERT", table,
            sheet_check.format(sheet="NEW.cost_sheet_id")
            + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
            "'atlas: cannot add pricing rows to a published version';\n"
            "  END IF;",
        )
        statements[f"trg_{suffix}_before_update"] = _create(
            f"trg_{suffix}_before_update", "BEFORE UPDATE", table,
            sheet_check.format(sheet="OLD.cost_sheet_id")
            + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
            "'atlas: pricing of a published version is immutable';\n"
            "  END IF;",
        )
        statements[f"trg_{suffix}_before_delete"] = _create(
            f"trg_{suffix}_before_delete", "BEFORE DELETE", table,
            sheet_check.format(sheet="OLD.cost_sheet_id")
            + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
            "'atlas: pricing of a published version cannot be deleted';\n"
            "  END IF;",
        )

    # -- package identity --------------------------------------------------
    statements["trg_package_before_update"] = _create(
        "trg_package_before_update", "BEFORE UPDATE", "packages_package",
        "  IF EXISTS (SELECT 1 FROM packages_packageversion "
        "WHERE package_id = OLD.id AND status IN ('PUBLISHED', 'ARCHIVED')) THEN\n"
        f"    IF NOT ({_same(PACKAGE_FROZEN_COLUMNS)}) THEN\n"
        "      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: content of a published package is immutable';\n"
        "    END IF;\n"
        "  END IF;",
    )
    statements["trg_package_before_delete"] = _create(
        "trg_package_before_delete", "BEFORE DELETE", "packages_package",
        "  IF EXISTS (SELECT 1 FROM packages_packageversion "
        "WHERE package_id = OLD.id AND status IN ('PUBLISHED', 'ARCHIVED')) THEN\n"
        "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: a package with a published version cannot be deleted';\n"
        "  END IF;",
    )

    # -- package destination set ------------------------------------------
    published_package_check = (
        "  IF EXISTS (SELECT 1 FROM packages_packageversion "
        "WHERE package_id = {package} AND status IN ('PUBLISHED', 'ARCHIVED')) THEN\n"
    )
    statements["trg_packagedestinations_before_insert"] = _create(
        "trg_packagedestinations_before_insert", "BEFORE INSERT",
        "packages_package_destinations",
        published_package_check.format(package="NEW.package_id")
        + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: destinations of a published package are immutable';\n"
        "  END IF;",
    )
    statements["trg_packagedestinations_before_delete"] = _create(
        "trg_packagedestinations_before_delete", "BEFORE DELETE",
        "packages_package_destinations",
        published_package_check.format(package="OLD.package_id")
        + "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
        "'atlas: destinations of a published package are immutable';\n"
        "  END IF;",
    )
    return statements


TRIGGERS = build_triggers()


def install_triggers(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        # SQLite is only used by the documentation build; the guards in
        # apps/packages/immutability.py still apply there.
        return
    for name, sql in TRIGGERS.items():
        schema_editor.execute(f"DROP TRIGGER IF EXISTS `{name}`")
        schema_editor.execute(sql)


def remove_triggers(apps, schema_editor):
    """Restore the 0004 definitions when only this migration is reversed."""
    if schema_editor.connection.vendor != "mysql":
        return
    import importlib

    previous = importlib.import_module(
        "apps.packages.migrations.0004_database_immutability_triggers"
    ).TRIGGERS
    for name, sql in previous.items():
        schema_editor.execute(f"DROP TRIGGER IF EXISTS `{name}`")
        schema_editor.execute(sql)
    for name in TRIGGERS:
        if name not in previous:
            schema_editor.execute(f"DROP TRIGGER IF EXISTS `{name}`")


class Migration(migrations.Migration):
    atomic = False
    dependencies = [
        ("packages", "0004_database_immutability_triggers"),
    ]

    operations = [
        migrations.RunPython(install_triggers, remove_triggers),
    ]
