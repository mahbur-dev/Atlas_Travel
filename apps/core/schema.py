"""OpenAPI authentication schemes for the custom API auth classes."""
from __future__ import annotations

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class AtlasTokenScheme(OpenApiAuthenticationExtension):
    target_class = "apps.core.authentication.AtlasTokenAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "Atlas signed token",
            "description": "Access token from POST /api/v1/auth/login/.",
        }


class SameOriginSessionScheme(OpenApiAuthenticationExtension):
    target_class = "apps.core.authentication.SameOriginSessionAuthentication"
    name = "cookieAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "apiKey",
            "in": "cookie",
            "name": "sessionid",
            "description": (
                "Same-origin Django session only; CSRF is enforced and a "
                "cross-origin session mutation is refused."
            ),
        }
