"""E-mail transport through Django's mail layer. `EMAIL_MODE` picks the server: `mailpit` (dev: host `mailpit`, port
1025, no TLS) or `gmail` (host, port, TLS and the app password come from the environment, D-BR-007)."""

from __future__ import annotations

import base64
from collections.abc import Sequence
from dataclasses import dataclass
from email.utils import make_msgid
from typing import Any

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection

from . import NotConfigured

MODES = ("mailpit", "gmail")
# (file name, content type, content bytes)
Attachment = tuple[str, str, bytes]


@dataclass(frozen=True)
class EmailResult:
    message_id: str
    mode: str


def encode_attachments(attachments: Sequence[Attachment]) -> list[list[str]]:
    """Attachments as JSON-safe lists, for a mail that waits in the queue."""
    return [[name, kind, base64.b64encode(data).decode("ascii")] for name, kind, data in attachments]


def decode_attachments(stored: Sequence[Sequence[str]]) -> list[Attachment]:
    return [(name, kind, base64.b64decode(data)) for name, kind, data in stored]


class EmailAdapter:
    """`send(to, subject, text, html=None, attachments=[])`. Raises `NotConfigured` for an unusable mode and lets the
    transport's own errors (OSError, SMTPException) through; the service turns them into a FAILED row."""

    def __init__(self, mode: str | None = None) -> None:
        self.mode = (mode or str(getattr(settings, "EMAIL_MODE", "mailpit"))).lower()
        if self.mode not in MODES:
            raise NotConfigured(f"EMAIL_MODE must be one of {', '.join(MODES)}; it is '{self.mode}'.")

    def connection_options(self) -> dict[str, Any]:
        if self.mode == "mailpit":
            return {
                "host": str(getattr(settings, "BR_MAILPIT_HOST", "mailpit")),
                "port": int(getattr(settings, "BR_MAILPIT_PORT", 1025)),
                "username": "",
                "password": "",
                "use_tls": False,
                "use_ssl": False,
            }
        user, password = str(settings.EMAIL_HOST_USER), str(settings.EMAIL_HOST_PASSWORD)
        if not user or not password:
            raise NotConfigured("EMAIL_MODE=gmail needs EMAIL_HOST_USER and EMAIL_HOST_PASSWORD (an app password).")
        return {
            "host": str(settings.EMAIL_HOST),
            "port": int(settings.EMAIL_PORT),
            "username": user,
            "password": password,
            "use_tls": bool(settings.EMAIL_USE_TLS),
        }

    def send(
        self,
        to: str,
        subject: str,
        text: str,
        html: str | None = None,
        attachments: Sequence[Attachment] = (),
    ) -> EmailResult:
        connection = get_connection(timeout=int(getattr(settings, "EMAIL_TIMEOUT", 10)), **self.connection_options())
        message = EmailMultiAlternatives(
            subject=subject, body=text, from_email=settings.DEFAULT_FROM_EMAIL, to=[to], connection=connection
        )
        message_id = make_msgid()
        message.extra_headers["Message-ID"] = message_id
        if html:
            message.attach_alternative(html, "text/html")
        for name, kind, data in attachments:
            message.attach(name, data, kind)
        message.send(fail_silently=False)
        return EmailResult(message_id=message_id, mode=self.mode)
