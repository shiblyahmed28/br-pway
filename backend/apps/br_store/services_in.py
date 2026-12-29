# ruff: noqa: E501
"""br_store: stock in (4.4). Six variants of a receipt into a store: against a purchase requisition, from a project, a
contract or a section rehabilitation (S A Return stock with its source batch), recovered after work (linked to the
issue it follows) and direct.

The lines live in a core stock document (kind STOCK_IN, BR's own permission `br.store.receive`); `BrReceiptInfo` holds
the variant and the stage. Papers are attached through core's files service. Flow: draft -> submit -> the steps
of the rule book (`rulebook.py`, `stock_in`: the Store In-Charge checks, the AEN/SAEN approves) -> posted through core.
Stock changes only through core posting."""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, cast

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.br_comms.notify.services import emit
from apps.br_org.models import Office
from apps.inventory.models import DocumentState, StockDocument, StockDocumentLine, StockGrade, StockPool
from apps.inventory.services.documents import drafts, stock_in
from apps.workflow import registry as workflow_registry
from apps.workflow.models import InstanceStatus
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError, ValidationFailed
from core.files.models import Attachment
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import hooks, rulebook, services_dates
from .models import (
    BrIssueInfo,
    BrReceiptInfo,
    BrReturn,
    IssueStage,
    ReceiptKind,
    ReceiptStage,
    RecoveryLink,
    SourceBatch,
    SourceKind,
)
from .selectors import standing
from .services_out import _invalid, _read_lines, _uuid, _version, _wh

RECEIVE = "br.store.receive"
INCHARGE_TYPE = "br_stock_in_incharge"  # the code of the first build; it covers the AEN/SAEN step too
APPROVE = "br.stock_in.approve"
OWNER_TYPE = "br_store.stockin"
BATCH_FIELDS = ("title_bn", "reference_no", "date", "is_active")
SOURCE_KINDS = (ReceiptKind.PROJECT, ReceiptKind.CONTRACT, ReceiptKind.SECTION_REHAB)
PAPER_KINDS = tuple(k for k in ReceiptKind.values if k != ReceiptKind.RECOVERED)  # at least one paper
BOUGHT = (ReceiptKind.AGAINST_PR, ReceiptKind.CONTRACT, ReceiptKind.DIRECT)  # a rate is required
RECOVERED_GRADES = ("SH", "US")
RATE_MAX = Decimal(10) ** 9
ZERO = Decimal(0)

KIND = replace(stock_in.KIND, permission=RECEIVE, source_doc_type="br.stock_in")


