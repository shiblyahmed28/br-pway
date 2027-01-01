"""br_reports: read-only queries of the monthly return (6.3). Scope comes from `br_org.selectors.office_qs`."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date
from typing import Any

from django.db.models import Q, QuerySet

from apps.br_comms.models import MatrixCell, NotifyChannel
from apps.br_comms.notify import recipients as notify_recipients
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Employee, Office
from apps.br_store.models import BrIssueInfo, BrReceiptInfo, IssueStage, ReceiptStage
from apps.br_store.selectors_status import names
from apps.inventory.models import StockPool
from apps.workflow import selectors as workflow_selectors
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.models import Organization

from . import bre1730, services
from .models import SENT, MonthlyReturn

VIEW = "br.reports.view"


def returns(user: User, organization: Organization, perm: str) -> QuerySet[MonthlyReturn]:
    return MonthlyReturn.objects.filter(
        organization=organization, office__in=org_selectors.office_qs(user, organization, perm)
    ).select_related("office")


def one(user: User, organization: Organization, perm: str, pk: uuid.UUID) -> MonthlyReturn:
    found = returns(user, organization, perm).filter(pk=pk).first()
    if found is None:
        raise NotFoundError()
    return found


def will_send_to(ret: MonthlyReturn) -> list[dict[str, str]]:
    """Who the mail of `br.return.submitted` would reach now: the people the matrix names for the store's office,
    without the levels taken out in `br.return.recipients`."""
    off = {kind for kind, _ in services.left_out(ret.organization, "br.return.submitted")}
    kinds = sorted(
        kind
        for kind in MatrixCell.objects.filter(
            event_code="br.return.submitted", enabled=True, channel=NotifyChannel.EMAIL
        ).values_list("recipient_kind", flat=True)
        if kind not in off
    )
    seen: dict[str, dict[str, str]] = {}
    for kind in kinds:
        for person in notify_recipients.resolve(
            kind, organization=ret.organization, office=ret.office, actor=None, context={}
        ):
            seen.setdefault(str(person.pk), {"user": str(person.pk), "name": person.display_name or person.username})
    return _named(list(seen.values()))


Names = dict[uuid.UUID, dict[str, str]]


def _named(people: list[dict[str, str]], known: Names | None = None) -> list[dict[str, str]]:
    """The people of the mail with their names in Bangla and English."""
    known = names({uuid.UUID(x["user"]) for x in people}) if known is None else known
    out = []
    for x in people:
        person = known.get(uuid.UUID(x["user"]), {"by_bn": x["name"], "by_en": x["name"]})
        out.append({**x, "name_bn": person["by_bn"], "name_en": person["by_en"]})
    return out


def rows(returns: Iterable[MonthlyReturn]) -> list[dict[str, Any]]:
    """What the list shows. People stand there by their name in Bangla and English, as in the approvals (14.2)."""
    returns = list(returns)
    ids = {pk for ret in returns for pk in bre1730.signers(ret) if pk}
    known = names(ids | {uuid.UUID(x["user"]) for ret in returns for x in ret.sent_to})
    return [_row(ret, known) for ret in returns]


def _row(ret: MonthlyReturn, known: Names) -> dict[str, Any]:
    office: Office = ret.office
    nobody = {"by_bn": "", "by_en": ""}
    checked, sent = (known.get(pk, nobody) if pk else nobody for pk in bre1730.signers(ret))
    return {
        "id": str(ret.pk), "office": office.key, "office_code": office.display_code, "office_name_bn": office.name_bn,
        "office_name_en": office.name_en, "year": ret.year, "month": ret.month, "status": ret.status,
        "due_on": ret.due_on.isoformat(), "was_late": ret.was_late, "drafted_at": ret.drafted_at,
        "checked_by_bn": checked["by_bn"], "checked_by_en": checked["by_en"], "checked_at": ret.checked_at,
        "submitted_by_bn": sent["by_bn"], "submitted_by_en": sent["by_en"], "submitted_at": ret.submitted_at,
        "locked_at": ret.locked_at, "sent_at": ret.sent_at, "sent_to": _named(ret.sent_to, known),
        "reopen_reason": ret.reopen_reason, "reopen_count": ret.reopen_count, "memo_no": ret.memo_no,
    }  # fmt: skip


def waiting_papers(ret: MonthlyReturn, actor: User) -> list[dict[str, Any]]:
    """Issues and receipts whose real date lies in the month of the return, or before it, and that still wait: they are
    not in its figures. Shown before the submit, never in its way; after it they count as a late entry. `link` leads to
    the question for whom it waits, to the list for the people of the store, else nowhere."""
    if ret.status in SENT:
        return []
    year, month = services.month_after(ret.year, ret.month)
    ends = date(year, month, 1)
    open_stages = (IssueStage.WAITING_INCHARGE, IssueStage.WAITING_TIER, IssueStage.READY)
    issues = BrIssueInfo.objects.filter(office=ret.office, stage__in=open_stages, real_date__lt=ends)
    receipts = BrReceiptInfo.objects.filter(
        office=ret.office, stage=ReceiptStage.WAITING_INCHARGE, received_on__lt=ends
    )
    found = [
        (
            "ISSUE",
            x.document,
            x.real_date,
            x.stage,
            (x.employee.name_bn, x.employee.name_en) if x.employee else ("", ""),
        )
        for x in issues.select_related("document", "employee")
    ]
    found += [
        ("RECEIPT", x.document, x.received_on, x.stage, (x.from_whom, x.from_whom))
        for x in receipts.select_related("document")
    ]
    mine = set(
        workflow_selectors.inbox(actor, ret.organization)
        .filter(document_id__in=[document.pk for _, document, *_ in found])
        .values_list("document_id", flat=True)
    )
    pages = {
        kind: page if org_selectors.office_qs(actor, ret.organization, perm).filter(pk=ret.office_id).exists() else ""
        for kind, page, perm in (
            ("ISSUE", "/br/out", "br.store.issue"),
            ("RECEIPT", "/br/in/list", "br.store.receive"),
        )
    }
    return [
        {
            "id": str(document.pk), "kind": kind, "number": document.number, "real_date": day.isoformat(),
            "who_bn": who[0] or who[1], "who_en": who[1] or who[0], "stage": stage,
            "link": f"/br/approvals?id={document.pk}" if document.pk in mine else pages[kind],
        }
        for kind, document, day, stage, who in sorted(found, key=lambda x: (x[2], x[1].created_at))
    ]  # fmt: skip


def versions(ret: MonthlyReturn) -> list[dict[str, Any]]:
    """Every submit of the month, the newest first: who and when, its number, to whom, and why it was opened again."""
    rows = list(ret.versions.order_by("-number"))
    people = {pk for v in rows for pk in (v.checked_by_id, v.submitted_by_id, v.reopened_by_id) if pk}
    known = names(people | {uuid.UUID(x["user"]) for v in rows for x in v.sent_to})
    nobody = {"by_bn": "", "by_en": ""}

    def who(label: str, pk: uuid.UUID | None) -> dict[str, str]:
        person = known.get(pk, nobody) if pk else nobody
        return {f"{label}_bn": person["by_bn"], f"{label}_en": person["by_en"]}

    return [
        {
            "number": v.number, "memo_no": v.memo_no, "was_late": v.was_late,
            **who("checked_by", v.checked_by_id), "checked_at": v.checked_at,
            **who("submitted_by", v.submitted_by_id), "submitted_at": v.submitted_at,
            "sent_to": _named(v.sent_to, known),
            **who("reopened_by", v.reopened_by_id), "reopened_at": v.reopened_at, "reopen_reason": v.reopen_reason,
        }
        for v in rows
    ]  # fmt: skip


def detail(ret: MonthlyReturn, actor: User) -> dict[str, Any]:
    """The row plus what the screen shows: pool tabs with their row counts, who will receive it, the papers that still
    wait, and every version that was sent."""
    data = bre1730.build_return(ret.office, ret.year, ret.month)
    english = dict(StockPool.objects.filter(organization=ret.organization_id).values_list("code", "name_en"))
    return {
        **rows([ret])[0],
        "pools": [
            {"code": s.pool_code, "name_bn": s.pool_name_bn, "name_en": english[s.pool_code], "rows": len(s.rows)}
            for s in data.form
        ],
        "will_send_to": will_send_to(ret),
        "waiting": waiting_papers(ret, actor),
        "versions": versions(ret),
        "may_check": services.keeper_work(actor, ret.office),
    }


def schedule_people(actor: User, organization: Organization, q: str = "", limit: int = 20) -> list[dict[str, Any]]:
    """Whom the actor may set a report schedule for: people with a login in the offices the actor sees reports of.
    The HR list is not theirs to read, so this gives only the name and the post."""
    people = Employee.objects.filter(
        organization=organization, user__is_active=True, office__in=org_selectors.office_qs(actor, organization, VIEW)
    ).select_related("designation")
    if text := q.strip():
        people = people.filter(Q(name_bn__icontains=text) | Q(name_en__icontains=text))
    return [
        {
            "user_id": str(e.user_id), "name_bn": e.name_bn, "name_en": e.name_en or e.name_bn,
            "designation_name_bn": e.designation.name_bn if e.designation else "",
            "designation_name_en": e.designation.name_en if e.designation else "",
        }
        for e in people.order_by("name_en", "name_bn")[:limit]
    ]  # fmt: skip
