"""Notifications: `emit()` is the only call BR code makes. It resolves the people from the matrix, writes one
`Delivery` per person and channel, and queues e-mails, SMS and pushes for the worker (docs/modules/br_comms.md).

Rules: an event nobody switched on tells nobody; a missing address or wording is recorded as SKIPPED (the log shows
why); a failing channel never stops the others; an SMS goes only to a person without the app; `emit()` never raises
into the business transaction that called it.
"""

from __future__ import annotations

import html
import json
import logging
import uuid
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.br_org import services as org_services
from apps.br_org.models import Office
from apps.br_reports.numwords import bn_digits
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import NotFoundError, ValidationFailed

from .. import devices, otp
from ..adapters import NotConfigured
from ..adapters.email import Attachment
from ..models import Delivery, DeliveryStatus, MatrixCell, NotifyChannel, NotifyTemplate
from . import catalogue, links, recipients, render
from .catalogue import CHANNELS, LANGS, EventDef

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "default_matrix.json"
RESERVED = ("subject_user_id", "requester_user_id", "requester_mobile", "approver_user_ids", "extra_office_ids")
ADMIN_COPY_KIND = "ADMIN_COPY"
HAS_APP = "has_app"  # the SMS was not sent because the person gets a push
QUEUED_CHANNELS = (NotifyChannel.EMAIL, NotifyChannel.SMS, NotifyChannel.PUSH)


class AttachmentGone(Exception):
    """Raised by an attachment provider when the file this mail promises can no longer be made (the report is gone or
    the recipient lost the right to it). The mail is then not sent at all: an empty "attached" mail is worse."""


class UnknownEvent(ValueError):
    """`emit()` was called with a code nobody registered (a programming error; `test_catalogue_complete`)."""


def _invalid(field: str, en: str, bn: str, code: str = "invalid") -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


# ---------------------------------------------------------------- quiet (demo seeders)
_quiet: ContextVar[str] = ContextVar("br_notify_quiet", default="")


@contextmanager
def quiet(*, channels_only: bool = False) -> Iterator[None]:
    """For seeders that tell a history: `emit` does nothing. With `channels_only` the in-app messages are written and
    e-mail, SMS and push are recorded as skipped, so a demo never writes to a real mailbox or telephone."""
    token = _quiet.set("channels" if channels_only else "all")
    try:
        yield
    finally:
        _quiet.reset(token)


# ---------------------------------------------------------------- emit
def emit(
    code: str,
    *,
    office: Office | None = None,
    actor: User | None = None,
    ref: tuple[str, str] | None = None,
    context: Mapping[str, Any] | None = None,
    leave_out: Collection[tuple[str, str]] = (),
) -> uuid.UUID | None:
    """Tell the people the matrix names about `code`. Returns the event id (None when nothing could be done).

    `context` holds plain values for the wording plus the reserved ids that the recipient kinds read:
    `subject_user_id`, `requester_user_id`, `approver_user_ids`, `extra_office_ids`. `requester_mobile`: the number of
    a requester who has no login; they get the SMS, in Bangla. `ref` is (type, id) of the record
    the event is about. `leave_out` names cells of the matrix, (recipient kind, channel), that a rule of the caller
    switches off for this event. Call inside the transaction of the change: the deliveries are saved with it, and the
    e-mails, SMS and pushes leave only after it commits."""
    event = catalogue.get_event(code)
    if event is None:
        raise UnknownEvent(f"Event {code!r} is not in the notification catalogue")
    if _quiet.get() == "all":
        return None
    try:
        with transaction.atomic():
            return _fan_out(event, office, actor, ref, dict(context or {}), leave_out)
    except ImproperlyConfigured:
        logger.warning("notification %s skipped: no BR organisation on this database", code)
    except Exception:  # a notification must never undo the work it reports
        logger.exception("notification failed", extra={"event_code": code})
    return None


def _plain_number(value: Any, lang: str) -> str:
    try:
        text = f"{Decimal(str(value)).normalize():f}"
    except InvalidOperation:
        return str(value)
    return bn_digits(text) if lang == "bn" else text


def _digits(value: Any, lang: str) -> str:
    """The number of a paper, or a date, as it is written in that language."""
    return bn_digits(str(value)) if lang == "bn" else str(value)


