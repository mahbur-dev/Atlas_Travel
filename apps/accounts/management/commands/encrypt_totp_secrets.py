"""Re-encrypt TOTP secrets with the current primary key.

Run after introducing ``TOTP_ENCRYPTION_KEY`` or rotating it:

    manage.py encrypt_totp_secrets
    manage.py encrypt_totp_secrets --dry-run

Plaintext legacy rows and rows encrypted with ``TOTP_ENCRYPTION_KEY_OLD`` are
converted. The command never prints secret material.
"""
from django.core.management.base import BaseCommand

from apps.accounts.crypto import SecretDecryptionError, is_encrypted, rotate_secret
from apps.accounts.models import TOTPDevice


class Command(BaseCommand):
    help = "Encrypt/migrate TOTP secrets to the current TOTP_ENCRYPTION_KEY."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true",
                            help="Report what would change without writing.")

    def handle(self, *args, **options):
        changed = plaintext = 0
        for device in TOTPDevice.objects.all().iterator():
            was_plaintext = not is_encrypted(device.secret)
            try:
                rotated = rotate_secret(device.secret)
            except SecretDecryptionError as exc:
                self.stderr.write(f"device {device.pk}: {exc}")
                continue
            if rotated != device.secret:
                changed += 1
                if was_plaintext:
                    plaintext += 1
                if not options["dry_run"]:
                    TOTPDevice.objects.filter(pk=device.pk).update(secret=rotated)
        prefix = "Would re-encrypt" if options["dry_run"] else "Re-encrypted"
        self.stdout.write(self.style.SUCCESS(
            f"{prefix} {changed} device(s), {plaintext} from plaintext."
        ))
