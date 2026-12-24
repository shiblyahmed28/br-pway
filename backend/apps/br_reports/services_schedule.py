"""br_reports: scheduled e-mail reports (6.6). A person subscribes to a catalogued report; a daily beat job mails it
on the chosen day. The report is built for each recipient as that recipient, so an office they cannot see never
appears in their copy (the same scope rule as the report screen)."""

from __future__ import annotations

import logging
import uuid
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.br_comms.models import Delivery
from apps.br_comms.notify import services as notify
from apps.br_comms.notify.services import emit
from apps.br_org import services as org_services
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization
from core.rbac.selectors import has_permission

from . import export, services_catalogue
from .catalogue import Report, get
from .models import Frequency, ReportSchedule

logger = logging.getLogger(__name__)
SCHEDULE = "br.reports.schedule"
SCHEDULE_OTHERS = "br.reports.schedule_others"  # D-BR-048 (13)
REF = "br_reports.schedule"
EVENT = "br.report.scheduled"
FILTER_KEYS = ("office", "pool", "grade", "q")
FORMATS = ("pdf", "xlsx", "docx")


def _invalid(field: str, en: str, bn: str, code: str) -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


def _report(user: User, organization: Organization, code: str) -> Report:
    report = get(code)
    if report is None or not has_permission(user, organization, report.permission):
        raise _invalid("report_code", "Choose a report you may open.", "আপনি খুলতে পারেন এমন রিপোর্ট বাছুন।", "report")
    return report


