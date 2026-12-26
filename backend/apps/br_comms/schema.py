"""Tells the API schema generator what the OTP-gated sign-in is: a Keycloak bearer token, like core's own class."""

from __future__ import annotations

from typing import Any

from drf_spectacular.extensions import OpenApiAuthenticationExtension


class OtpGatedAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "apps.br_comms.authentication.OtpGatedAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema: Any) -> dict[str, Any]:
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}