def _number(ref: tuple[str, str] | None, context: Mapping[str, Any]) -> str:
    """The number people know the document by. An internal id says nothing to a reader, so it is left out."""
    if known := str(context.get("no") or context.get("challan_no") or ""):
        return known
    if ref is None:
        return ""
    try:
        uuid.UUID(ref[1])
    except ValueError:
        return ref[1]
    return ""


def _common(
    event: EventDef,
    office: Office | None,
    actor: User | None,
    ref: tuple[str, str] | None,
    lang: str,
    context: Mapping[str, Any],
) -> dict[str, Any]:
    """The values in the reader's language: `x_bn`/`x_en` of the context become `x`, quantities get its digits."""
    pick = "name_bn" if lang == "bn" else "name_en"
    spoken = {k[:-3]: context[f"{k[:-3]}_{lang}"] or v for k, v in context.items() if k.endswith("_bn")}
    for key in ("qty", "level", "used", "limit", "cap"):
        if key in context:
            spoken[key] = _plain_number(context[key], lang)
    for key in ("challan_no", "number", "count", "date", "day", "send_on"):
        if context.get(key) and f"{key}_bn" not in context:
            spoken[key] = _digits(context[key], lang)
    return {
        **spoken,
        "office_name": getattr(office, pick, "") if office else "",
        "office_key": office.key if office else "",
        "actor_name": (actor.display_name or actor.username) if actor else "",
        "ref": _digits(_number(ref, context), lang),
    }


def _other_language(
    event: EventDef,
    office: Office | None,
    actor: User | None,
    ref: tuple[str, str] | None,
    lang: str,
    data_base: Mapping[str, Any],
    link: str,
) -> tuple[str, str]:
    """The in-app message in the language the reader did not choose, kept beside it. Empty when there is no wording."""
    other = "en" if lang == "bn" else "bn"
    text = render.wording(event.code, NotifyChannel.IN_APP, other)
    if text is None:
        return "", ""
    return render.render(text, {**data_base, **_common(event, office, actor, ref, other, data_base), "link": link})


def _fan_out(
    event: EventDef,
    office: Office | None,
    actor: User | None,
    ref: tuple[str, str] | None,
    context: dict[str, Any],
    leave_out: Collection[tuple[str, str]],
) -> uuid.UUID | None:
    organization = org_services.br_organization()
    cells = MatrixCell.objects.filter(event_code=event.code, enabled=True)
    wanted: dict[str, list[str]] = {}
    for cell in cells:
        if (cell.recipient_kind, cell.channel) in leave_out:
            continue
        if cell.recipient_kind in event.recipient_kinds or catalogue.is_valid_kind(cell.recipient_kind):
            wanted.setdefault(cell.recipient_kind, []).append(cell.channel)
    admin_copy = str(getattr(settings, "BR_ADMIN_COPY_EMAIL", "") or "") if event.admin_copy else ""
    if not wanted and not admin_copy:
        return None
    event_id = uuid.uuid4()
    own_link = str(context.get("link") or event.link or "")
    data_base = {k: v for k, v in context.items() if k not in RESERVED}
    made: list[Delivery] = []
    seen: set[tuple[str, str]] = set()
    has_app: set[uuid.UUID] = set()

    def add(person: User | None, address: str, kind: str, channel: str, lang: str) -> None:
        if channel == NotifyChannel.PUSH and (person is None or person.pk not in has_app):
            return  # no phone to push to: the bell has it, and the SMS when the matrix says so
        if address and (channel, address) in seen:  # people without an address are all logged as skipped
            return
        seen.add((channel, address))
        link = own_link or links.link_for(ref, kind)
        data = {**data_base, **_common(event, office, actor, ref, lang, data_base), "link": link}
        text = render.wording(event.code, channel, lang) or render.wording(
            event.code, channel, "en" if lang == "bn" else "bn"
        )
        row = Delivery(
            event_code=event.code, event_id=event_id, office=office, recipient=person, recipient_kind=kind,
            address=address, channel=channel, lang=lang, link=link,
            ref_type=ref[0] if ref else "", ref_id=ref[1] if ref else "",
        )  # fmt: skip
        if text is None:
            row.status, row.error = DeliveryStatus.SKIPPED, "no_template"
        elif not address:
            row.status, row.error = DeliveryStatus.SKIPPED, "no_address"
        elif _quiet.get() and channel != NotifyChannel.IN_APP:
            row.status, row.error = DeliveryStatus.SKIPPED, "demo_history"
        else:
            row.subject, row.body = render.render(text, data)
            if channel == NotifyChannel.IN_APP:
                row.status, row.sent_at = DeliveryStatus.SENT, timezone.now()
                row.subject_alt, row.body_alt = _other_language(event, office, actor, ref, lang, data_base, link)
            elif channel == NotifyChannel.SMS and person is not None and person.pk in has_app:
                row.status, row.error = DeliveryStatus.SKIPPED, HAS_APP
        if row.status == DeliveryStatus.SKIPPED and not row.address:
            row.address = f"none:{uuid.uuid4().hex[:8]}"  # keeps the unique key honest for address-less rows
        made.append(row)

    for kind, channels in wanted.items():
        people = recipients.resolve(kind, organization=organization, office=office, actor=actor, context=context)
        has_app |= devices.with_app(people)
        for person in people:
            contacts = otp.contacts_of(person)
            lang = otp.language_of(person)
            for channel in channels:
                address = {
                    "EMAIL": contacts.email, "SMS": contacts.mobile,
                    "IN_APP": str(person.pk), "PUSH": str(person.pk),
                }.get(channel, "")  # fmt: skip
                add(person, address, kind, channel, lang)
        mobile = str(context.get("requester_mobile") or "")
        if kind == "REQUESTER" and mobile and not people and NotifyChannel.SMS in channels:
            add(None, mobile, kind, NotifyChannel.SMS, "bn")
    if admin_copy:
        add(None, admin_copy, ADMIN_COPY_KIND, NotifyChannel.EMAIL, str(getattr(settings, "BR_DEFAULT_LANG", "bn")))
    if not made:
        return None
    Delivery.objects.bulk_create(made)
    queued = [str(d.pk) for d in made if d.status == DeliveryStatus.PENDING]
    if queued:
        transaction.on_commit(lambda: _queue(queued))
    return event_id


