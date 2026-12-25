"""Phones registered for push messages (9.2). Only stored: a push provider is not connected."""

from __future__ import annotations

from django.utils import timezone

from core.accounts.models import User

from .models import PushDevice


def register(user: User, token: str, platform: str = "") -> PushDevice:
    """Remember the phone; a phone that changes hands moves to the person now signed in."""
    device, _ = PushDevice.objects.update_or_create(
        token=token, defaults={"user": user, "platform": platform, "last_seen_at": timezone.now()}
    )
    return device


def forget(user: User, token: str) -> None:
    PushDevice.objects.filter(user=user, token=token).delete()
