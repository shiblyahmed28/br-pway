# ruff: noqa: E501
"""br_reports: the monthly return workflow (6.3). Views and tasks stay thin; the rules live here.

draft (beat, day `br.return.draft_day`) -> SK checks -> SSAE submits -> locked, PDF + Excel kept and mailed to the
levels of `br.return.recipients`
due date passed, not submitted -> NOT_SUBMITTED, draft still mailed and flagged (`br.return.send_not_submitted`)
locked -> SSAE asks to re-open -> the approval engine (`br.chain.return_reopen`, default the DEN) -> REOPENED
Papers that still wait are shown before the submit (`selectors.waiting_papers`) and do not hold it up; afterwards they
follow the rule of the late entry (`br_store/services_dates.py`)."""

from __future__ import annotations

import calendar
import logging
import uuid
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.br_comms.models import Delivery, DeliveryStatus, NotifyChannel
from apps.br_comms.notify import services as notify
from apps.br_comms.notify.services import emit
from apps.br_org import holders
from apps.br_org import selectors as org_selectors
from apps.br_org import services as org_services
from apps.br_org.models import Office, OfficeRoleTemplate, OfficeStatus
from apps.br_store import rulebook, selectors_memo, services_memo
from apps.br_store.models import MemoKind
from apps.workflow import registry as workflow_registry
from apps.workflow.models import ApprovalInstance, InstanceStatus
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.digits import MONTHS_BN
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import bre1730, bre_render, lock, services_versions
from .models import CLOSED, EDITABLE, MonthlyReturn, ReturnStatus
from .numwords import bn_digits

logger = logging.getLogger(__name__)
TYPE = "br_return_reopen"
CHECK, SUBMIT, VIEW = "br.return.check", "br.return.submit", "br.reports.view"
REF = "br_reports.return"
RECIPIENTS = "br.return.recipients"
LEVELS = {"sub_division": "SUBDIV", "division": "DIV", "zone": "ZONE", "hq": "HQ"}  # the setting -> `OfficeLevel.code`


def month_before(year: int, month: int) -> tuple[int, int]:
    return (year - 1, 12) if month == 1 else (year, month - 1)


def month_after(year: int, month: int) -> tuple[int, int]:
    return (year + 1, 1) if month == 12 else (year, month + 1)


def month_label(year: int, month: int, lang: str = "bn") -> str:
    if lang == "en":
        return f"{date(year, month, 1):%B %Y}"
    return f"{MONTHS_BN[month - 1]} {bn_digits(year)}"


def _setting(organization: Organization, key: str) -> Any:
    return settings_selectors.get(key, org=organization)


def due_date(organization: Organization, year: int, month: int) -> date:
    """The due day of the month after the return's month."""
    ny, nm = month_after(year, month)
    return date(ny, nm, min(int(_setting(organization, "br.return.due_day")), calendar.monthrange(ny, nm)[1]))


def _record(actor: User | None, action: str, ret: MonthlyReturn, **after: Any) -> None:
    audit.record(
        actor, f"br_reports.return.{action}", ret, {"after": after} if after else {}, organization=ret.organization
    )


def _context(ret: MonthlyReturn, **more: Any) -> dict[str, Any]:
    return {
        "month": month_label(ret.year, ret.month),
        "month_bn": month_label(ret.year, ret.month),
        "month_en": month_label(ret.year, ret.month, "en"),
        "office": ret.office.display_code,
        "due_on": ret.due_on.isoformat(),
        **more,
    }


def _own(actor: User, organization: Organization, pk: uuid.UUID, perm: str, *, lock_row: bool = True) -> MonthlyReturn:
    query = MonthlyReturn.objects.filter(
        organization=organization, pk=pk, office__in=org_selectors.office_qs(actor, organization, perm)
    ).select_related("office")
    if lock_row:
        query = query.select_for_update(of=("self",))
    found = query.first()
    if found is None:
        raise NotFoundError()
    return found


def _invalid(field: str, en: str, bn: str, code: str) -> ValidationFailed:
    return ValidationFailed(en, message_bn=bn, details=[{"field": field, "code": code, "message": en}])


# ---------------------------------------------------------------- the beat jobs
def _stores(organization: Organization) -> Any:
    return Office.objects.filter(
        organization=organization,
        warehouse__isnull=False,
        status=OfficeStatus.LIVE,  # D-BR-048 (15)
    )