# A record that sends papers with its mail (the monthly return) registers one function for its `ref_type`. It makes the
# attachments when the mail is sent, so nothing big is stored and a retry builds them again.
type AttachmentProvider = Callable[[Delivery], Sequence[Attachment]]
_attachment_providers: dict[str, AttachmentProvider] = {}


def register_attachments(ref_type: str, provider: AttachmentProvider) -> None:
    _attachment_providers[ref_type] = provider


def _queue(delivery_ids: Iterable[str]) -> None:
    from ..tasks import deliver_notification

    for delivery_id in delivery_ids:
        deliver_notification.delay(delivery_id)


# ---------------------------------------------------------------- sending
_MAIL_CSS = (
    "font-family:'Noto Sans Bengali',Arial,sans-serif;max-width:560px;margin:0 auto;background:#fff;color:#17212A"
)


def _html(text: str) -> str:
    """The e-mail body in the BR layout (header, message, footer). Only escaped text goes in (D-BR-064)."""
    body = "<p>" + html.escape(text).replace("\n\n", "</p><p>").replace("\n", "<br>") + "</p>"
    return (
        f'<div style="{_MAIL_CSS}"><div style="background:#0F3B5C;color:#fff;border-bottom:4px solid #E3A32B;'
        'padding:12px 18px;font-size:18px">'
        "বাংলাদেশ রেলওয়ে · Bangladesh Railway</div>"
        f'<div style="padding:16px 18px">{body}</div>'
        '<div style="padding:10px 18px;font-size:12px;color:#54616C;border-top:1px solid #CBD2D8">'
        "BR P-Way MMS · এটি স্বয়ংক্রিয় বার্তা / automatic message</div></div>"
    )


def attempt(delivery_id: uuid.UUID | str) -> bool:
    """Try to send one e-mail, SMS or push delivery. Returns True when it should be tried again later (the task
    backs off). After `MAX_ATTEMPTS` the delivery is FAILED. A bad address or missing provider keys fail at once."""
    with transaction.atomic():  # the worker runs in autocommit; the row lock needs a transaction
        return _attempt(delivery_id)


