"""br_comms: business logic (writes). Views and serializers stay thin."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from datetime import timedelta
from typing import Any

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from apps.br_org import br_profile
from apps.br_org import services as org_services
from apps.br_org.phone import international, normalise_mobile
from core.common import events
from core.common.exceptions import ValidationFailed
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import devices
from .adapters import NotConfigured
from .adapters.email import Attachment, EmailAdapter, decode_attachments, encode_attachments
from .adapters.push import get_push_adapter
from .adapters.sms import SmsResult, get_sms_adapter
from .models import EmailOutbox, EmailStatus, SmsDay, SmsOutbox

logger = logging.getLogger(__name__)

CAP_REACHED = "br.email.cap_reached"  # the admin warning event; 2.3 adds it to the notification catalogue
SMS_NEAR_LIMIT = "br.sms.near_limit"
SMS_WARN_PERCENT = 80
_ADDRESS = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


# ---------------------------------------------------------------- e-mail
def daily_cap() -> int:
    return int(settings_selectors.get("br.email.daily_cap", org=org_services.br_organization()))


def sent_today() -> int:
    """E-mails handed over today (Asia/Dhaka day)."""
    today = timezone.localdate()
    return EmailOutbox.objects.filter(status=EmailStatus.SENT, sent_at__date=today).count()


def _transmit(row: EmailOutbox, adapter: EmailAdapter) -> EmailOutbox:
    """Send `row` now. Success clears the stored body; failure keeps a short, safe reason (no body, no address)."""
    try:
        result = adapter.send(row.to, row.subject, row.text, row.html or None, decode_attachments(row.attachments))
    except NotConfigured as error:
        row.status, row.error = EmailStatus.FAILED, str(error)[:300]
        logger.warning("email not sent: %s", row.error)
    except Exception as error:  # SMTP and socket errors: the reason is the class name only
        row.status, row.error = EmailStatus.FAILED, type(error).__name__
        logger.warning("email not sent: %s", row.error)
    else:
        row.status, row.error, row.message_id = EmailStatus.SENT, "", result.message_id
        row.mode, row.sent_at, row.send_on = result.mode, timezone.now(), None
        row.text = row.html = ""
        row.attachments = []
    row.save()
    return row


def send_email(
    to: str,
    subject: str,
    text: str,
    html: str | None = None,
    attachments: Sequence[Attachment] = (),
    urgent: bool = False,
    sensitive: bool = False,
) -> EmailOutbox:
    """Send an e-mail now, or queue it for tomorrow when today's cap (`br.email.daily_cap`) is used up. Returns the
    outbox row: check `.status` (SENT, QUEUED or FAILED). The Admin gets a warning event the first time a day queues.
    An `urgent` mail (a sign-in code) is never queued: it goes even over the cap, and still counts toward it.
    A `sensitive` mail (a code) is never kept: the outbox row gets a neutral subject and no text,
    whether it was sent or not, so a database reader cannot use it."""
    to = to.strip()
    if not _ADDRESS.match(to):
        raise _invalid("to", "Enter a valid e-mail address.", "সঠিক ইমেইল ঠিকানা দিন।")
    try:
        adapter = EmailAdapter()
    except NotConfigured as error:
        return EmailOutbox.objects.create(
            to=to,
            subject=SENSITIVE_SUBJECT if sensitive else subject,
            status=EmailStatus.FAILED,
            error=str(error)[:300],
        )
    if sensitive:
        return _send_sensitive(to, subject, text, html, adapter)
    row = EmailOutbox(
        to=to, subject=subject, text=text, html=html or "", attachments=encode_attachments(attachments),
        mode=adapter.mode,
    )  # fmt: skip
    cap = daily_cap()
    if not urgent and sent_today() >= cap:
        row.status, row.send_on = EmailStatus.QUEUED, timezone.localdate() + timedelta(days=1)
        first = not EmailOutbox.objects.filter(status=EmailStatus.QUEUED, send_on=row.send_on).exists()
        row.save()
        if first:
            logger.warning("email daily cap of %s reached: new mail waits for %s", cap, row.send_on)
            events.publish(CAP_REACHED, cap=cap, send_on=row.send_on.isoformat())
        return row
    return _transmit(row, adapter)


SMS_LIMIT = "daily_limit"
SENSITIVE_SMS = "(one-time code or link: not kept)"
SENSITIVE_SUBJECT = "(one-time code or link: not kept)"


def _send_sensitive(to: str, subject: str, text: str, html: str | None, adapter: EmailAdapter) -> EmailOutbox:
    row = EmailOutbox(to=to, subject=SENSITIVE_SUBJECT, mode=adapter.mode)
    try:
        result = adapter.send(to, subject, text, html or None, [])
    except Exception as error:  # the reason is the class name only
        row.status, row.error = EmailStatus.FAILED, type(error).__name__
        logger.warning("email not sent: %s", row.error)
    else:
        row.status, row.message_id, row.sent_at = EmailStatus.SENT, result.message_id, timezone.now()
        row.mode = result.mode
    row.save()
    return row


def send_queued(limit: int = 500) -> int:
    """Send the queued mails whose day has come, oldest first, as far as today's cap allows. Returns how many went."""
    try:
        adapter = EmailAdapter()
    except NotConfigured:
        return 0
    room = daily_cap() - sent_today()
    sent = 0
    due = EmailOutbox.objects.filter(status=EmailStatus.QUEUED, send_on__lte=timezone.localdate())
    due = due.order_by("created_at")
    for row in due[: max(0, min(room, limit))]:
        if _transmit(row, adapter).status == EmailStatus.SENT:
            sent += 1
    return sent


