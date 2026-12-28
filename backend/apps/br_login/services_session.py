"""Signed-in browsers and phones: start, check, renew, end.

Website: a random token in an HttpOnly cookie; the session ends after 30 minutes without use. Phone: an access token
for 10 minutes and a refresh token that works once and only on its own phone. The rows in core's list of sessions are
kept in step, so "My sessions" and "Sign out everywhere" see both kinds.
"""

from __future__ import annotations

import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from django.conf import settings
from django.core import signing
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from apps.br_org import services as org_services
from core.accounts.models import User
from core.audit import services as audit
from core.audit.context import ClientInfo
from core.audit.models import ApiSession, EndReason
from core.audit.services import sessions as core_sessions
from core.settings_registry import selectors as settings_selectors

from .errors import SessionEnded
from .models import Kind, LoginSession, RefreshToken, RememberedBrowser, SessionEnd
from .services_guard import digest, rule
from .services_password import is_admin

logger = logging.getLogger(__name__)

ACCESS_MINUTES = 10
ACCESS_PREFIX = "bra_"  # tells our access token from a Keycloak one (until 12.2)
SEEN_SECONDS = 60  # `last_seen_at` is written at most once a minute
BROWSER_SALT = "br_login.browser"


@dataclass(frozen=True)
class AppTokens:
    session: LoginSession
    access: str
    refresh: str


def organization_or_none() -> Any:
    try:
        return org_services.br_organization()
    except ImproperlyConfigured:
        return None


def log(actor: User | None, action: str, obj: Any, **changes: Any) -> None:
    audit.record(actor, f"br_login.{action}", obj, changes, organization=organization_or_none())


def claims_of(session: LoginSession) -> dict[str, Any]:
    """What core's session list reads from a sign-in."""
    return {
        "sid": str(session.pk), "sub": session.user.keycloak_sub, "iat": int(session.started_at.timestamp()),
        "login_session": str(session.pk),
    }  # fmt: skip


def _start(user: User, kind: str, client: ClientInfo, now: datetime, **values: Any) -> LoginSession:
    # the id is made here: the row is used before it is read back
    session = LoginSession.objects.create(
        id=uuid.uuid4(), user=user, kind=kind, ip=client.ip, user_agent=client.user_agent, started_at=now,
        last_seen_at=now, **values,
    )  # fmt: skip
    User.objects.filter(pk=user.pk).update(last_login_at=now)
    log(user, "login", session, kind=kind)
    return session


# ---------------------------------------------------------------- website
def start_web(user: User, client: ClientInfo) -> tuple[LoginSession, str]:
    token = secrets.token_urlsafe(32)
    return _start(user, Kind.WEB, client, timezone.now(), token_hash=digest(token)), token


def web_session(token: str, *, in_use: bool = True) -> LoginSession:
    """The session of a cookie. `in_use` is false for requests the page makes on its own: they do not keep it open."""
    session = LoginSession.objects.select_related("user").filter(token_hash=digest(token), kind=Kind.WEB).first()
    if session is None or session.ended_at is not None:
        raise SessionEnded()
    now = timezone.now()
    if now - session.last_seen_at > timedelta(seconds=settings.SESSION_IDLE_SECONDS):
        end(session, SessionEnd.IDLE)
        raise SessionEnded()
    if now - session.started_at > timedelta(seconds=settings.SESSION_DENY_SECONDS):
        end(session, SessionEnd.EXPIRED)
        raise SessionEnded()
    if in_use and now - session.last_seen_at > timedelta(seconds=SEEN_SECONDS):
        LoginSession.objects.filter(pk=session.pk, ended_at__isnull=True).update(last_seen_at=now)
    return session


# ---------------------------------------------------------------- phone app
def _access() -> tuple[str, datetime]:
    return ACCESS_PREFIX + secrets.token_urlsafe(32), timezone.now() + timedelta(minutes=ACCESS_MINUTES)


def _refresh_for(session: LoginSession) -> str:
    token = secrets.token_urlsafe(48)
    RefreshToken.objects.create(session=session, token_hash=digest(token))
    return token


def start_app(user: User, client: ClientInfo, device_id: str, device_name: str) -> AppTokens:
    """A phone holds one login: a new one on the same phone replaces the old one."""
    with transaction.atomic():
        device = digest(f"device:{device_id}")
        for old in LoginSession.objects.filter(user=user, kind=Kind.APP, device_hash=device, ended_at__isnull=True):
            end(old, SessionEnd.LOGOUT)
        access, until = _access()
        session = _start(
            user, Kind.APP, client, timezone.now(), token_hash=digest(access), token_expires_at=until,
            device_hash=device, device_name=device_name[:100],
        )  # fmt: skip
        return AppTokens(session, access, _refresh_for(session))


