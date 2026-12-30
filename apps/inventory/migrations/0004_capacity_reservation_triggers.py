"""MySQL-only guards for the CapacityReservation booking/hold invariant.

The Python model and queryset guards stop normal ORM writes. Raw SQL writes are
blocked by BEFORE INSERT and BEFORE UPDATE triggers on MySQL. SQLite uses the
Python guards, matching the package immutability trigger pattern.
"""
from django.db import migrations


def _create(name: str, timing: str, body: str) -> str:
    return (
        f"CREATE TRIGGER `{name}` {timing} ON `inventory_capacityreservation` "
        f"FOR EACH ROW\nBEGIN\n{body}\nEND"
    )


_CHECK = (
    "  IF NEW.hold_id IS NULL OR NEW.booking_id IS NULL THEN\n"
    "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
    "'atlas: capacity reservation needs hold and booking';\n"
    "  END IF;\n"
    "  IF NOT EXISTS (\n"
    "    SELECT 1 FROM inventory_inventoryhold\n"
    "    WHERE id = NEW.hold_id\n"
    "      AND booking_id IS NOT NULL\n"
    "      AND booking_id = NEW.booking_id\n"
    "  ) THEN\n"
    "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
    "'atlas: capacity reservation booking must match hold booking';\n"
    "  END IF;"
)

_RELEASE_IMMUTABILITY = (
    "  IF OLD.status = 'RELEASED' THEN\n"
    "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
    "'atlas: released capacity reservation is immutable';\n"
    "  END IF;"
)

_OWNERSHIP_IMMUTABILITY = (
    "  IF NOT (NEW.hold_id <=> OLD.hold_id\n"
    "      AND NEW.booking_id <=> OLD.booking_id\n"
    "      AND NEW.product_type <=> OLD.product_type\n"
    "      AND NEW.quantity <=> OLD.quantity\n"
    "      AND NEW.activity_slot_id <=> OLD.activity_slot_id\n"
    "      AND NEW.experience_session_id <=> OLD.experience_session_id\n"
    "      AND NEW.transport_slot_id <=> OLD.transport_slot_id\n"
    "      AND NEW.guide_availability_id <=> OLD.guide_availability_id\n"
    "      AND NEW.start_time <=> OLD.start_time\n"
    "      AND NEW.end_time <=> OLD.end_time) THEN\n"
    "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
    "'atlas: capacity reservation ownership cannot be changed';\n"
    "  END IF;"
)

_STATUS_TRANSITION = (
    "  IF OLD.status = 'CONSUMED' AND NEW.status NOT IN ('CONSUMED', 'RELEASED') THEN\n"
    "    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = "
    "'atlas: capacity reservation status transition is not allowed';\n"
    "  END IF;"
)

_UPDATE_CHECK = "\n".join((
    _CHECK, _RELEASE_IMMUTABILITY, _OWNERSHIP_IMMUTABILITY, _STATUS_TRANSITION,
))

TRIGGERS = {
    "trg_inventory_capres_before_insert": _create(
        "trg_inventory_capres_before_insert", "BEFORE INSERT", _CHECK
    ),
    "trg_inventory_capres_before_update": _create(
        "trg_inventory_capres_before_update", "BEFORE UPDATE", _UPDATE_CHECK
    ),
}


def install_triggers(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for name, sql in TRIGGERS.items():
        schema_editor.execute(f"DROP TRIGGER IF EXISTS `{name}`")
        schema_editor.execute(sql)


def remove_triggers(apps, schema_editor):
    if schema_editor.connection.vendor != "mysql":
        return
    for name in TRIGGERS:
        schema_editor.execute(f"DROP TRIGGER IF EXISTS `{name}`")


class Migration(migrations.Migration):
    atomic = False
    dependencies = [
        ("inventory", "0003_capacity_reservation"),
    ]
    operations = [
        migrations.RunPython(install_triggers, remove_triggers),
    ]
