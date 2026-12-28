from __future__ import annotations

from collections import Counter
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils import timezone

from apps.br_org.models import Employee
from apps.br_org.phone import normalise_mobile
from apps.br_org.services import SYSTEM_SUB
from core.accounts.models import User
from core.audit import useragent

from .models import Kind, LoginAccount, LoginSession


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


def people_without_number() -> list[tuple[str, str, str]]:
    """(user name, number, problem) of each active person whose number is `missing`, `not valid` or `used twice`."""
    staff = dict(Employee.objects.filter(user__isnull=False, is_active=True).values_list("user_id", "mobile"))
    own = dict(LoginAccount.objects.exclude(mobile=None).values_list("user_id", "mobile"))
    people = User.objects.filter(is_active=True).exclude(external_id=SYSTEM_SUB).order_by("username")
    numbers = [(user.username, staff.get(user.pk) or own.get(user.pk) or "") for user in people]
    times = Counter(mobile for _, mobile in numbers if mobile)
    rows: list[tuple[str, str, str]] = []
    for username, mobile in numbers:
        if not mobile:
            rows.append((username, mobile, "missing"))
        elif normalise_mobile(mobile) != mobile:
            rows.append((username, mobile, "not valid"))
        elif times[mobile] > 1:
            rows.append((username, mobile, "used twice"))
    return rows
