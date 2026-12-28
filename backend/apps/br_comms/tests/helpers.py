"""Shared builders for the OTP tests."""

from __future__ import annotations

import itertools
import re

from django.core import mail
from django.core.cache import cache

from apps.br_comms import otp
from apps.br_comms.models import SmsOutbox
from apps.br_org.models import Designation, Employee, Office
from core.accounts.adapters.keycloak_admin import MockKeycloakAdmin
from core.accounts.models import User
from core.settings_registry import services as settings_services
from core.settings_registry.registry import Level

_n = itertools.count(1)


def make_person(org, *, email: str | None = None, mobile: str | None = "", username: str | None = None) -> User:
    """A person with a login: a user plus the employee record that holds the mobile number."""
    n = next(_n)
    username = username or f"otp{n}"
    user = User.objects.create(
        keycloak_sub=f"sub-otp-{n}", username=username, email=email if email is not None else f"{username}@example.test"
    )
    MockKeycloakAdmin.accounts[user.keycloak_sub] = {  # core's mock refuses a password for an id it does not know
        "username": username, "email": user.email, "first_name": "", "last_name": "", "enabled": True,
        "temporary": False, "sessions": 0,
    }  # fmt: skip
    if mobile:
        office = Office.objects.get(organization=org, key="SSAE/WAY-CML")
        designation = Designation.objects.get(organization=org, code="OPERATOR")
        Employee.objects.create(
            organization=org, name_bn="ক", name_en=username, designation=designation, office=office,
            mobile=mobile, user=user, staff_type="OPERATOR",
        )  # fmt: skip
    return user


def set_setting(org, key: str, value) -> None:
    boss, _ = User.objects.get_or_create(
        keycloak_sub="sub-otp-boss", defaults={"username": "otp-boss", "is_super_admin": True}
    )
    settings_services.change_setting(boss, org, key, Level.ORGANIZATION, value, "test")


def last_code() -> str:
    """The six digits in the newest e-mail or mock SMS."""
    if mail.outbox:
        found = re.search(r"\b(\d{6})\b", str(mail.outbox[-1].body))
    else:
        found = re.search(r"\b(\d{6})\b", str(SmsOutbox.objects.latest("created_at").text))
    assert found is not None
    return found.group(1)


def forget_cooldown(user: User) -> None:
    cache.delete(f"br-otp:cool:{otp._hmac(f'user:{user.pk}')}")
