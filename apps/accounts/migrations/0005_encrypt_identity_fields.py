"""Encrypt stored passport numbers; no plaintext identity value remains.

The plaintext column is copied into a temporary ciphertext column and verified
row by row before the plaintext is cleared, so a failed key configuration stops
the migration with the original values still present. The reverse migration
never writes plaintext back.
"""
from django.db import migrations, models

import apps.core.encrypted

TABLE = "accounts_customerprofile"


def _noop(apps, schema_editor):
    """Reverse data step: encrypted rows stay encrypted."""


def encrypt_identity_rows(apps, schema_editor):
    from apps.core import encrypted

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            f"SELECT id, passport_number FROM {TABLE} "
            "WHERE passport_number IS NOT NULL AND passport_number <> ''"
        )
        rows = cursor.fetchall()
        for pk, plaintext in rows:
            if encrypted.is_ciphertext(plaintext):
                ciphertext = plaintext
            else:
                ciphertext = encrypted.encrypt(plaintext)
                if encrypted.decrypt(ciphertext) != plaintext:
                    raise RuntimeError(
                        f"Encryption verification failed for {TABLE} row {pk}."
                    )
            cursor.execute(
                f"UPDATE {TABLE} SET passport_number_cipher = %s WHERE id = %s",
                [ciphertext, pk],
            )

        # Rows without a captured passport keep an empty value, never NULL, so
        # the final column can be NOT NULL like every other identity field.
        cursor.execute(
            f"UPDATE {TABLE} SET passport_number_cipher = '' "
            "WHERE passport_number_cipher IS NULL"
        )
        cursor.execute(
            f"UPDATE {TABLE} SET passport_number = '' "
            "WHERE passport_number IS NOT NULL AND passport_number <> ''"
        )
        cursor.execute(
            f"SELECT COUNT(*) FROM {TABLE} "
            "WHERE passport_number IS NOT NULL AND passport_number <> ''"
        )
        if cursor.fetchone()[0]:
            raise RuntimeError(
                f"Plaintext identity values remain in {TABLE}; migration aborted."
            )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0004_alter_totpdevice_secret_length"),
    ]

    operations = [
        migrations.AddField(
            model_name="customerprofile",
            name="passport_number_cipher",
            field=models.TextField(blank=True, null=True),
        ),
        migrations.RunPython(encrypt_identity_rows, _noop),
        migrations.RemoveField(
            model_name="customerprofile",
            name="passport_number",
        ),
        migrations.RenameField(
            model_name="customerprofile",
            old_name="passport_number_cipher",
            new_name="passport_number",
        ),
        migrations.AlterField(
            model_name="customerprofile",
            name="passport_number",
            field=apps.core.encrypted.EncryptedCharField(blank=True, max_length=512),
        ),
        migrations.AlterModelOptions(
            name="customerprofile",
            options={
                "verbose_name": "customer profile",
                "verbose_name_plural": "customer profiles",
                "permissions": [
                    ("view_pii", "Can reveal full identity-document numbers"),
                ],
            },
        ),
    ]