def _months_to_draft(store: Office, last: tuple[int, int], *, draft_day: bool) -> list[tuple[int, int]]:
    """The months up to `last` this store still has no return for, from its first return or the month it went live,
    whichever is earlier. `last` is always one of them; it waits for the draft day."""
    have = set(MonthlyReturn.objects.filter(office=store).values_list("year", "month"))
    live = timezone.localtime(store.live_since) if store.live_since else None
    month = min([last, *have, *([(live.year, live.month)] if live else [])])
    missing = []
    while month <= last:
        if month not in have and (month != last or draft_day):
            missing.append(month)
        month = month_after(*month)
    return missing


def draft_all(today: date | None = None, office: Office | None = None) -> int:
    """On or after `br.return.draft_day`, make last month's draft for every store that has none, and at any day the draft
    of an older month that was missed while the server stood still. Returns how many were made. Safe to run every day.
    With `office` only that store."""
    today = today or timezone.localdate()
    organization = org_services.br_organization()
    draft_day = today.day >= int(_setting(organization, "br.return.draft_day"))
    last = month_before(today.year, today.month)
    made = 0
    for store in [office] if office is not None else _stores(organization):
        for year, month in _months_to_draft(store, last, draft_day=draft_day):
            with transaction.atomic():  # the draft and its message, or neither
                ret, created = MonthlyReturn.objects.get_or_create(
                    organization=organization, office=store, year=year, month=month,
                    defaults={"due_on": due_date(organization, year, month), "drafted_at": timezone.now()},
                )  # fmt: skip
                if created:
                    made += 1
                    _record(None, "drafted", ret)
                    emit(
                        "br.return.drafted",
                        office=store,
                        actor=None,
                        ref=(REF, str(ret.pk)),
                        context=_context(ret, link="/br/monthly"),
                    )
    return made


def remind_all(today: date | None = None) -> int:
    """Once a day, tell the store of every return not yet submitted that is within `br.return.reminder_days_before` days
    of its due date (and after it). Returns how many reminders went out."""
    today = today or timezone.localdate()
    organization = org_services.br_organization()
    ahead = int(_setting(organization, "br.return.reminder_days_before"))
    rows = MonthlyReturn.objects.filter(
        organization=organization, status__in=(*EDITABLE, ReturnStatus.CHECKED)
    ).select_related("office")
    sent = 0
    for ret in rows:
        if (ret.due_on - today).days > ahead or ret.reminded_on == today:
            continue
        with transaction.atomic():
            # whoever writes the day first sends it: a second run at the same moment finds it written
            mine = MonthlyReturn.objects.filter(pk=ret.pk, status=ret.status).exclude(reminded_on=today)
            if not mine.update(reminded_on=today, updated_at=timezone.now()):
                continue
            emit("br.return.reminder", office=ret.office, actor=None, ref=(REF, str(ret.pk)),
                 context=_context(ret, days_left=(ret.due_on - today).days, link="/br/monthly"))  # fmt: skip
        sent += 1
    return sent


def sweep_due(today: date | None = None, *, office: Office | None = None) -> int:
    """After the due date an unsubmitted return becomes NOT_SUBMITTED. With `br.return.send_not_submitted` the draft is
    still mailed to the chain, flagged. `office` limits it to one store. Returns how many were flagged."""
    today = today or timezone.localdate()
    organization = org_services.br_organization()
    send = bool(_setting(organization, "br.return.send_not_submitted"))
    flagged = 0
    due = MonthlyReturn.objects.filter(
        organization=organization, status__in=(ReturnStatus.DRAFT, ReturnStatus.CHECKED), due_on__lt=today
    )
    for ret in (due.filter(office=office) if office else due).select_related("office"):
        with transaction.atomic():
            # re-read under lock: a submit that landed while this loop ran must not be overwritten
            fresh = (
                MonthlyReturn.objects.select_for_update(of=("self",))
                .select_related("office")
                .filter(pk=ret.pk, status__in=(ReturnStatus.DRAFT, ReturnStatus.CHECKED))
                .first()
            )
            if fresh is None:
                continue
            ret = fresh
            ret.status, ret.was_late = ReturnStatus.NOT_SUBMITTED, True
            ret.save(update_fields=["status", "was_late", "updated_at"])
            _record(None, "not_submitted", ret, sent=send)
            if send:
                _send(ret, "br.return.not_submitted", None)
            else:
                emit(
                    "br.return.not_submitted",
                    office=ret.office,
                    actor=None,
                    ref=(REF, str(ret.pk)),
                    context=_context(ret, link="/br/monthly"),
                )
            flagged += 1
    return flagged


