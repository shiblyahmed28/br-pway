"""Signed in by our own login: the website by cookie (with CSRF protection), the phone app by its access token."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.middleware.csrf import CsrfViewMiddleware, get_token
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.request import Request

from core.accounts.models import User
from core.audit.services import sessions as core_sessions

from . import services_session as sessions
from .errors import CsrfFailed, SessionEnded
from .models import LoginSession

COOKIE = "br_session"
BROWSER_COOKIE = "br_browser"
BACKGROUND_HEADER = "X-Background"  # the page asks on its own (new messages): this does not keep the session open
SAFE = ("GET", "HEAD", "OPTIONS", "TRACE")


class _Csrf(CsrfViewMiddleware):
    def _reject(self, request: HttpRequest, reason: str) -> Any:
        return reason


def check_csrf(request: HttpRequest) -> None:
    check = _Csrf(lambda _request: HttpResponse())
    check.process_request(request)
    if check.process_view(request, lambda: None, (), {}):  # type: ignore[arg-type,misc,return-value,unused-ignore]
        raise CsrfFailed()


class LoginAuthentication(BaseAuthentication):
    def authenticate(self, request: Request) -> tuple[User, dict[str, Any]] | None:
        header = get_authorization_header(request).decode("latin-1").split()
        if header:
            if len(header) != 2 or header[0].lower() != "bearer" or not header[1].startswith(sessions.ACCESS_PREFIX):
                return None  # not ours
            session = sessions.app_session(header[1])
        elif token := request.COOKIES.get(COOKIE):
            session = sessions.web_session(token, in_use=not request.headers.get(BACKGROUND_HEADER))
            if request.method in SAFE:
                get_token(request._request)  # the page always has the token its next change needs
            else:
                check_csrf(request._request)
        else:
            return None
        return admit(session, request)

    def authenticate_header(self, request: Request) -> str:
        return f'Bearer realm="{settings.KEYCLOAK_REALM}"'


def admit(session: LoginSession, request: Any) -> tuple[User, dict[str, Any]]:
    if not session.user.is_active:
        raise SessionEnded()
    claims = sessions.claims_of(session)
    core_sessions.admit(session.user, claims, request)  # refuses what "Sign out everywhere" ended
    return session.user, claims


def session_of(request: Request) -> LoginSession | None:
    """The login this request came with; None for a Keycloak sign-in (until 12.2)."""
    claims = request.auth if isinstance(request.auth, dict) else {}
    pk = claims.get("login_session")
    return LoginSession.objects.select_related("user").filter(pk=pk).first() if pk else None
