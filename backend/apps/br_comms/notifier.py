"""The real set-password notifier (replaces the 1.4 logging stand-in, D-BR-018/D-BR-006): the link goes to the person by
the channel the OTP settings give them. The page behind the link asks for a code before the password is set."""

from __future__ import annotations

import logging
from typing import Any

from django.conf import settings

from apps.br_org.notifiers import SetPasswordNotifier
from core.accounts.models import User

from . import otp, otp_messages, services
from .errors import OtpUnreachable
from .models import EmailStatus

logger = logging.getLogger(__name__)


class OtpSetPasswordNotifier(SetPasswordNotifier):
    def send(self, *, user: User, employee: Any, link: str) -> None:
        contacts = otp.contacts_of(user)
        channels = otp.resolve_channels(contacts, user=user)  # raises OtpUnreachable: the caller reports "not sent"
        absolute = str(settings.BR_PUBLIC_URL).rstrip(
            "/"
        )  # the sign-in page; `link` (set-password page) waits for UPSTREAM-002
        language = otp.language_of(user)
        delivered = False
        if "email" in channels:
            subject, body = otp_messages.link_email(absolute, language)
            delivered |= (
                services.send_email(contacts.email, subject, body, urgent=True, sensitive=True).status
                == EmailStatus.SENT
            )
        if "sms" in channels:
            try:
                result = services.send_sms(contacts.mobile, otp_messages.link_sms(absolute, language), sensitive=True)
                delivered |= result.status != "FAILED"
            except Exception:  # an unconfigured gateway must not hide that the e-mail went
                logger.warning("set-password sms not sent for %s", user.username, exc_info=True)
        if not delivered:
            raise OtpUnreachable()
