from django.apps import AppConfig
from django.core.exceptions import ImproperlyConfigured


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    label = "accounts"

    def ready(self) -> None:
        """Validate TOTP key material at startup (SECURITY.md §3).

        A malformed or missing key must fail the process start, not the first
        staff login. No database or network access happens here.
        """
        from .crypto import validate_key_material

        try:
            validate_key_material()
        except ImproperlyConfigured:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            raise ImproperlyConfigured(f"TOTP encryption configuration is invalid: {exc}") from exc