def _rate(raw: Any, number: int, required: bool) -> Decimal | None:
    text = "" if raw is None else str(raw).strip()
    if text == "":
        if required:
            raise _invalid(f"lines[{number}].rate", "Enter the unit rate.", "একক দর লিখুন।", "rate_required")
        return None
    try:
        value = Decimal(text.translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")))
    except InvalidOperation:
        raise _invalid(f"lines[{number}].rate", "Enter a number.", "সংখ্যা লিখুন।", "number") from None
    if not value.is_finite() or value < 0 or value >= RATE_MAX:
        raise _invalid(f"lines[{number}].rate", "The rate is not valid.", "দর সঠিক নয়।", "rate_range")
    return value.quantize(Decimal("0.01"))


def _date(raw: Any, field: str) -> date:
    if not raw:
        return timezone.localdate()
    try:
        return date.fromisoformat(str(raw))
    except ValueError:
        raise _invalid(field, "Enter a date like 2026-12-17.", "তারিখ লিখুন, যেমন ২০২৬-১২-১৭।", "date") from None


def _batch(
    actor: User, organization: Organization, office: Office, kind: str, data: dict[str, Any], keeps: Any = None
) -> SourceBatch:
    """An existing batch of this store, or a new one made from `{title_bn, reference_no, date}`. A finished one is
    refused, except for the receipt that already has it (`keeps`)."""
    if data.get("id"):
        found = SourceBatch.objects.filter(organization=organization, office=office, pk=_uuid(data["id"])).first()
        if found is None:
            raise _invalid("source.id", "Source not found.", "উৎস পাওয়া যায়নি।", "not_found")
        if not found.is_active and found.pk != keeps:
            raise _invalid("source.id", "This source is finished.", "এই উৎস শেষ হয়ে গেছে।", "retired")
        return found
    title = str(data.get("title_bn", "")).strip()
    if not title:
        raise _invalid(
            "source.title_bn",
            "Name the project, contract or section.",
            "প্রকল্প, চুক্তি বা সেকশনের নাম লিখুন।",
            "required",
        )
    return SourceBatch.objects.create(
        organization=organization, office=office, kind=kind, title_bn=title[:200],
        reference_no=str(data.get("reference_no", ""))[:80], date=_date(data.get("date"), "source.date") if data.get("date") else None,
        created_by=actor, updated_by=actor,
    )  # fmt: skip


def _issue_of(organization: Organization, office: Office, raw: Any) -> BrIssueInfo:
    info = BrIssueInfo.objects.filter(
        organization=organization, office=office, document_id=_uuid(raw), stage=IssueStage.POSTED
    ).first()
    if info is None:
        raise _invalid(
            "issue", "Choose a posted issue of this store.", "এই স্টোরের একটি সম্পন্ন ইস্যু বেছে নিন।", "not_found"
        )
    if not info.expects_recovery:
        raise _invalid(
            "issue",
            "This issue expects no recovered material.",
            "এই ইস্যুতে উদ্ধারকৃত মাল আশা করা হয়নি।",
            "no_recovery_expected",
        )
    return info


def recovery_state(info: BrIssueInfo) -> dict[str, Any] | None:
    """`None` when no recovery was expected; else what is expected (nothing entered: as much old as new was handed out,
    or unknown when the items are measured in different units),
    what came back unused and as S/H and U/S, what is still open, and `due` (the badge). Items that come back unused
    replaced nothing, so no old piece is expected for them."""
    if not info.expects_recovery:
        return None
    came = StockDocumentLine.objects.filter(document__br_receipt__issue=info, document__br_receipt__stage=ReceiptStage.POSTED)  # fmt: skip
    by_grade = dict(came.values_list("grade__code").annotate(t=Sum("qty")).order_by())
    received = sum(by_grade.values(), ZERO)
    out = list(info.document.lines.values_list("item__base_uom", "qty"))
    issued = sum((q for _, q in out), ZERO) if len({uom for uom, _ in out}) == 1 else None
    unused = standing(BrReturn.objects.filter(issue=info)).aggregate(t=Sum("qty"))["t"] or ZERO
    given = info.expected_recovery_qty
    whole = issued if given is None else given
    expected = None if whole is None else max(whole - unused, ZERO)
    closed = info.recovery_closed_at is not None or (expected is not None and received >= expected)
    return {
        "expected": given,
        "issued": issued,
        "unused": unused,
        "sh": by_grade.get("SH", ZERO),
        "us": by_grade.get("US", ZERO),
        "open": ZERO if closed else None if expected is None else expected - received,
        "received": received,
        "closed": closed,
        "due": info.stage == IssueStage.POSTED and not closed,
    }


# ---------------------------------------------------------------- create and change
def _prepare(
    actor: User, organization: Organization, office: Office, data: dict[str, Any], keeps: Any = None
) -> dict[str, Any]:
    """Everything checked, nothing written but a new source batch (inside the caller's transaction)."""
    if office.warehouse_id is None or office.organization_id != organization.pk:
        raise NotFoundError()
    kind = str(data.get("kind", ""))
    if kind not in ReceiptKind.values:
        raise _invalid("kind", "Choose where the items came from.", "মাল কোথা থেকে এলো তা বাছাই করুন।", "required")
    header = data.get("header") or {}

    rate_needed = kind in rate_kinds(organization)
    rows = list(data.get("lines") or [])
    if kind in SOURCE_KINDS:
        rows = [{**r, "pool": r.get("pool") or "SAR"} for r in rows]
    if kind == ReceiptKind.RECOVERED:
        rows = [{**r, "pool": r.get("pool") or "SAR"} for r in rows]
    lines = _read_lines(organization, office, rows)
    out: dict[str, Any] = {
        "kind": kind,
        "lines": lines,
        "rates": [_rate(r.get("rate"), n, rate_needed) for n, r in enumerate(rows, start=1)],
    }
    if kind in SOURCE_KINDS and any(x.pool.code != "SAR" for x in lines):
        raise _invalid(
            "lines",
            "Material from a project, contract or section goes to S A Return stock.",
            "প্রকল্প, চুক্তি বা সেকশনের মাল এস এ রিটার্ন স্টকে যায়।",
            "pool_must_be_sar",
        )
    if kind == ReceiptKind.RECOVERED and any(x.grade.code not in RECOVERED_GRADES for x in lines):
        raise _invalid(
            "lines", "Recovered material is S/H or U/S.", "উদ্ধারকৃত মাল এস/এইচ বা ইউ/এস।", "grade_must_be_used"
        )
    out["source"] = (
        _batch(actor, organization, office, kind, header.get("source") or {}, keeps) if kind in SOURCE_KINDS else None
    )
    out["issue"] = _issue_of(organization, office, header.get("issue")) if kind == ReceiptKind.RECOVERED else None
    pr = str(header.get("pr_ref", "")).strip()
    if kind == ReceiptKind.AGAINST_PR and not pr:
        raise _invalid(
            "header.pr_ref", "Enter the purchase requisition number.", "ক্রয় চাহিদার নম্বর লিখুন।", "required"
        )
    if kind == ReceiptKind.AGAINST_PR:
        hooks.check_receipt(office, pr, lines, str(header.get("pool_reason", "")))
    received_on = services_dates.read(header.get("received_on"), "header.received_on")
    late_reason = services_dates.reason(office, received_on, header.get("late_reason"), "header.late_reason")
    services_dates.counting_day(office, received_on)  # refused when even this month is submitted
    out.update(pr_ref=pr[:60], received_on=received_on, late_reason=late_reason,
               pool_reason=str(header.get("pool_reason", "")).strip()[:500],
               from_whom=str(header.get("from_whom", ""))[:200], voucher_no=str(header.get("voucher_no", ""))[:80])  # fmt: skip
    return out


def _doc_lines(prepared: dict[str, Any]) -> list[drafts.DocumentLine]:
    return [
        drafts.DocumentLine(item_id=x.item.pk, qty=x.qty, pool_id=x.pool.pk, grade_id=x.grade.pk, unit_cost=rate)
        for x, rate in zip(prepared["lines"], prepared["rates"], strict=True)
    ]


@transaction.atomic
def create_stock_in(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> StockDocument:
    """A draft receipt. Nothing moves until it is posted; the variant's rules are checked now."""
    prepared = _prepare(actor, organization, office, data)
    document = drafts.create(
        KIND, actor, organization, _wh(office),
        {"reference_no": prepared["voucher_no"], "remarks": prepared["from_whom"]}, _doc_lines(prepared),
    )  # fmt: skip
    BrReceiptInfo.objects.create(
        organization=organization, document=document, office=office, kind=prepared["kind"], source_batch=prepared["source"],
        pr_ref=prepared["pr_ref"], issue=prepared["issue"], received_on=prepared["received_on"], late_reason=prepared["late_reason"], from_whom=prepared["from_whom"],
        voucher_no=prepared["voucher_no"], note=prepared["pool_reason"], created_by=actor, updated_by=actor,
    )  # fmt: skip
    _record(actor, "created", document, organization, kind=prepared["kind"])
    return document


@transaction.atomic
def update_stock_in(actor: User, organization: Organization, pk: uuid.UUID, data: dict[str, Any]) -> StockDocument:
    """Change a draft. `kind` cannot change; give `header` and/or `lines` (the lines are replaced)."""
    info = _info(organization, pk, lock=True)
    if info.stage != ReceiptStage.DRAFT:
        raise InvalidState()
    prepared = _prepare(
        actor,
        organization,
        info.office,
        {
            "kind": info.kind,
            "header": data.get("header", _header_of(info)),
            "lines": data["lines"] if "lines" in data else _lines_of(info),
        },
        keeps=info.source_batch_id,
    )
    document = drafts.update(
        KIND, actor, organization, pk, _version(pk), {"reference_no": prepared["voucher_no"], "remarks": prepared["from_whom"]},
        _doc_lines(prepared) if "lines" in data else None,
    )  # fmt: skip
    info.source_batch, info.pr_ref, info.issue = (
        prepared["source"] or info.source_batch,
        prepared["pr_ref"],
        prepared["issue"],
    )
    info.received_on, info.from_whom, info.voucher_no, info.updated_by = (
        prepared["received_on"],
        prepared["from_whom"],
        prepared["voucher_no"],
        actor,
    )
    info.note, info.late_reason = prepared["pool_reason"], prepared["late_reason"]
    info.save()
    _record(actor, "updated", document, organization)
    return document


def _header_of(info: BrReceiptInfo) -> dict[str, Any]:
    return {
        "pr_ref": info.pr_ref, "received_on": info.received_on.isoformat(), "late_reason": info.late_reason, "from_whom": info.from_whom, "voucher_no": info.voucher_no,
        "pool_reason": info.note if info.kind == ReceiptKind.AGAINST_PR else "",
        "source": {"id": str(info.source_batch_id)} if info.source_batch_id else {}, "issue": str(info.issue.document_id) if info.issue else "",
    }  # fmt: skip


def _lines_of(info: BrReceiptInfo) -> list[dict[str, Any]]:
    return [
        {"item": str(x.item_id), "pool": x.pool.code, "grade": x.grade.code, "qty": str(x.qty), "rate": None if x.unit_cost is None else str(x.unit_cost)}
        for x in info.document.lines.select_related("pool", "grade").order_by("line_no")
    ]  # fmt: skip


# ---------------------------------------------------------------- submit, approve, post
def attachment_count(organization: Organization, pk: uuid.UUID) -> int:
    return Attachment.objects.filter(
        organization=organization, owner_type=OWNER_TYPE, owner_id=pk, is_active=True
    ).count()


def txn_of(kind: str) -> str:
    """The In-Charge switch of a receipt kind (D-BR-048 (9)): `direct_in` for a direct receipt, `in_<kind>` otherwise."""
    return "direct_in" if kind in ("", ReceiptKind.DIRECT) else f"in_{str(kind).lower()}"


def rate_kinds(organization: Organization) -> list[str]:
    """The kinds that need a unit rate: what was bought, unless the Admin has switched the rule off."""
    return [str(k) for k in BOUGHT] if settings_selectors.get("br.stock_in.rate_required", org=organization) else []


def approvers(actor: User, office: Office) -> dict[str, list[str]]:
    """Who approves a paper this person sends, by kind and in order (`incharge`, `subdiv`); an empty list: nobody."""
    own = rulebook.by_incharge(office, [actor.pk])
    names = {rulebook.INCHARGE: "incharge"}
    return {
        str(kind): [
            names.get(s.resolver, "subdiv")
            for s in rulebook.steps("stock_in", office, by_incharge=own, switch=txn_of(kind))
        ]
        for kind in ReceiptKind.values
    }


def _writers(info: BrReceiptInfo) -> frozenset[uuid.UUID]:
    document = info.document
    return rulebook.writers(document.created_by_id, document.updated_by_id, info.created_by_id, info.updated_by_id)


@transaction.atomic
def submit(actor: User, organization: Organization, pk: uuid.UUID) -> StockDocument:
    """Send the draft for approval (rulebook `stock_in`): the Store In-Charge checks it, unless they entered it, and the
    AEN/SAEN approves. Each of the two can be switched off per store and kind; with both off it is posted at once. It
    counts as stock only after that. Papers must be attached first, except for recovered material."""
    info = _info(organization, pk, lock=True)
    if info.stage != ReceiptStage.DRAFT:
        raise InvalidState()
    document, office = info.document, info.office
    if not document.lines.exists():
        raise _invalid("lines", "The document has no lines.", "ডকুমেন্টে কোনো লাইন নেই।", "no_lines")
    if info.kind in PAPER_KINDS and attachment_count(organization, pk) == 0:
        raise _invalid(
            "attachments",
            "Attach at least one photo or PDF of the papers first.",
            "আগে কাগজপত্রের অন্তত একটি ছবি বা পিডিএফ সংযুক্ত করুন।",
            "papers_required",
        )
    # what has changed since the draft was written is said to the keeper now, not to the AEN at the approval
    services_dates.reason(office, info.received_on, info.late_reason, "header.late_reason")
    services_dates.counting_day(office, info.received_on)
    if info.kind == ReceiptKind.AGAINST_PR:
        hooks.check_receipt(office, info.pr_ref, list(document.lines.select_related("item", "pool")), info.note)
    _record(actor, "submitted", document, organization)
    info.stage, info.updated_by = ReceiptStage.WAITING_INCHARGE, actor
    info.save()
    instance = rulebook.ask(
        actor, organization, "stock_in", office, pk, written_by=_writers(info), switch=txn_of(info.kind)
    )
    if instance is None:  # both approvals are switched off for this kind
        return _post(actor, organization, info)
    if instance.status == InstanceStatus.PENDING:
        emit("br.stock_in.submitted", office=office, actor=actor, ref=("br_store.stockin", str(pk)),
             context={"approver_user_ids": [str(u) for u in instance.waiting_on], "office": office.display_code})  # fmt: skip
    return document


def _post(actor: User, organization: Organization, info: BrReceiptInfo) -> StockDocument:
    document, _ = drafts.post(
        KIND, actor, organization, info.document_id, _version(info.document_id), f"br-stock-in-{info.document_id.hex}",
        real_date=info.received_on, counts_on=services_dates.counting_day(info.office, info.received_on),
    )  # fmt: skip
    info.stage, info.updated_by = ReceiptStage.POSTED, actor
    info.save()
    if info.kind == ReceiptKind.RECOVERED and info.issue is not None:
        qty = document.lines.aggregate(t=Sum("qty"))["t"] or ZERO
        RecoveryLink.objects.create(
            organization=organization, issue=info.issue, receipt=info, qty=qty, created_by=actor, updated_by=actor
        )
        _record(actor, "recovery_linked", document, organization, issue=str(info.issue.document_id), qty=str(qty))
    if info.kind == ReceiptKind.AGAINST_PR:
        hooks.on_receipt(
            info,
            [
                {"item": x.item_id, "pool": x.pool.code, "grade": x.grade.code, "qty": x.qty, "rate": x.unit_cost}
                for x in document.lines.select_related("pool", "grade")
            ],
        )
    _record(actor, "posted", document, organization, number=document.number)
    return document


def receipt_of_the_past(actor: User, organization: Organization, office: Office, data: dict[str, Any]) -> StockDocument:
    """For the demo seeder only: a stock in that is over, written and posted at once with nobody asked. Refused outside
    demo mode."""
    if not getattr(settings, "BR_DEMO_MODE", False):
        raise PermissionDeniedError()
    document = create_stock_in(actor, organization, office, data)
    return _post(actor, organization, _info(organization, document.pk, lock=True))


def _on_approved(actor: Any, organization: Organization, document_id: uuid.UUID, comment: str) -> None:
    info = _info(organization, document_id, lock=True)
    if info.stage == ReceiptStage.WAITING_INCHARGE:
        _record(actor, "approved", info.document, organization, comment=comment)
        # posted in the name of who received it: the approver needs no stock right of the store
        posted = _post(rulebook.posts_as(info.document.created_by, info.office, RECEIVE), organization, info)
        _tell_keeper("br.stock_in.approved", actor, info, number=posted.number)


def _tell_keeper(code: str, actor: Any, info: BrReceiptInfo, comment: str = "", number: str = "") -> None:
    """The person who wrote the receipt hears the answer, with the reason or the receipt number."""
    emit(
        code, office=info.office, actor=actor, ref=("br_store.stockin", str(info.document_id)),
        context={"subject_user_id": str(info.document.created_by_id), "office": info.office.display_code, "reason": comment, "number": number},
    )  # fmt: skip


def _on_rejected(actor: Any, organization: Organization, document_id: uuid.UUID, comment: str) -> None:
    info = _info(organization, document_id, lock=True)
    if info.stage == ReceiptStage.WAITING_INCHARGE:
        drafts.cancel_rejected(KIND, actor, info.document)
        info.stage, info.note, info.updated_by = ReceiptStage.REJECTED, comment[:500], actor
        info.save()
        _record(actor, "rejected", info.document, organization, comment=comment)
        _tell_keeper("br.stock_in.rejected", actor, info, comment)


def _on_returned(actor: Any, organization: Organization, document_id: uuid.UUID, comment: str) -> None:
    info = _info(organization, document_id, lock=True)
    if info.stage == ReceiptStage.WAITING_INCHARGE:
        info.stage, info.note, info.updated_by = ReceiptStage.DRAFT, comment[:500], actor
        info.save()
        _record(actor, "sent_back", info.document, organization, comment=comment)
        _tell_keeper("br.stock_in.sent_back", actor, info, comment)


def _load(organization: Organization, document_id: uuid.UUID) -> workflow_registry.DocumentInfo | None:
    info = (
        BrReceiptInfo.objects.filter(organization=organization, document_id=document_id)
        .select_for_update(of=("self",))
        .select_related("document", "office")
        .first()
    )
    if info is None:
        return None
    document = info.document
    return workflow_registry.DocumentInfo(
        number="", title=f"Stock in {info.office.display_code} {info.received_on:%d.%m.%Y}", version=document.version,
        open_for_approval=document.state == DocumentState.DRAFT, warehouse_id=document.warehouse_id,
        requester_id=document.created_by_id, authors=_writers(info),
    )  # fmt: skip


def _owner(organization: Organization, pk: uuid.UUID) -> Any:
    from core.files.owners import OwnerRecord

    info = BrReceiptInfo.objects.filter(organization=organization, document_id=pk).select_related("office").first()
    return OwnerRecord(info, info.office.org_unit_id, info.office.warehouse_id) if info else None


def register() -> None:
    from core.files import owners

    owners.register(OWNER_TYPE, _owner, view_permission=None)
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=INCHARGE_TYPE, name_en="Stock in", name_bn="স্টক ইন",
            approve_permission=APPROVE, submit_permission=RECEIVE, load=_load, on_approved=_on_approved,
            on_rejected=_on_rejected, on_returned=_on_returned, link=lambda pk: f"/br/approvals?id={pk}", announces_outcome=False,
        )
    )  # fmt: skip