def _attempt(delivery_id: uuid.UUID | str) -> bool:
    from .. import services as comms

    row = Delivery.objects.select_for_update().filter(pk=delivery_id).first()
    if row is None or row.status != DeliveryStatus.PENDING:
        return False
    row.attempts += 1
    try:
        if row.channel == NotifyChannel.EMAIL:
            provider = _attachment_providers.get(row.ref_type)
            papers = list(provider(row)) if provider else []
            sent = comms.send_email(
                row.address, row.subject or row.event_code, row.body, html=_html(row.body), attachments=papers
            )
            failed = sent.status == "FAILED"
            error = "email_failed" if failed else ("held_by_cap" if sent.status == "QUEUED" else "")
        elif row.channel == NotifyChannel.SMS:
            result = comms.send_sms(row.address, row.body)
            failed = result.status == "FAILED"
            error = "sms_failed" if failed else ""
            if failed and not result.retry:
                return _give_up(row, "sms_limit" if result.error == comms.SMS_LIMIT else error)
        elif row.channel == NotifyChannel.PUSH and row.recipient_id:
            went = devices.send(row.recipient_id, row.subject, row.body, {"link": row.link, "message": str(row.pk)})
            if not went.phones:
                _sms_instead(row)
                return _give_up(row, "no_device")
            failed = not went.sent
            error = "push_failed" if failed else ""
            if failed and not went.retry:
                return _give_up(row, error)
        else:  # IN_APP is never queued
            return False
    except AttachmentGone:
        return _give_up(row, "no_attachment")
    except (ValidationFailed, NotConfigured) as exc:
        return _give_up(row, "bad_address" if isinstance(exc, ValidationFailed) else "not_configured")
    except Exception:
        logger.exception("delivery failed", extra={"delivery": str(row.pk)})
        failed, error = True, "error"
    if not failed:
        # a mail held back by the daily cap leaves the outbox queued: say so in the log instead of a plain SENT
        row.status, row.sent_at, row.error, row.next_attempt_at = DeliveryStatus.SENT, timezone.now(), error, None
        row.save(update_fields=["status", "sent_at", "error", "next_attempt_at", "attempts", "updated_at"])
        return False
    if row.attempts >= MAX_ATTEMPTS:
        return _give_up(row, error)
    row.error = error
    row.next_attempt_at = timezone.now() + timedelta(seconds=30 * 2 ** (row.attempts - 1))
    row.save(update_fields=["error", "next_attempt_at", "attempts", "updated_at"])
    return True


def _sms_instead(row: Delivery) -> None:
    """The app is gone from every phone of this person: the SMS that was held back for the push goes after all."""
    held = Delivery.objects.filter(
        event_id=row.event_id, recipient_id=row.recipient_id, channel=NotifyChannel.SMS,
        status=DeliveryStatus.SKIPPED, error=HAS_APP,
    )  # fmt: skip
    ids = [str(pk) for pk in held.values_list("pk", flat=True)]
    held.update(status=DeliveryStatus.PENDING, error="")
    if ids:
        transaction.on_commit(lambda: _queue(ids))


def purge_old_bodies(now: Any = None) -> int:
    """Blank the message body of deliveries older than `br.notify.body_retention_days` (0 keeps everything). The row,
    its recipient, event, channel and status stay for the audit trail; only the text is dropped."""
    from core.settings_registry import selectors as settings_selectors

    organization = org_services.br_organization()
    days = int(settings_selectors.get("br.notify.body_retention_days", org=organization))
    if days <= 0:
        return 0
    cutoff = (now or timezone.now()) - timedelta(days=days)
    return Delivery.objects.filter(created_at__lt=cutoff).exclude(body="").update(body="", subject="")


def requeue_overdue(grace_minutes: int = 10) -> int:
    """Queue again the e-mails, SMS and pushes that are still PENDING although their time has come (the worker restarted
    between tries, or the queue was lost). Run by beat every 5 minutes."""
    now = timezone.now()
    due = Delivery.objects.filter(
        status=DeliveryStatus.PENDING, channel__in=QUEUED_CHANNELS, attempts__lt=MAX_ATTEMPTS
    ).filter(
        Q(next_attempt_at__lte=now)
        | Q(next_attempt_at__isnull=True, created_at__lte=now - timedelta(minutes=grace_minutes))
    )
    ids = [str(pk) for pk in due.values_list("pk", flat=True)[:500]]
    _queue(ids)
    return len(ids)


def _give_up(row: Delivery, error: str) -> bool:
    row.status, row.error, row.next_attempt_at = DeliveryStatus.FAILED, error, None
    row.save(update_fields=["status", "error", "next_attempt_at", "attempts", "updated_at"])
    return False


