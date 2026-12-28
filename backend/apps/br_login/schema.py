"""Tells the API schema generator how our own login signs a request in."""

from __future__ import annotations

from typing import Any

from drf_spectacular.extensions import OpenApiAuthenticationExtension

from .authentication import COOKIE


class LoginAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "apps.br_login.authentication.LoginAuthentication"
    name = ["webSession", "appToken"]

    def get_security_definition(self, auto_schema: Any) -> list[dict[str, Any]]:
        return [{"type": "apiKey", "in": "cookie", "name": COOKIE}, {"type": "http", "scheme": "bearer"}]