@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> StockDocument:
    info = _info(organization, pk, lock=True)
    if info.stage not in (ReceiptStage.DRAFT, ReceiptStage.WAITING_INCHARGE):
        raise InvalidState()
    engine.withdraw(actor, organization, INCHARGE_TYPE, pk)
    drafts.cancel(KIND, actor, organization, pk, _version(pk))
    info.stage, info.updated_by = ReceiptStage.CANCELLED, actor
    info.save()
    _record(actor, "cancelled", info.document, organization)
    return info.document


@transaction.atomic
def update_batch(
    actor: User, organization: Organization, office_ids: Any, pk: uuid.UUID, data: dict[str, Any]
) -> SourceBatch:
    """Correct the name, number or date of a source, or mark it finished (`is_active` false). Receipts keep it."""
    batch = (
        SourceBatch.objects.select_for_update().filter(organization=organization, office__in=office_ids, pk=pk).first()
    )
    if batch is None:
        raise NotFoundError()
    before = audit.snapshot(batch, BATCH_FIELDS)
    if "title_bn" in data:
        title = str(data["title_bn"]).strip()
        if not title:
            raise _invalid("title_bn", "Name the source.", "উৎসের নাম লিখুন।", "required")
        batch.title_bn = title[:200]
    if "reference_no" in data:
        batch.reference_no = str(data["reference_no"]).strip()[:80]
    if "date" in data:
        batch.date = _date(data["date"], "date") if data["date"] else None
    if "is_active" in data:
        batch.is_active = bool(data["is_active"])
    batch.updated_by = actor
    batch.save()
    audit.record(actor, "br_store.source_batch.changed", batch, audit.diff(before, audit.snapshot(batch, BATCH_FIELDS)))
    return batch