# ---------------------------------------------------------------- the steps
def _check_continuity(ret: MonthlyReturn, data: Any) -> None:
    """D-BR-048 (14): the opening balance must equal last month's closing."""
    prev_year, prev_month = month_before(ret.year, ret.month)
    before = bre1730.build_return(ret.office, prev_year, prev_month)
    closing = {(s.pool_code, r.item_code, r.grade): r.closing for s in before.sections for r in s.rows}
    moved = sorted(
        {
            r.item_code
            for s in data.sections
            for r in s.rows
            if (s.pool_code, r.item_code, r.grade) in closing
            and r.opening != closing[(s.pool_code, r.item_code, r.grade)]
        }
    )
    if moved:
        raise _invalid(
            "rows",
            f"The opening balance differs from last month's closing for {', '.join(moved[:5])}.",
            "প্রারম্ভিক মজুদ গত মাসের সমাপনী মজুদের সঙ্গে মেলে না।",
            "opening_mismatch",
        )


def keeper_work(actor: User, office: Office) -> bool:
    """The In-Charge does the keeper's part of the return only in a store without a keeper (docs/WORKFLOW.md)."""
    return not holders.has_keeper(office) or actor.pk not in holders.holder_ids(office, ["SSAE"])


@transaction.atomic
def check(actor: User, organization: Organization, pk: uuid.UUID) -> MonthlyReturn:
    """The Store Keeper's check: the figures must be sound (no closing balance below nothing). DRAFT, NOT_SUBMITTED or
    REOPENED become CHECKED."""
    ret = _own(actor, organization, pk, CHECK)
    if not keeper_work(actor, ret.office):
        raise PermissionDeniedError(
            "The Store Keeper checks the return of this store.",
            message_bn="এই স্টোরের রিটার্ন স্টোর কিপার যাচাই করবেন।",
        )
    if ret.status not in EDITABLE:
        raise InvalidState()
    data = bre1730.build_return(ret.office, ret.year, ret.month)
    bad = [r.item_code for s in data.sections for r in s.rows if r.closing < 0]
    if bad:
        raise _invalid(
            "rows",
            f"Closing stock is below nothing for {', '.join(sorted(set(bad))[:5])}.",
            "সমাপনী মজুদ শূন্যের নিচে।",
            "negative_closing",
        )
    _check_continuity(ret, data)
    ret.status, ret.checked_by, ret.checked_at = ReturnStatus.CHECKED, actor, timezone.now()
    ret.save()
    _record(actor, "checked", ret)
    return ret


@transaction.atomic
def submit(actor: User, organization: Organization, pk: uuid.UUID) -> MonthlyReturn:
    """The Store In-Charge's submit of a checked return: locks the month, keeps this version with its PDF and Excel, and
    mails both to the levels of `br.return.recipients`, recording who was sent it."""
    ret = _own(actor, organization, pk, SUBMIT)
    if ret.status != ReturnStatus.CHECKED:
        raise InvalidState()
    now = timezone.now()
    ret.was_late = ret.was_late or timezone.localdate() > ret.due_on
    ret.submitted_by, ret.submitted_at = actor, now
    ret.status, ret.locked_at = ReturnStatus.LOCKED, now
    above = ret.office.parent
    receiver = (above.name_bn, above.name_en) if above else ("", "")
    ret.memo_no = services_memo.give(
        ret.office, MemoKind.MONTHLY_RETURN, ("monthly_return", ret.pk), receiver, actor=actor
    ).number
    ret.save()
    _record(actor, "submitted", ret, locked=True, late=ret.was_late, memo_no=ret.memo_no)
    event_id = _send(ret, "br.return.submitted", actor)
    services_versions.create(ret, event_id)
    return ret