def app_session(token: str) -> LoginSession:
    session = LoginSession.objects.select_related("user").filter(token_hash=digest(token), kind=Kind.APP).first()
    now = timezone.now()
    if session is None or session.ended_at is not None or not session.token_expires_at:
        raise SessionEnded()
    if session.token_expires_at <= now:
        raise SessionEnded("The access token is too old. Renew it.", code="token_expired")
    if now - session.last_seen_at > timedelta(seconds=SEEN_SECONDS):
        LoginSession.objects.filter(pk=session.pk, ended_at__isnull=True).update(last_seen_at=now)
    return session


def renew(refresh_token: str, device_id: str) -> AppTokens:
    """New tokens for a phone. An old refresh token, or one shown by another phone, ends the login of that phone."""
    tokens: AppTokens | None = None
    with transaction.atomic():  # nothing raises in here: what is ended stays ended
        row = RefreshToken.objects.filter(token_hash=digest(refresh_token)).first()
        session = (
            LoginSession.objects.select_for_update(of=("self",)).select_related("user").get(pk=row.session_id)
            if row
            else None
        )
        if row is not None and session is not None and session.ended_at is None:
            row.refresh_from_db()  # another request may have used it while we waited for the lock
            too_old = timezone.now() - session.started_at > timedelta(days=rule("br.login.phone_days"))
            core_ended = ApiSession.objects.filter(keycloak_session_id=str(session.pk), ended_at__isnull=False).exists()
            if row.used_at is not None or session.device_hash != digest(f"device:{device_id}"):
                end(session, SessionEnd.STOLEN)
                logger.warning(
                    "login: a refresh token was used again or on another phone", extra={"id": str(session.pk)}
                )
            elif too_old or core_ended or not session.user.is_active:
                end(session, SessionEnd.EXPIRED)
            else:
                row.used_at = timezone.now()
                row.save(update_fields=["used_at"])
                access, until = _access()
                session.token_hash, session.token_expires_at = digest(access), until
                session.last_seen_at = timezone.now()
                session.save(update_fields=["token_hash", "token_expires_at", "last_seen_at"])
                tokens = AppTokens(session, access, _refresh_for(session))
    if tokens is None:
        raise SessionEnded()
    return tokens


# ---------------------------------------------------------------- ending
def end(session: LoginSession, reason: str, *, actor: User | None = None) -> bool:
    now = timezone.now()
    if not LoginSession.objects.filter(pk=session.pk, ended_at__isnull=True).update(ended_at=now, end_reason=reason):
        return False
    core_sessions.deny_sessions([str(session.pk)])
    ApiSession.objects.filter(keycloak_session_id=str(session.pk), ended_at__isnull=True).update(
        ended_at=now, end_reason=EndReason.LOGOUT if reason == SessionEnd.LOGOUT else EndReason.EXPIRED
    )
    log(actor or session.user, "session_ended", session, reason=str(reason), kind=session.kind)
    return True


def end_all(user: User, reason: str, *, keep: LoginSession | None = None) -> int:
    """End every browser and phone of the person and forget the remembered browsers."""
    rows = LoginSession.objects.filter(user=user, ended_at__isnull=True)
    if keep is not None:
        rows = rows.exclude(pk=keep.pk)
    RememberedBrowser.objects.filter(user=user, ended_at__isnull=True).update(ended_at=timezone.now())
    return sum(end(row, reason) for row in rows)


# ---------------------------------------------------------------- "Remember this computer"
def remembers_browsers(user: User) -> bool:
    """The Admin needs the code every time, whatever the setting says."""
    mode = settings_selectors.get("br.login.web_otp", org=org_services.br_organization())
    return mode == "new_browser" and not is_admin(user)


def remember_browser(user: User) -> str:
    row = RememberedBrowser.objects.create(id=uuid.uuid4(), user=user, remembered_at=timezone.now())
    log(user, "browser_remembered", row)
    return signing.dumps({"b": str(row.pk), "u": str(user.pk)}, salt=BROWSER_SALT)


def is_remembered(user: User, cookie: str) -> bool:
    if not cookie or not remembers_browsers(user):
        return False
    try:
        data = signing.loads(cookie, salt=BROWSER_SALT)
        browser, owner = uuid.UUID(data["b"]), data["u"]
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return False
    since = timezone.now() - timedelta(days=rule("br.login.browser_days"))
    return (
        owner == str(user.pk)
        and RememberedBrowser.objects.filter(
            pk=browser, user=user, ended_at__isnull=True, remembered_at__gt=since
        ).exists()
    )
