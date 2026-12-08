"""Report TOTP secret-encryption health without exposing any secret material.

    manage.py totp_status                 # report only (dry run by default)
    manage.py totp_status --dry-run       # explicit, same behaviour
    manage.py totp_status --rotate        # re-encrypt with the current key
    manage.py totp_status --json          # machine-readable report

The report never prints a secret, a ciphertext or a key. It prints the key mode
(environment vs. development-derived), a one-way key fingerprint, and counts of
devices by encryption state. ``--rotate`` is the only mode that writes; it uses
the same idempotent re-encryption as ``encrypt_totp_tokens``.
"""
from __future__ import annotations

import json

from django.core.management.base import BaseCommand

from apps.accounts.crypto import (
    SecretDecryptionError,
    decrypt_with_primary,
    is_encrypted,
    key_fingerprint,
    key_mode,
    previous_key_configured,
    rotate_secret,
)
from apps.accounts.models import TOTPDevice


class Command(BaseCommand):
    help = "Report TOTP encryption status (no secrets shown)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run", action="store_true",
            help="Report without writing. This is the default; --rotate writes.",
        )
        parser.add_argument(
            "--rotate", action="store_true",
            help="Re-encrypt rows still using the previous or no key.",
        )
        parser.add_argument("--json", action="store_true", help="Emit JSON.")

    def handle(self, *args, **options):
        rotate = options["rotate"] and not options["dry_run"]
        counts = {
            "total": 0, "confirmed": 0, "current_key": 0,
            "previous_key": 0, "plaintext": 0, "undecryptable": 0,
            "rotated": 0,
        }
        for device in TOTPDevice.objects.all().iterator():
            counts["total"] += 1
            if device.confirmed_at:
                counts["confirmed"] += 1
            if not is_encrypted(device.secret):
                counts["plaintext"] += 1
            else:
                try:
                    decrypt_with_primary(device.secret)
                    counts["current_key"] += 1
                except Exception:
                    # Readable only through the previous key, or broken.
                    try:
                        rotate_secret(device.secret)
                        counts["previous_key"] += 1
                    except SecretDecryptionError:
                        counts["undecryptable"] += 1
                        continue
            if rotate:
                try:
                    rotated = rotate_secret(device.secret)
                except SecretDecryptionError:
                    counts["undecryptable"] += 1
                    continue
                if rotated != device.secret:
                    TOTPDevice.objects.filter(pk=device.pk).update(secret=rotated)
                    counts["rotated"] += 1

        report = {
            "key_mode": key_mode(),
            "key_fingerprint": key_fingerprint(),
            "previous_key_configured": previous_key_configured(),
            "dry_run": not rotate,
            "devices": counts,
        }
        if options["json"]:
            self.stdout.write(json.dumps(report, indent=2))
        else:
            self.stdout.write(f"Key mode: {report['key_mode']} ({report['key_fingerprint']})")
            self.stdout.write(
                f"Previous key configured: {'yes' if report['previous_key_configured'] else 'no'}"
            )
            self.stdout.write(f"Devices: {counts['total']} ({counts['confirmed']} confirmed)")
            self.stdout.write(f"  encrypted with current key: {counts['current_key']}")
            self.stdout.write(f"  encrypted with previous key: {counts['previous_key']}")
            self.stdout.write(f"  legacy plaintext:            {counts['plaintext']}")
            self.stdout.write(f"  undecryptable:               {counts['undecryptable']}")
            if rotate:
                self.stdout.write(self.style.SUCCESS(
                    f"Re-encrypted {counts['rotated']} device(s)."
                ))
            else:
                self.stdout.write("Dry run: nothing was written. Use --rotate to re-encrypt.")

        if counts["undecryptable"]:
            self.stderr.write(self.style.ERROR(
                "Some TOTP devices cannot be decrypted with the configured keys. "
                "Restore the key that encrypted them, or reset those users' MFA."
            ))
            raise SystemExit(1)
