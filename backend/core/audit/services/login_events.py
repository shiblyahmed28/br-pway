"""The login history: one line for each login, failure and logout."""

from __future__ import annotations

import uuid

from django.utils import timezone

from core.accounts.models import User

from .. import geo, useragent
from ..context import ClientInfo
from ..models import LoginEvent


def add(event_type: str, *, user: User | None, client: ClientInfo, session_id: str = "") -> None:
    """One line of login history from our own login. An unknown number leaves no name."""
    agent = useragent.parse(client.user_agent)
    with geo.lookups() as locate:
        country, city = locate(client.ip)
    LoginEvent.objects.create(
        user=user, username_attempted=user.username if user else "", event_type=event_type,
        event_id=str(uuid.uuid4()), session_key=session_id, ip=client.ip,
        user_agent=client.user_agent, browser=agent.browser, os=agent.os, device=agent.device,
        geo_country=country, geo_city=city, at=timezone.now(),
    )  # fmt: skip
