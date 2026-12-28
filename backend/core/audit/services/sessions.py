"""API sessions and force logout.

`apps.br_login` signs people in; every request of a session passes `admit`. Ending a session writes its row and a deny
list in the shared cache, so it counts on the next request.

Two kinds of entry in the deny list: one per session, and one per user ("sessions started up to this second are dead")
for "sign out everywhere".
"""

from __future__ import annotations

import logging
import time
from collections.abc import Iterable, Mapping
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import AuthenticationFailed

from core.accounts.models import User
from core.common import events
from core.common.exceptions import PermissionDeniedError
from core.organizations import selectors as organization_selectors
from core.organizations.models import Organization

from .. import useragent
from ..context import client_info
from ..models import ApiSession, EndReason
from .log import record

logger = logging.getLogger(__name__)

SEEN_SECONDS = 60  # `last_seen_at` is written at most once a minute per session


def _sid_key(sid: str) -> str:
    return f"audit:denied_sid:{sid}"


def _user_key(external_id: str) -> str:
    return f"audit:denied_before:{external_id}"


def _seen_key(sid: str) -> str:
    return f"audit:seen_sid:{sid}"


def session_id_of(claims: Mapping[str, Any]) -> str:
    return str(claims.get("sid") or "")[:128]


def deny_sessions(sids: Iterable[str]) -> None:
    for sid in sids:
        cache.set(_sid_key(sid), 1, settings.SESSION_DENY_SECONDS)


def deny_tokens_issued_until_now(user: User) -> None:
    cache.set(_user_key(user.external_id), int(time.time()), settings.SESSION_DENY_SECONDS)


def _ended() -> AuthenticationFailed:
    return AuthenticationFailed("This session has been ended. Sign in again.")


def admit(user: User, claims: Mapping[str, Any], request: Any) -> None:
    """Called by the authentication class for every valid token of an active user. Raises `AuthenticationFailed` for a
    token of an ended session; otherwise keeps the session's row up to date (throttled)."""
    sid = session_id_of(claims)
    user_key = _user_key(user.external_id)
    denied = cache.get_many([user_key, *([_sid_key(sid)] if sid else [])])
    if sid and _sid_key(sid) in denied:
        raise _ended()
    if user_key in denied:
        issued_at = claims.get("iat")
        if not isinstance(issued_at, (int, float)) or issued_at <= denied[user_key]:
            raise _ended()
    if not sid or not cache.add(_seen_key(sid), 1, SEEN_SECONDS):
        return

    now = timezone.now()
    client = client_info(request)
    session, created = ApiSession.objects.get_or_create(
        session_key=sid,
        defaults={
            "user": user,
            "started_at": now,
            "last_seen_at": now,
            "ip": client.ip,
            "user_agent": client.user_agent,
        },
    )
    if created:
        _announce_new_device(session)
        return
    if session.ended_at is not None:  # the deny entry was lost (cache flush): the row is the durable record
        deny_sessions([sid])
        cache.delete(_seen_key(sid))
        raise _ended()
    ApiSession.objects.filter(pk=session.pk, ended_at__isnull=True).update(
        last_seen_at=now, ip=client.ip, user_agent=client.user_agent
    )


def _announce_new_device(session: ApiSession) -> None:
    """Publish `audit.login.new_device` when the person has signed in before, but never with this browser and system.
    It is addressed to the person's default organization, whose rules decide how they are told."""
    if not session.user_agent:
        return
    agent = useragent.parse(session.user_agent)
    earlier = list(
        ApiSession.objects.filter(user_id=session.user_id)
        .exclude(pk=session.pk)
        .exclude(user_agent="")
        .values_list("user_agent", flat=True)
        .distinct()[:200]
    )
    if not earlier or any(useragent.parse(value) == agent for value in earlier):
        return
    membership = organization_selectors.default_membership(session.user)
    if membership is None:
        return
    events.publish(
        "audit.login.new_device",
        organization_id=membership.organization_id,
        user_id=session.user_id,
        session_id=session.pk,
    )


def _guard(actor: User, organization: Organization, target: User) -> None:
    """Signing somebody out is managing that person: the same rules as editing or deactivating them (phase 1 B2)."""
    from core.accounts import services as account_services

    if target.is_super_admin and not actor.is_super_admin:
        raise PermissionDeniedError()
    account_services.guard_identity_write(actor, organization, target)


def _end_one(actor: User, session: ApiSession, reason: str, action: str, organization: Organization | None) -> None:
    from core.accounts import services as account_services

    sid = session.session_key
    deny_sessions([sid])
    with transaction.atomic():
        ended = ApiSession.objects.filter(pk=session.pk, ended_at__isnull=True).update(
            ended_at=timezone.now(), end_reason=reason
        )
        if ended:
            record(
                actor, action, session, {"user": session.user_id},
                organization=organization, org_unit_id=account_services.unit_of(session.user),
            )  # fmt: skip


def force_logout_session(actor: User, organization: Organization, session: ApiSession) -> None:
    """End one session of somebody else (or of the actor). Safe to repeat."""
    _guard(actor, organization, session.user)
    _end_one(actor, session, EndReason.FORCED, "audit.session.force_logout", organization)


def end_own_session(user: User, session: ApiSession) -> None:
    """A person ends one of their own sessions. The caller has already checked that `session` is theirs."""
    _end_one(user, session, EndReason.LOGOUT, "audit.session.ended", None)


def end_sessions(target: User) -> int:
    """End everything `target` is signed in with. The caller has checked who may do this and writes the audit log."""
    deny_tokens_issued_until_now(target)
    open_sessions = ApiSession.objects.filter(user=target, ended_at__isnull=True)
    deny_sessions(list(open_sessions.values_list("session_key", flat=True)))
    return open_sessions.update(ended_at=timezone.now(), end_reason=EndReason.FORCED)


def force_logout_user(actor: User, organization: Organization, target: User) -> None:
    """End every session of `target`."""
    from core.accounts import services as account_services

    _guard(actor, organization, target)
    with transaction.atomic():
        count = end_sessions(target)
        record(
            actor, "audit.user.force_logout", target, {"sessions_ended": count},
            organization=organization, org_unit_id=account_services.unit_of(target),
        )  # fmt: skip