def left_out(organization: Organization, code: str) -> set[tuple[str, str]]:
    """The cells of the matrix (recipient kind, channel) that `br.return.recipients` switches off: an office level that
    was taken out gets no return. Of a return that is not in, it still hears so, but gets no papers."""
    wanted = {LEVELS[x] for x in _setting(organization, RECIPIENTS)}
    channels = NotifyChannel.values if code == "br.return.submitted" else [NotifyChannel.EMAIL]
    posts = OfficeRoleTemplate.objects.filter(level__code__in=set(LEVELS.values()) - wanted)
    return {
        (f"{kind}:{post}", str(channel))
        for post in posts.values_list("post", flat=True)
        for kind in ("SCOPE_POST", "OFFICE_POST")
        for channel in channels
    }


def _send(ret: MonthlyReturn, code: str, actor: User | None) -> uuid.UUID | None:
    """Emit the mail event for this return and record who it went to (the deliveries carry the papers, see `papers`)."""
    event_id = emit(
        code, office=ret.office, actor=actor, ref=(REF, str(ret.pk)), context=_context(ret, link="/br/monthly"),
        leave_out=left_out(ret.organization, code),
    )  # fmt: skip
    ret.sent_at = timezone.now()
    ret.sent_to = _recipients(event_id)
    ret.save(update_fields=["sent_at", "sent_to", "updated_at"])
    return event_id


def _recipients(event_id: Any) -> list[dict[str, str]]:
    if event_id is None:
        return []
    seen: dict[str, dict[str, str]] = {}
    for d in (
        Delivery.objects.filter(event_id=event_id, channel=NotifyChannel.EMAIL, recipient__isnull=False)
        .exclude(status=DeliveryStatus.SKIPPED)  # no address, or the e-mail switched off: nobody was mailed
        .select_related("recipient")
    ):
        seen.setdefault(str(d.recipient_id), {"user": str(d.recipient_id), "name": d.recipient.display_name or d.recipient.username, "email": d.address})  # type: ignore[union-attr]
    return list(seen.values())


def papers(delivery: Delivery) -> list[tuple[str, str, bytes]]:
    """The PDF and Excel that ride with the mail of a return: of a submitted one the kept files of that submit, also when
    the month was opened again before the mail left; of one that is not in, the draft as it stands."""
    if delivery.event_code not in ("br.return.submitted", "br.return.not_submitted"):
        return []
    ret = MonthlyReturn.objects.filter(pk=delivery.ref_id).select_related("office", "organization").first()
    person = delivery.recipient
    if (
        ret is None
        or person is None
        or not person.is_active
        or not org_selectors.office_qs(person, ret.organization, VIEW).filter(pk=ret.office_id).exists()
    ):
        raise notify.AttachmentGone()  # the person no longer reaches this store: the papers are not sent
    if delivery.event_code == "br.return.submitted":
        version = ret.versions.filter(event_id=delivery.event_id).first() or ret.versions.last()
        if version is None:
            raise notify.AttachmentGone()
        files = [services_versions.file(version, fmt) for fmt in ("pdf", "xlsx")]
    else:
        data = bre1730.build_return(ret.office, ret.year, ret.month)
        files = [
            (bre_render.file_name(data, "pdf"), bre_render.pdf(data)),
            (bre_render.file_name(data, "xlsx"), bre_render.xlsx(data)),
        ]
    return [
        (name, services_versions.KINDS[fmt], body) for fmt, (name, body) in zip(("pdf", "xlsx"), files, strict=True)
    ]


def remind(actor: User, organization: Organization, pk: uuid.UUID) -> MonthlyReturn:
    """A monitoring officer's reminder to the store of a return that is not yet in."""
    ret = _own(actor, organization, pk, VIEW)
    if ret.status in CLOSED or ret.status == ReturnStatus.LOCKED:
        raise InvalidState()
    emit(
        "br.return.reminder",
        office=ret.office,
        actor=actor,
        ref=(REF, str(ret.pk)),
        context=_context(ret, link="/br/monthly"),
    )
    _record(actor, "reminded", ret)
    return ret


