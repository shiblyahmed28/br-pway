"""Shared steps of the login tests."""

from __future__ import annotations

import re
from datetime import timedelta
from itertools import count

from django.core.cache import cache
from rest_framework.test import APIClient

from apps.br_comms.models import SmsOutbox
from apps.br_comms.tests.helpers import make_person, set_setting
from apps.br_login import services_password as passwords
from apps.br_login.models import LoginGuard, LoginSession, LoginTicket
from core.organizations.tests.factories import make_member

A = "/api/v1/auth/"
PASSWORD = "rail-7-sleeper"
_n = count(900_010)


def person(org, *, password: str = PASSWORD, email: str = ""):
    """(user, number as typed). They get their codes by SMS."""
    set_setting(org, "br.otp.channel", "sms")
    typed = f"01730{next(_n)}"
    user = make_person(org, email=email, mobile="+88" + typed)
    make_member(user, org)
    if password:
        passwords.store(user, password)
    return user, typed


def browser(**kwargs) -> APIClient:
    return APIClient(raise_request_exception=False, **kwargs)


def post(client, path, **body):
    return client.post(A + path, body, format="json")


def last_sms() -> str:
    """The newest code. By id: inside a test every row has the same `created_at`."""
    for text in SmsOutbox.objects.order_by("-id").values_list("text", flat=True):
        if found := re.search(r"\b(\d{6})\b", text):
            return found.group(1)
    raise AssertionError("no code was sent")


def later(**ago) -> None:
    """Time passes for everything the login wrote."""
    gap = timedelta(**ago)
    for model, fields in (
        (LoginGuard, ("last_try_at", "locked_until")),
        (LoginTicket, ("expires_at", "code_expires_at")),
        (LoginSession, ("started_at", "last_seen_at", "token_expires_at")),
    ):
        for row in model.objects.all():
            for name in fields:
                if getattr(row, name):
                    setattr(row, name, getattr(row, name) - gap)
            row.save()
    cache.clear()


def no_wait() -> None:
    cache.clear()


def wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def signed_in(number: str, *, client=None, password: str = PASSWORD, **confirm):
    """A browser that went through number, password and code."""
    client = client or browser()
    no_wait()
    ticket = post(client, "login/", mobile=number, password=password).json()["ticket"]
    done = post(client, "code/confirm/", ticket=ticket, code=last_sms(), **confirm)
    assert done.status_code == 200 and done.json() == {"next": "done"}, done.json()
    return client


def phone(number: str, device: str = "phone-1"):
    client = browser()
    no_wait()
    ticket = post(client, "code/", mobile=number, flow="APP").json()["ticket"]
    done = post(client, "code/confirm/", ticket=ticket, code=last_sms(), device_id=device, device_name="Nokia G21")
    assert done.status_code == 200, done.json()
    return done.json()


def bearer(token: str) -> APIClient:
    client = browser()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return client
