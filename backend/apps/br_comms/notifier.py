"""Tells a person about the login by the channel the settings give them (e-mail, SMS or both)."""

from __future__ import annotations

import logging
from typing import Any

from django.conf import settings

from apps.br_org.notifiers import LoginNotifier
from core.accounts.models import User

from . import otp, otp_messages, services
from .errors import OtpUnreachable
from .models import EmailStatus

logger = logging.getLogger(__name__)


class MessageLoginNotifier(LoginNotifier):
    def send(self, *, user: User, employee: Any, link: str) -> None:
        contacts = otp.contacts_of(user)
        channels = otp.resolve_channels(contacts, user=user)  # raises OtpUnreachable: the caller reports "not sent"
        site = str(settings.BR_PUBLIC_URL).rstrip("/")
        language = otp.language_of(user)
        delivered = False
        if "email" in channels:
            subject, body = otp_messages.link_email(f"{site}{link}", language)
            delivered |= (
                services.send_email(contacts.email, subject, body, urgent=True, sensitive=False).status
                == EmailStatus.SENT
            )
        if "sms" in channels:
            try:
                text = otp_messages.link_sms(f"{site}{link}", language)
                result = services.send_sms(contacts.mobile, text, sensitive=False, urgent=True)
                delivered |= result.status != "FAILED"
            except Exception:  # an unconfigured gateway must not hide that the e-mail went
                logger.warning("login sms not sent for %s", user.username, exc_info=True)
        if not delivered:
            raise OtpUnreachable()
