"""Push: `get_push_adapter()` returns the provider chosen by `PUSH_PROVIDER` (`mock` by default)."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import PushAdapter, PushResult

__all__ = ["PROVIDERS", "PushAdapter", "PushResult", "get_push_adapter"]

PROVIDERS = ("mock", "fcm")


def get_push_adapter(provider: str | None = None) -> PushAdapter:
    chosen = (provider or str(getattr(settings, "PUSH_PROVIDER", "mock"))).lower()
    if chosen == "mock":
        from .mock import MockPushAdapter

        return MockPushAdapter()
    if chosen == "fcm":
        from .fcm import FcmPushAdapter

        return FcmPushAdapter()
    raise ImproperlyConfigured(f"PUSH_PROVIDER must be one of {', '.join(PROVIDERS)}; it is '{chosen}'.")
