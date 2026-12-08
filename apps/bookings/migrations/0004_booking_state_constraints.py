"""WP-05.2 — product-specific booking states and the operate-stay permission.

The transition matrix lives in `apps/bookings/transitions.py`; these database
constraints are defense in depth so a direct SQL write cannot put a hotel state
on a package booking or the package in-progress state on a hotel booking.
"""
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0003_encrypt_identity_fields"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="booking",
            constraint=models.CheckConstraint(
                condition=(
                    ~Q(status__in=["CHECKED_IN", "CHECKED_OUT", "NO_SHOW"])
                    | Q(product_type="HOTEL")
                ),
                name="ck_booking_hotel_states",
            ),
        ),
        migrations.AddConstraint(
            model_name="booking",
            constraint=models.CheckConstraint(
                condition=(
                    ~Q(status__in=["IN_PROGRESS"])
                    | Q(product_type="PACKAGE")
                ),
                name="ck_booking_package_states",
            ),
        ),
        migrations.AlterModelOptions(
            name="booking",
            options={
                "ordering": ["-created_at"],
                "permissions": [
                    ("operate_stay", "Can check in, check out or mark a booking no-show"),
                ],
            },
        ),
    ]
