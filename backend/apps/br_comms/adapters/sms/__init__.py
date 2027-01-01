"""SMS: `get_sms_adapter()` returns the provider chosen by `SMS_PROVIDER` (`mock` by default)."""

from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import SmsAdapter, SmsResult, count_segments

__all__ = ["PROVIDERS", "SmsAdapter", "SmsResult", "count_segments", "get_sms_adapter"]

PROVIDERS = ("mock", "cloudxino")


def get_sms_adapter(provider: str | None = None) -> SmsAdapter:
    chosen = (provider or str(getattr(settings, "SMS_PROVIDER", "mock"))).lower()
    if chosen == "mock":
        from .mock import MockSmsAdapter

        return MockSmsAdapter()
    if chosen == "cloudxino":
        from .cloudxino import CloudXinoSmsAdapter

        return CloudXinoSmsAdapter()
    raise ImproperlyConfigured(f"SMS_PROVIDER must be one of {', '.join(PROVIDERS)}; it is '{chosen}'.")