def resend(delivery: Delivery) -> Delivery:
    """Put a FAILED or SKIPPED e-mail or SMS back in the queue (the Admin's "send again")."""
    if delivery.channel not in (NotifyChannel.EMAIL, NotifyChannel.SMS):
        raise _invalid(
            "channel",
            "Only e-mail and SMS can be sent again.",
            "শুধু ইমেইল ও এসএমএস আবার পাঠানো যায়।",
            "not_resendable",
        )
    if delivery.status not in (DeliveryStatus.FAILED, DeliveryStatus.SKIPPED):
        raise _invalid(
            "status",
            "Only a failed or skipped message can be sent again.",
            "শুধু ব্যর্থ বা বাদ পড়া বার্তা আবার পাঠানো যায়।",
            "not_resendable",
        )
    if not delivery.body or delivery.address.startswith("none:"):
        raise _invalid(
            "address", "This message has no address or text to send.", "বার্তার ঠিকানা বা লেখা নেই।", "not_resendable"
        )
    if delivery.channel == NotifyChannel.SMS and delivery.recipient and devices.with_app([delivery.recipient]):
        raise _invalid(
            "channel",
            "This person has the app and gets no SMS.",
            "তাঁর অ্যাপ আছে, তিনি এসএমএস পান না।",
            "not_resendable",
        )
    delivery.status, delivery.attempts, delivery.error, delivery.next_attempt_at = DeliveryStatus.PENDING, 0, "", None
    delivery.save(update_fields=["status", "attempts", "error", "next_attempt_at", "updated_at"])
    transaction.on_commit(lambda: _queue([str(delivery.pk)]))
    return delivery


# ---------------------------------------------------------------- inbox
def mark_read(delivery: Delivery) -> Delivery:
    if delivery.read_at is None:
        delivery.read_at = timezone.now()
        delivery.save(update_fields=["read_at", "updated_at"])
    return delivery


def mark_all_read(user: User) -> int:
    return Delivery.objects.filter(recipient=user, channel=NotifyChannel.IN_APP, read_at__isnull=True).update(
        read_at=timezone.now()
    )


# ---------------------------------------------------------------- matrix
def seed_default_matrix() -> int:
    """Create the cells of `fixtures/default_matrix.json` that do not exist yet; never touches a cell an Admin set."""
    defaults: dict[str, dict[str, list[str]]] = json.loads(FIXTURE.read_text(encoding="utf-8"))
    existing = set(MatrixCell.objects.values_list("event_code", "recipient_kind", "channel"))
    new = [
        MatrixCell(event_code=code, recipient_kind=kind, channel=channel, enabled=True)
        for code, kinds in defaults.items()
        for kind, channels in kinds.items()
        for channel in channels
        if (code, kind, channel) not in existing
    ]
    MatrixCell.objects.bulk_create(new)
    return len(new)


def set_cells(actor: User, cells: Iterable[Mapping[str, Any]]) -> int:
    """Switch matrix cells on or off. The whole request is checked first; one bad cell changes nothing."""
    checked: list[tuple[str, str, str, bool]] = []
    for cell in cells:
        code, kind, channel = (
            str(cell.get("event_code", "")),
            str(cell.get("recipient_kind", "")),
            str(cell.get("channel", "")),
        )
        event = catalogue.get_event(code)
        if event is None:
            raise _invalid("event_code", f"Unknown event {code}.", "অজানা ইভেন্ট।", "unknown_event")
        if channel not in CHANNELS:
            raise _invalid("channel", "Unknown channel.", "অজানা মাধ্যম।", "unknown_channel")
        if kind not in event.recipient_kinds and not _post_kind_allowed(event, kind):
            raise _invalid(
                "recipient_kind",
                f"{kind} cannot receive {code}.",
                "এই প্রাপক ধরন এই ইভেন্টে অনুমোদিত নয়।",
                "unknown_kind",
            )
        checked.append((code, kind, channel, bool(cell.get("enabled"))))
    organization = org_services.br_organization()
    with transaction.atomic():
        for code, kind, channel, enabled in checked:
            row, created = MatrixCell.objects.get_or_create(
                event_code=code, recipient_kind=kind, channel=channel,
                defaults={"enabled": enabled, "created_by": actor, "updated_by": actor},
            )  # fmt: skip
            before = None if created else row.enabled
            if not created and before != enabled:
                row.enabled, row.updated_by = enabled, actor
                row.save(update_fields=["enabled", "updated_by", "updated_at"])
            if before != enabled:
                audit.record(
                    actor, "br_comms.matrix.changed", row, {"enabled": [before, enabled]}, organization=organization
                )
    return len(checked)


