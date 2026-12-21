"""The OTP gate (D-BR-006): Keycloak has checked the password; before the API serves anything, the session must also
have passed the one-time code, when the setting `br.otp.login_enabled` is on. It sits in the authentication class, so
every API view (core's too) is behind it without editing core. A gated request gets 403 `otp_required` (not 401: the
web client signs the user out on a 401).
"""

from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from rest_framework.request import Request

from core.accounts.authentication import KeycloakJWTAuthentication
from core.accounts.models import User
from core.audit.services import sessions

from . import otp
from .errors import OtpRequired

logger = logging.getLogger(__name__)

EXEMPT_PREFIXES = ("/api/v1/br/otp/send/", "/api/v1/br/otp/verify/", "/api/v1/br/auth/")
EXEMPT_PATHS = ("/api/v1/br/config/",)


def session_key(claims: dict[str, Any]) -> str:
    """What names one sign-in: Keycloak's session id, else the token id, else the person."""
    return sessions.session_id_of(claims) or str(claims.get("jti") or "") or str(claims.get("sub") or "")


def gate_closed_for(request: Request, user: User, claims: dict[str, Any]) -> bool:
    """True when this request must be refused until the person enters a code."""
    if not getattr(settings, "BR_OTP_GATE", True):
        return False
    path = request.path
    if path in EXEMPT_PATHS or path.startswith(EXEMPT_PREFIXES):
        return False
    try:
        if not otp.enabled("LOGIN"):
            return False
    except ImproperlyConfigured:  # the BR organization is not set up yet (`br_setup` has not run)
        return False
    return not otp.session_valid(user, session_key(claims))


class OtpGatedAuthentication(KeycloakJWTAuthentication):
    def authenticate(self, request: Request) -> tuple[User, dict[str, Any]] | None:
        result = super().authenticate(request)
        if result is not None and gate_closed_for(request, *result):
            raise OtpRequired()
        return result
