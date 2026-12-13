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
        # Enforce must-change-password policy on every API view, including those
        # that declare their own permission_classes.
        from rest_framework.views import APIView

        from .permissions import MustChangePasswordPermission

        original = APIView.get_permissions

        def get_permissions(self):
            permissions = list(original(self))
            if not any(isinstance(p, MustChangePasswordPermission) for p in permissions):
                permissions.append(MustChangePasswordPermission())
            return permissions

        APIView.get_permissions = get_permissions