# ---------------------------------------------------------------- re-open (core approval engine)
@transaction.atomic
def request_reopen(actor: User, organization: Organization, pk: uuid.UUID, reason: str) -> MonthlyReturn:
    ret = _own(actor, organization, pk, SUBMIT)
    if ret.status not in (ReturnStatus.LOCKED, ReturnStatus.SUBMITTED):
        raise InvalidState()
    if not reason.strip():
        raise _invalid("reason", "Say why the return must be opened.", "কেন খুলতে হবে তা লিখুন।", "required")
    ret.status, ret.reopen_reason, ret.updated_by = ReturnStatus.REOPEN_REQUESTED, reason.strip()[:300], actor
    ret.save()
    instance = rulebook.ask(actor, organization, "return_reopen", ret.office, ret.pk, written_by=_writers(ret))
    assert instance is not None  # a month is never opened without an answer
    _record(actor, "reopen_requested", ret, reason=ret.reopen_reason)
    if instance.status == InstanceStatus.PENDING:
        emit("br.return.reopen_requested", office=ret.office, actor=actor, ref=(REF, str(ret.pk)),
             context=_context(ret, approver_user_ids=[str(u) for u in instance.waiting_on], reason=ret.reopen_reason, link="/br/approvals"))  # fmt: skip
    return ret


def _instance(organization: Organization, pk: uuid.UUID) -> ApprovalInstance:
    found = ApprovalInstance.objects.filter(
        organization=organization, document_type=TYPE, document_id=pk, status=InstanceStatus.PENDING
    ).first()
    if found is None:
        raise InvalidState()
    return found


@transaction.atomic
def answer(actor: User, organization: Organization, pk: uuid.UUID, action: str, comment: str) -> MonthlyReturn:
    """The approver's `APPROVE` or `REJECT` of a re-open request."""
    ret = MonthlyReturn.objects.select_for_update(of=("self",)).filter(organization=organization, pk=pk).first()
    if ret is None or ret.status != ReturnStatus.REOPEN_REQUESTED:
        raise NotFoundError() if ret is None else InvalidState()
    if action == "REJECT" and not comment.strip():
        raise _invalid("comment", "Say why.", "কারণ লিখুন।", "required")
    engine.act(actor, organization, _instance(organization, pk).pk, action, comment)
    return MonthlyReturn.objects.select_related("office").get(pk=pk)


def _writers(ret: MonthlyReturn) -> frozenset[uuid.UUID]:
    """Who sent the month and who asks to open it again."""
    return rulebook.writers(ret.submitted_by_id, ret.updated_by_id)


def _load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
    ret = (
        MonthlyReturn.objects.filter(organization=organization, pk=pk)
        .select_for_update(of=("self",))
        .select_related("office")
        .first()
    )
    if ret is None:
        return None
    return workflow_registry.DocumentInfo(
        number=f"RET-{ret.office.display_code}-{ret.year}-{ret.month:02d}", title=f"B.R.E/1730 {ret.office.display_code} {ret.year}-{ret.month:02d}",
        version=ret.reopen_count + 1, open_for_approval=ret.status == ReturnStatus.REOPEN_REQUESTED,
        warehouse_id=ret.office.warehouse_id, requester_id=ret.updated_by_id,  # type: ignore[arg-type]
        authors=_writers(ret),
    )  # fmt: skip


def _on_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    ret = MonthlyReturn.objects.select_for_update().select_related("office").get(pk=pk)
    services_versions.close(ret, actor)  # what was sent is kept before a figure can change
    ret.status, ret.locked_at, ret.reopen_count, ret.updated_by = (
        ReturnStatus.REOPENED,
        None,
        ret.reopen_count + 1,
        actor,
    )
    ret.memo_no = ""
    services_memo.cancel(actor, "monthly_return", ret.pk, f"{selectors_memo.REOPENED}: {ret.reopen_reason}")
    ret.save()
    _record(actor, "reopened", ret, comment=comment)


def _on_rejected(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    ret = MonthlyReturn.objects.select_for_update().select_related("office").get(pk=pk)
    ret.status, ret.updated_by = (ReturnStatus.LOCKED if ret.locked_at else ReturnStatus.SUBMITTED), actor
    ret.save()
    _record(actor, "reopen_refused", ret, comment=comment)


def register() -> None:
    from apps.inventory.services import posting

    workflow_registry.register(
        workflow_registry.DocumentType(
            code=TYPE, name_en="Re-open a monthly return", name_bn="মাসিক রিটার্ন পুনরায় খোলা",
            approve_permission="br.return.reopen_approve", submit_permission=SUBMIT, load=_load,
            on_approved=_on_approved, on_rejected=_on_rejected, on_returned=_on_rejected,
            link=lambda pk: "/br/monthly", announces_outcome=False,
        )
    )  # fmt: skip
    posting.on_posted(lock.on_posted)
    notify.register_attachments(REF, papers)
