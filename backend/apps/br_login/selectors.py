from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils import timezone

from core.accounts.models import User
from core.audit import useragent

from .models import Kind, LoginSession


def open_sessions(user: User) -> QuerySet[LoginSession]:
    """The browsers and phones the person is signed in with now."""
    idle = timezone.now() - timedelta(seconds=settings.SESSION_IDLE_SECONDS)
    return LoginSession.objects.filter(user=user, ended_at__isnull=True).filter(
        Q(kind=Kind.APP) | Q(last_seen_at__gte=idle)
    )


def devices(user: User, current: LoginSession | None) -> list[dict[str, Any]]:
    rows = []
    for s in open_sessions(user):
        agent = useragent.parse(s.user_agent)
        rows.append(
            {
                "id": s.pk, "kind": s.kind, "ip": s.ip, "started_at": s.started_at, "last_seen_at": s.last_seen_at,
                "name": s.device_name or " · ".join(x for x in (agent.browser, agent.os) if x),
                "current": current is not None and s.pk == current.pk,
            }
        )  # fmt: skip
    return rows
