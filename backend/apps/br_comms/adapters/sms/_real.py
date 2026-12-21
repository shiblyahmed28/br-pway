"""Shared part of the real gateways: they read their keys from the environment and refuse to send without them."""

from __future__ import annotations

from typing import ClassVar

from django.conf import settings

from .base import NotConfigured, SmsAdapter, SmsResult


class KeyedSmsAdapter(SmsAdapter):
    """`required` names the Django settings (read from `.env`) that must be filled before this gateway can send."""

    required: ClassVar[tuple[str, ...]] = ("SMS_API_KEY",)
    label = ""

    def __init__(self) -> None:
        self.config = {key: str(getattr(settings, key, "") or "") for key in self.required}

    def missing(self) -> list[str]:
        return [key for key, value in self.config.items() if not value]

    def send(self, to: str, text: str, sender: str) -> SmsResult:
        missing = self.missing()
        if missing:
            raise NotConfigured(
                f"SMS_PROVIDER={self.name} ({self.label}) is not configured: set {', '.join(missing)} in .env."
            )
        return self.deliver(to, text, sender)

    def deliver(self, to: str, text: str, sender: str) -> SmsResult:
        raise NotConfigured(f"The {self.label} HTTP call is not written yet (a later prompt adds it).")