def _post_kind_allowed(event: EventDef, kind: str) -> bool:
    """`OFFICE_POST:XYZ` is allowed for an event that lists any OFFICE_POST row (the Admin may add another post)."""
    name = kind.partition(":")[0]
    return (
        name in catalogue.POST_KINDS
        and catalogue.is_valid_kind(kind)
        and any(k.partition(":")[0] == name for k in event.recipient_kinds)
    )


# ---------------------------------------------------------------- templates
def save_template(actor: User, data: Mapping[str, Any]) -> NotifyTemplate:
    code, channel, lang = str(data.get("event_code", "")), str(data.get("channel", "")), str(data.get("lang", ""))
    if catalogue.get_event(code) is None:
        raise _invalid("event_code", "Unknown event.", "অজানা ইভেন্ট।", "unknown_event")
    if channel not in CHANNELS:
        raise _invalid("channel", "Unknown channel.", "অজানা মাধ্যম।", "unknown_channel")
    if lang not in LANGS:
        raise _invalid("lang", "Language must be bn or en.", "ভাষা bn বা en হতে হবে।", "unknown_lang")
    subject, body = str(data.get("subject", "")), str(data.get("body", ""))
    if not body.strip():
        raise _invalid("body", "The message is empty.", "বার্তা খালি।", "required")
    for field, source in (("subject", subject), ("body", body)):
        problem = render.check(source)
        if problem:
            raise _invalid(field, f"The wording has an error: {problem}", "লেখায় ত্রুটি আছে।", "template_error")
    _no_values_in_a_push(channel, subject, body)
    row = NotifyTemplate.objects.filter(event_code=code, channel=channel, lang=lang).first()
    organization = org_services.br_organization()
    if row is None:
        row = NotifyTemplate.objects.create(
            event_code=code, channel=channel, lang=lang, subject=subject, body=body, created_by=actor, updated_by=actor
        )
        audit.record(actor, "br_comms.template.changed", row, {"version": [0, 1]}, organization=organization)
        return row
    old_version = row.version
    row.subject, row.body, row.version, row.updated_by = subject, body, row.version + 1, actor
    row.save()
    audit.record(
        actor, "br_comms.template.changed", row, {"version": [old_version, row.version]}, organization=organization
    )
    return row


def _no_values_in_a_push(channel: str, subject: str, body: str) -> None:
    for field, source in (("subject", subject), ("body", body)):
        if channel == NotifyChannel.PUSH and render.names_a_value(source):
            raise _invalid(
                field,
                "A push shows on a locked phone: it cannot name values of the paper.",
                "পুশ বার্তা লক করা ফোনেও দেখা যায়: এতে কাগজের কোনো তথ্য দেওয়া যাবে না।",
                "value_in_push",
            )


def reset_template(actor: User, event_code: str, channel: str, lang: str) -> None:
    """Back to the default wording. A wording that was never changed is a 404."""
    row = NotifyTemplate.objects.filter(event_code=event_code, channel=channel, lang=lang).first()
    if row is None:
        raise NotFoundError()
    audit.record(
        actor,
        "br_comms.template.reset",
        row,
        {"version": [row.version, 0]},
        organization=org_services.br_organization(),
    )
    row.delete()


def preview(data: Mapping[str, Any]) -> dict[str, Any]:
    """Render wording with made-up values: what the person would read, and its SMS size."""
    from ..adapters.sms.base import count_segments

    code, channel = str(data.get("event_code", "")), str(data.get("channel", ""))
    event = catalogue.get_event(code)
    if event is None:
        raise _invalid("event_code", "Unknown event.", "অজানা ইভেন্ট।", "unknown_event")
    subject, body = str(data.get("subject", "")), str(data.get("body", ""))
    for field, source in (("subject", subject), ("body", body)):
        problem = render.check(source)
        if problem:
            raise _invalid(field, f"The wording has an error: {problem}", "লেখায় ত্রুটি আছে।", "template_error")
    _no_values_in_a_push(channel, subject, body)
    shown_subject, shown_body = render.render(render.Wording(subject, body, True), render.sample_context(event))
    out: dict[str, Any] = {"subject": shown_subject, "body": shown_body}
    if channel == NotifyChannel.SMS:
        size = count_segments(shown_body)
        out.update(encoding=size.encoding, length=size.length, parts=size.parts)
    return out