def _clean(data: dict[str, Any], current: ReportSchedule | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    frequency = data.get("frequency", current.frequency if current else Frequency.WEEKLY)
    if frequency not in Frequency.values:
        raise _invalid("frequency", "Choose daily, weekly or monthly.", "দৈনিক, সাপ্তাহিক বা মাসিক বাছুন।", "frequency")
    out["frequency"] = frequency
    fmt = data.get("fmt", current.fmt if current else "pdf")
    if fmt not in FORMATS:
        raise _invalid("fmt", "Choose PDF, Excel or Word.", "পিডিএফ, এক্সেল বা ওয়ার্ড বাছুন।", "fmt")
    out["fmt"] = fmt
    for field, low, high in (("weekday", 0, 6), ("day_of_month", 1, 28)):
        if field in data:
            try:
                value = int(data[field])
            except (TypeError, ValueError):
                value = low - 1
            if not low <= value <= high:
                raise _invalid(
                    field, f"Enter a number from {low} to {high}.", f"{low} থেকে {high} এর মধ্যে সংখ্যা দিন।", field
                )
            out[field] = value
    if "active" in data:
        out["active"] = bool(data["active"])
    if "params" in data:
        raw = data["params"] if isinstance(data["params"], dict) else {}
        out["params"] = {k: str(raw[k]) for k in FILTER_KEYS if raw.get(k)}
    return out


def mine(user: User, organization: Organization) -> Any:
    """The schedules the person owns, or that they set up for somebody else."""
    return ReportSchedule.objects.filter(Q(owner=user) | Q(created_by=user), organization=organization)


def one(user: User, organization: Organization, pk: uuid.UUID) -> ReportSchedule:
    found = mine(user, organization).filter(pk=pk).first()
    if found is None:
        raise NotFoundError()
    return found


def _record(actor: User, action: str, row: ReportSchedule) -> None:
    audit.record(
        actor,
        f"br_reports.schedule.{action}",
        row,
        {"after": {"report": row.report_code, "frequency": row.frequency, "fmt": row.fmt, "active": row.active}},
        organization=row.organization,
    )


def _owner_for(actor: User, organization: Organization, wanted: Any) -> User:
    """Whose schedule it is: the actor's own, or (with `br.reports.schedule_others`) that of an active member."""
    if not wanted or str(wanted) == str(actor.pk):
        return actor
    if not has_permission(actor, organization, SCHEDULE_OTHERS):
        raise PermissionDeniedError()
    from core.organizations.models import OrganizationMembership

    member = (
        OrganizationMembership.objects.filter(organization=organization, user_id=wanted, user__is_active=True)
        .select_related("user")
        .first()
    )
    if member is None:
        raise _invalid("owner", "Choose an active person of this organization.", "সক্রিয় ব্যক্তি বাছুন।", "owner")
    return member.user


@transaction.atomic
def create(actor: User, organization: Organization, data: dict[str, Any]) -> ReportSchedule:
    owner = _owner_for(actor, organization, data.get("owner"))
    _report(owner, organization, str(data.get("report_code", "")))
    row = ReportSchedule.objects.create(
        organization=organization, owner=owner, created_by=actor, updated_by=actor,
        report_code=data["report_code"], **_clean(data),
    )  # fmt: skip
    _record(actor, "created", row)
    return row


@transaction.atomic
def update(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> ReportSchedule:
    row = mine(actor, organization).select_for_update().filter(pk=pk).first()
    if row is None:
        raise NotFoundError()
    for field, value in _clean(data, row).items():
        setattr(row, field, value)
    row.save()
    _record(actor, "updated", row)
    return row


@transaction.atomic
def remove(actor: User, organization: Organization, pk: uuid.UUID) -> None:
    row = one(actor, organization, pk)
    _record(actor, "removed", row)
    row.delete()  # a standing order, not a business record: nothing else points at it


# ---------------------------------------------------------------- the dispatcher
def is_due(row: ReportSchedule, today: date) -> bool:
    if not row.active or row.last_sent_on == today:
        return False
    if row.frequency == Frequency.DAILY:
        return True
    if row.frequency == Frequency.WEEKLY:
        return today.weekday() == row.weekday
    return today.day == row.day_of_month


def _outcome(event: Any) -> str:
    """What became of the mail of one event: SENT when an e-mail is queued, NO_EMAIL when it was skipped (no address
    or the matrix switched it off), ERROR when nothing could be made."""
    if not event:
        return "ERROR"
    from apps.br_comms.models import DeliveryStatus

    mails = Delivery.objects.filter(event_id=event, channel="EMAIL")
    return "SENT" if mails.exclude(status=DeliveryStatus.SKIPPED).exists() else "NO_EMAIL"


def _send(row: ReportSchedule, today: date, actor: User | None = None) -> str:
    """Queue the mail of one schedule. The file is built when the mail leaves (`papers`), as the recipient."""
    owner = row.owner
    report = get(row.report_code)
    if not owner.is_active or report is None or not has_permission(owner, row.organization, report.permission):
        status = "LOST_RIGHT"
        row.active = False  # switched off and listed, not left on silently (D-BR-048 (13))
        _record(actor or owner, "switched_off", row)
    else:
        event = emit(
            EVENT,
            actor=actor,
            ref=(REF, str(row.pk)),
            context={
                "subject_user_id": str(owner.pk),
                "report": report.name_bn,
                "report_en": report.name_en,
                "date": today.isoformat(),
                "link": "/br/reports",
            },
        )
        status = _outcome(event)
    row.last_sent_on, row.last_status = today, status
    row.save(update_fields=["last_sent_on", "last_status", "active", "updated_at"])
    return status


def dispatch_due(today: date | None = None) -> dict[str, int]:
    """Beat job (07:00 Dhaka): mail every schedule that is due today. Safe to run twice in a day."""
    today = today or timezone.localdate()
    organization = org_services.br_organization()
    done = {"sent": 0, "skipped": 0}  # skipped: lost the right, no address, or the e-mail switched off
    rows = ReportSchedule.objects.filter(organization=organization, active=True).select_related("owner", "organization")
    for row in rows:
        if not is_due(row, today):
            continue
        try:
            with transaction.atomic():
                status = _send(row, today)
        except Exception:  # one broken schedule must not stop the others
            logger.exception("scheduled report failed", extra={"schedule": str(row.pk)})
            status = "ERROR"
            ReportSchedule.objects.filter(pk=row.pk).update(last_status="ERROR", last_sent_on=today)
        done["sent" if status == "SENT" else "skipped"] += 1
    return done


def send_now(actor: User, organization: Organization, pk: uuid.UUID) -> ReportSchedule:
    """The owner asks for the mail right away (for a first look); the schedule itself does not move."""
    row = one(actor, organization, pk)
    today = timezone.localdate()
    before = row.last_sent_on
    with transaction.atomic():
        status = _send(row, today, actor)
        row.last_sent_on = before
        row.save(update_fields=["last_sent_on", "updated_at"])
    if status == "NO_EMAIL":
        raise _invalid(
            "owner",
            "No e-mail was sent: there is no e-mail address, or the e-mail for this report is switched off.",
            "ইমেইল পাঠানো হয়নি: ঠিকানা নেই, অথবা এই রিপোর্টের ইমেইল বন্ধ আছে।",
            "no_email",
        )
    if status != "SENT":
        raise _invalid(
            "report_code", "You may no longer open this report.", "আপনি আর এই রিপোর্ট খুলতে পারেন না।", "lost_right"
        )
    return row


# ---------------------------------------------------------------- the file
def period_for(frequency: str, today: date) -> tuple[date, date]:
    """The period a scheduled period report covers when it is sent on `today`: yesterday for a daily schedule, the last
    seven days for a weekly one, the previous calendar month for a monthly one."""
    yesterday = today - timedelta(days=1)
    if frequency == Frequency.DAILY:
        return yesterday, yesterday
    if frequency == Frequency.WEEKLY:
        return today - timedelta(days=7), yesterday
    last_month_end = today.replace(day=1) - timedelta(days=1)
    return last_month_end.replace(day=1), last_month_end


def papers(delivery: Delivery) -> list[tuple[str, str, bytes]]:
    """The file that rides with the mail: the report built now, for the person the mail is addressed to."""
    if delivery.event_code != EVENT:
        return []
    row = ReportSchedule.objects.filter(pk=delivery.ref_id).select_related("organization").first()
    user = delivery.recipient
    report = get(row.report_code) if row else None
    if row is None or user is None or report is None or not has_permission(user, row.organization, report.permission):
        raise notify.AttachmentGone()  # the schedule is gone or the person lost the right since it was queued
    params = services_catalogue.params_from(row.params)
    if "from" in report.filters or "to" in report.filters:  # a period report covers the period the schedule is about
        params.day_from, params.day_to = period_for(row.frequency, timezone.localtime(delivery.created_at).date())
    table = services_catalogue.run(user, row.organization, report, params)
    header = services_catalogue.header_for(user, row.organization, report, params)
    fmt = row.fmt if row.fmt in report.formats else "pdf"
    name = f"{report.code}-{timezone.localdate().isoformat()}.{fmt}"
    return [(name, export.MIME[fmt], export.render(table, header, fmt))]


def register() -> None:
    notify.register_attachments(REF, papers)
