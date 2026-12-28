"""How tests sign in: a header that names the person and the session. Only `config.settings.test` knows this class; the
real cookie and tokens are tested in `apps/br_login/tests`."""

from __future__ import annotations

import base64
import json
import time
from typing import Any

from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request

from core.accounts.models import User
from core.audit.services import sessions


def token_for(user: User, **claims: Any) -> str:
    """`claims`: a session to track (`sid`) or another start of it (`iat`)."""
    body = {"sub": user.external_id, "iat": int(time.time()), **claims}
    return base64.urlsafe_b64encode(json.dumps(body).encode()).decode()


def header_for(user: User, **claims: Any) -> str:
    return f"Test {token_for(user, **claims)}"


class HeaderAuthentication(BaseAuthentication):
    def authenticate(self, request: Request) -> tuple[User, dict[str, Any]] | None:
        parts = get_authorization_header(request).split()
        if len(parts) != 2 or parts[0] != b"Test":
            return None
        claims = json.loads(base64.urlsafe_b64decode(parts[1]))
        user = User.objects.filter(external_id=claims["sub"], is_active=True).first()
        if user is None:
            raise AuthenticationFailed()
        sessions.admit(user, claims, request)
        return user, claims

    def authenticate_header(self, request: Request) -> str:
        return "Test"
