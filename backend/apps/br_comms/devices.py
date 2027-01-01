"""The phones of the app, and the push messages to them (9.2, 14.5)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db.models import QuerySet
from django.utils import timezone

from core.accounts.models import User

from .adapters.push import get_push_adapter
from .models import PushDevice

# The app reports in when it opens, and asks for a login every 30 days (docs/WORKFLOW.md). A phone that was silent for
# twice that time no longer counts as "has the app".
ACTIVE_DAYS = 60


def register(user: User, token: str, platform: str = "") -> PushDevice:
    """Remember the phone; a phone that changes hands moves to the person now signed in."""
    device, _ = PushDevice.objects.update_or_create(
        token=token, defaults={"user": user, "platform": platform, "last_seen_at": timezone.now()}
    )
    return device


def forget(user: User, token: str) -> None:
    PushDevice.objects.filter(user=user, token=token).delete()


def active() -> QuerySet[PushDevice]:
    return PushDevice.objects.filter(
        last_seen_at__gte=timezone.now() - timedelta(days=ACTIVE_DAYS), user__is_active=True
    )


def push_works() -> bool:
    """Can a push reach a phone? Not without keys, and not while push is a mock beside a real SMS gateway: people with
    the app would then get neither."""
    if get_push_adapter().missing():
        return False
    real_sms = str(getattr(settings, "SMS_PROVIDER", "mock")).lower() != "mock"
    return not (get_push_adapter().name == "mock" and real_sms)


def with_app(users: Iterable[User]) -> set[uuid.UUID]:
    """Who of these people has the app on a phone that push can reach."""
    if not push_works():
        return set()
    return set(active().filter(user__in=[u.pk for u in users]).values_list("user_id", flat=True))


@dataclass(frozen=True)
class Outcome:
    sent: int = 0
    phones: int = 0  # the phones that are still there after this message
    retry: bool = False
    error: str = ""


def send(user_id: uuid.UUID, title: str, body: str, data: Mapping[str, str]) -> Outcome:
    """One message to every phone of a person. A phone the provider does not know any more is forgotten.
    Raises `NotConfigured` when the keys are missing."""
    adapter = get_push_adapter()
    sent, phones, retry, error = 0, 0, False, ""
    for device in active().filter(user_id=user_id):
        result = adapter.send(device.token, title, body, data)
        if result.dead:
            PushDevice.objects.filter(pk=device.pk, token=device.token).delete()
            continue
        phones += 1
        if result.status == "FAILED":
            retry, error = retry or result.retry, result.error
        else:
            sent += 1
    return Outcome(sent, phones, retry and not sent, error)
