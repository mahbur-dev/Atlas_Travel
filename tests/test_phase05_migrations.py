"""Phase 0.5 migration names, dependencies and disposable SQLite round-trip."""
from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from django.conf import settings

PHASE_0_5 = {
    ("experiences", "0002_activity_kind_mode_tax_and_capacity"),
    ("transport", "0002_tax_and_capacity_slots"),
    ("pricing", "0002_pricebook_rule_product_refs"),
    ("inventory", "0003_capacity_reservation"),
    ("inventory", "0004_capacity_reservation_triggers"),
    ("bookings", "0005_product_refs_quantity_and_constraints"),
}


def _run_manage(db_path: Path, *args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DJANGO_DB_ENGINE"] = "sqlite"
    env["DJANGO_DB_PATH"] = str(db_path)
    return subprocess.run(
        [sys.executable, "manage.py", *args],
        cwd=settings.BASE_DIR, env=env, text=True,
        capture_output=True, check=False,
    )


def test_phase05_migration_files_and_dependencies_exist():
    from django.db.migrations.loader import MigrationLoader

    loader = MigrationLoader(None, ignore_no_migrations=True)
    for app_label, name in PHASE_0_5:
        assert (app_label, name) in loader.disk_migrations, (app_label, name)
    assert loader.graph.node_map[("inventory", "0004_capacity_reservation_triggers")].parents


def test_phase05_forward_reverse_roundtrip_on_disposable_sqlite(tmp_path):
    db_path = tmp_path / "phase05-migration-test.sqlite3"
    forward = _run_manage(db_path, "migrate", "--noinput")
    assert forward.returncode == 0, forward.stderr + forward.stdout

    def tables():
        with sqlite3.connect(db_path) as conn:
            rows = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        return {row[0] for row in rows}

    def old_constraint_present():
        with sqlite3.connect(db_path) as conn:
            sql = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name='bookings_booking'"
            ).fetchone()[0]
        return "ck_booking_version_consistency" in sql

    assert "inventory_capacityreservation" in tables()
    assert "experiences_activityavailabilityslot" in tables()
    assert "transport_transportcapacityslot" in tables()
    assert not old_constraint_present()

    # Reverse the six Phase 0.5 migrations in the contract reverse order.
    for app_label, target in (
        ("bookings", "0004_booking_state_constraints"),
        ("inventory", "0002_roomreservation_allotment_rooms_and_more"),
        ("pricing", "0001_initial"),
        ("transport", "0001_initial"),
        ("experiences", "0001_initial"),
    ):
        reverse = _run_manage(db_path, "migrate", app_label, target, "--noinput")
        assert reverse.returncode == 0, reverse.stderr + reverse.stdout

    assert "inventory_capacityreservation" not in tables()
    assert "experiences_activityavailabilityslot" not in tables()
    assert "transport_transportcapacityslot" not in tables()
    assert old_constraint_present()

    forward_again = _run_manage(db_path, "migrate", "--noinput")
    assert forward_again.returncode == 0, forward_again.stderr + forward_again.stdout
    assert "inventory_capacityreservation" in tables()
    assert not old_constraint_present()
