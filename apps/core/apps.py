from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    label = "core"
    verbose_name = "Core"

    def ready(self):
        # Importing registers the OpenAPI security schemes with drf-spectacular.
        from . import schema  # noqa: F401
        # Catalogue cache invalidation signals (WP-05.7).
        from . import signals  # noqa: F401