# ---------------------------------------------------------------- SMS
def sms_limit() -> int:
    """The default before `br_setup` has run, so that the Admin page opens."""
    organization = Organization.objects.filter(code=br_profile.ORG_CODE).first()
    return int(settings_selectors.get("br.sms.daily_limit", org=organization))


def sms_today() -> int:
    """SMS parts handed over today (Asia/Dhaka day), codes included."""
    return SmsDay.objects.filter(day=timezone.localdate()).values_list("parts", flat=True).first() or 0


def _count_sms(parts: int) -> None:
    """Add to today's count, and tell the Admin once a day when 80% of the limit is used."""
    today = timezone.localdate()
    SmsDay.objects.get_or_create(day=today)
    SmsDay.objects.filter(day=today).update(parts=F("parts") + max(parts, 1), messages=F("messages") + 1)
    limit, used = sms_limit(), sms_today()
    if used * 100 < limit * SMS_WARN_PERCENT:
        return
    if SmsDay.objects.filter(day=today, warned_at__isnull=True).update(warned_at=timezone.now()):
        logger.warning("%s of %s sms of today are used", used, limit)
        events.publish(SMS_NEAR_LIMIT, used=used, limit=limit)


def send_sms(
    to: str, text: str, sender: str | None = None, *, sensitive: bool = False, urgent: bool = False
) -> SmsResult:
    """Send an SMS through the provider chosen by `SMS_PROVIDER`. `to` may be written any way a Bangladesh mobile is.
    The sender is the setting `br.sms.sender` unless given. A real provider without keys raises `NotConfigured`.
    When the SMS of today are used up (`br.sms.daily_limit`) only an `urgent` one goes: a code, or a login link."""
    mobile = normalise_mobile(to)
    if mobile is None:
        raise _invalid("to", "Enter a valid mobile number.", "সঠিক মোবাইল নম্বর দিন।")
    if not text.strip():
        raise _invalid("text", "The message is empty.", "বার্তা খালি।", "required")
    if sender is None:
        sender = str(settings_selectors.get("br.sms.sender", org=org_services.br_organization()))
    adapter = get_sms_adapter()
    if not urgent and sms_today() >= sms_limit():
        return SmsResult("FAILED", adapter.name, error=SMS_LIMIT, retry=False)
    result = adapter.send(international(mobile), text, sender[:11])
    if result.status != "FAILED":
        _count_sms(result.parts)
    if sensitive and not getattr(settings, "BR_DEMO_MODE", False) and result.provider == "mock" and result.provider_id:
        # a code or a link must not stay readable in the mock outbox once the system is not a demo
        SmsOutbox.objects.filter(pk=result.provider_id).update(text=SENSITIVE_SMS)
    return result


def sms_outbox_count() -> int:
    return SmsOutbox.objects.count()


def channel_state() -> dict[str, dict[str, Any]]:
    """Which transport each channel really uses, for the Admin page: a mock, or what is missing in `.env`."""
    sms, push = get_sms_adapter(), get_push_adapter()
    return {
        "sms": {"provider": sms.name, "missing": sms.missing(), "used_today": sms_today(), "daily_limit": sms_limit()},
        "push": {"provider": push.name, "missing": push.missing(), "phones": devices.active().count()},
    }