@transaction.atomic
def close_recovery(
    actor: User, organization: Organization, issue_document_id: uuid.UUID, reason: str = ""
) -> BrIssueInfo:
    """The Store In-Charge closes an issue's "recovery due" badge without (or before) the full quantity coming back."""
    info = (
        BrIssueInfo.objects.select_for_update(of=("self",))
        .filter(organization=organization, document_id=issue_document_id)
        .select_related("document", "office")
        .first()
    )
    if info is None:
        raise NotFoundError()
    if not info.expects_recovery or info.stage != IssueStage.POSTED or info.recovery_closed_at is not None:
        raise InvalidState()
    if not reason.strip():
        raise _invalid(
            "reason", "Say why the rest is not coming back.", "বাকি মাল কেন ফেরত আসবে না তা লিখুন।", "required"
        )
    info.recovery_closed_at, info.recovery_closed_by, info.updated_by = timezone.now(), actor, actor
    info.save()
    audit.record(
        actor,
        "br_store.direct_out.recovery_closed",
        info.document,
        {"after": {"reason": reason[:200]}},
        organization=organization,
    )
    return info


# ---------------------------------------------------------------- the daily reminder
def remind_recovery(now: Any = None) -> int:
    """Tell the store keepers about issues whose recovered material is still out after `br.recovery.remind_days`. Once
    per issue. Returns how many reminders went out."""
    from apps.br_org import services as org_services

    now = now or timezone.now()
    organization = org_services.br_organization()
    days = int(settings_selectors.get("br.recovery.remind_days", org=organization))
    cutoff = now - timedelta(days=days)
    sent = 0
    rows = BrIssueInfo.objects.filter(
        organization=organization, stage=IssueStage.POSTED, expects_recovery=True, recovery_closed_at__isnull=True,
        recovery_reminded_at__isnull=True, document__transaction__posted_at__lte=cutoff,
    ).select_related("office", "document")  # fmt: skip
    for info in rows:
        state = recovery_state(info)
        if state is None or not state["due"]:
            continue
        emit("br.recovery.due", office=info.office, actor=None, ref=("br_store.directout", str(info.document_id)),
             context={"challan_no": info.challan_no, "office": info.office.display_code})  # fmt: skip
        BrIssueInfo.objects.filter(pk=info.pk).update(recovery_reminded_at=now)
        sent += 1
    return sent


# ---------------------------------------------------------------- helpers
def _record(actor: User | None, action: str, document: StockDocument, organization: Organization, **after: Any) -> None:
    audit.record(
        actor, f"br_store.stock_in.{action}", document, {"after": after} if after else {}, organization=organization
    )


def _info(organization: Organization, pk: uuid.UUID, *, lock: bool = False) -> BrReceiptInfo:
    query = BrReceiptInfo.objects.filter(organization=organization, document_id=pk).select_related(
        "document", "office", "issue"
    )
    if lock:
        query = query.select_for_update(of=("self",))
    info = query.first()
    if info is None:
        raise NotFoundError()
    return info


_ = (ValidationFailed, StockGrade, StockPool, cast, SourceKind)
