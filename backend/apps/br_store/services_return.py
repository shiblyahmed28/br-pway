# ruff: noqa: E501
"""br_store: unused items come back (docs/WORKFLOW.md, "Other store work"; D-BR-134).

The requester says it on the phone or the keeper writes it down; the Store In-Charge answers (rule book
`unused_return`; what the In-Charge wrote goes to the AEN/SAEN). Until the yes no stock moves. Then the items are usable
stock again, in the category and condition in which they were handed out, and no longer count in the monthly limit.
Sent back, the writer corrects the quantity or withdraws it."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction

from apps.br_items.selectors import unit_words
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.inventory.models import LineDirection
from apps.inventory.services.documents import drafts, returns
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata import services as masterdata_services
from apps.masterdata.models import Item
from apps.workflow import registry as workflow_registry
from apps.workflow.models import Requisition, RequisitionLine
from apps.workflow.services import engine
from core.accounts.models import User
from core.audit import services as audit
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization

from . import rulebook, services_req
from .models import BrIssueInfo, BrReqInfo, BrReqIssue, BrReturn, IssueStage, ReturnStage
from .selectors import live_returns
from .services_out import _invalid, _quantity, _uuid

APPROVAL_TYPE = "br_unused_return"
RECEIVE, ASK, APPROVE = services_req.RECEIVE, "workflow.requisition.create", "br.stock_in.approve"
ZERO = Decimal(0)
OPEN = (ReturnStage.WAITING, ReturnStage.SENT_BACK)


def _usable(line: drafts.DocumentLine, statuses: drafts.Statuses, number: int) -> Any:
    """Unused items are free stock as soon as the In-Charge has said yes: nobody has to inspect them again."""
    return LineDirection.IN, statuses.get(line.status_id, "AVAILABLE"), None


KIND = replace(returns.KIND, permission=RECEIVE, source_doc_type="br.return", line_rule=_usable)


# ---------------------------------------------------------------- what may still come back
type Parts = dict[tuple[str, str], Decimal]  # (category id, condition id): quantity


@dataclass(frozen=True)
class Source:
    """What the items left on: a line of a requisition, or an item of a direct stock out."""

    office: Office
    item: Item
    handed_out: Parts
    requisition: Requisition | None = None
    line: RequisitionLine | None = None
    issue: BrIssueInfo | None = None

    def earlier(self) -> Any:
        rows = BrReturn.objects.filter(line=self.line) if self.line else BrReturn.objects.filter(issue=self.issue, item=self.item)  # fmt: skip
        return live_returns(rows)

    def left(self, but: BrReturn | None = None) -> Parts:
        """Handed out, less what came back and what already waits for an answer."""
        parts = dict(self.handed_out)
        for row in self.earlier().exclude(pk=but.pk if but else None):
            for p in row.parts:
                key = (p["pool"], p["grade"])
                parts[key] = parts.get(key, ZERO) - Decimal(p["qty"])
        return {k: q for k, q in parts.items() if q > 0}


def handed_out(requisition_ids: Iterable[Any]) -> dict[str, Parts]:
    """Per requisition line: what was collected, by category and condition. Each pick is one line of the ledger."""
    out: dict[str, Parts] = {}
    for made in (
        BrReqIssue.objects.filter(requisition__in=list(requisition_ids), issue__reversed_at__isnull=True)
        .select_related("issue__transaction")
        .prefetch_related("issue__transaction__lines")
    ):
        posted = sorted(made.issue.transaction.lines.all(), key=lambda x: x.line_no)
        for pick, line in zip(made.issue.picks, posted, strict=True):
            parts = out.setdefault(pick["line"], {})
            key = (str(line.pool_id), str(line.grade_id))
            parts[key] = parts.get(key, ZERO) + Decimal(pick["qty"])
    return out


def _of_line(info: BrReqInfo, line_no: int) -> Source:
    requisition = Requisition.objects.select_for_update().get(pk=info.requisition_id)
    line = requisition.lines.select_related("item__base_uom").filter(line_no=line_no).first()
    if line is None:
        raise NotFoundError()
    had = handed_out([requisition.pk])
    if not had:
        raise InvalidState()
    return Source(info.office, line.item, had.get(str(line.pk), {}), requisition=requisition, line=line)


def _of_issue(organization: Organization, document_id: uuid.UUID, item_id: Any) -> Source:
    info = (
        BrIssueInfo.objects.select_for_update(of=("self",))
        .select_related("office", "document")
        .filter(organization=organization, document_id=document_id, stage=IssueStage.POSTED)
        .first()
    )
    if info is None:
        raise NotFoundError()
    parts: Parts = {}
    item = None
    for x in info.document.lines.filter(item_id=_uuid(item_id)).select_related("item__base_uom").order_by("line_no"):
        item, key = x.item, (str(x.pool_id), str(x.grade_id))
        parts[key] = parts.get(key, ZERO) + x.qty
    if item is None:
        raise _invalid(
            "item", "This item was not issued on that challan.", "এই চালানে আইটেমটি ইস্যু হয়নি।", "not_issued"
        )
    return Source(info.office, item, parts, issue=info)


def _take(organization: Organization, source: Source, raw: Any, but: BrReturn | None = None) -> dict[str, Any]:
    """The checked quantity and from which category and condition it left."""
    try:
        qty = _quantity(source.item, raw, set(masterdata_selectors.ft_in_unit_codes(organization)))
    except ValueError as error:
        raise _invalid("qty", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", str(error)) from None
    left = source.left(but)
    room = sum(left.values(), ZERO)
    if qty > room:
        raise ValidationFailed(
            f"At most {room} can still be returned.", message_bn="এর বেশি ফেরত দেওয়া যাবে না।",
            details=[{"field": "qty", "code": "over_returned", "message": f"At most {room}."}],
        )  # fmt: skip
    parts, open_qty = [], qty
    for (pool, grade), free in left.items():
        take = min(free, open_qty)
        if take > 0:
            parts.append({"pool": pool, "grade": grade, "qty": str(take)})
            open_qty -= take
    return {"qty": qty, "parts": parts}


# ---------------------------------------------------------------- write, correct, withdraw
def _of_store(actor: User, organization: Organization, office: Office) -> bool:
    return bool(org_selectors.office_qs(actor, organization, RECEIVE).filter(pk=office.pk).exists())


def _is_own(actor: User, info: BrReqInfo) -> bool:
    people = (info.requester_employee, info.collector)
    return info.requisition.requester_id == actor.pk or any(p is not None and p.user_id == actor.pk for p in people)


def _record(actor: Any, action: str, row: BrReturn, **after: Any) -> None:
    if row.requisition is not None:
        services_req._record(actor, action, row.requisition, row.organization, line=row.line.line_no, **after)  # type: ignore[union-attr]
        return
    assert row.issue is not None
    audit.record(
        actor, f"br_store.direct_out.{action}", row.issue.document,
        {"after": {"item": str(row.item_id), **after}}, organization=row.organization,
    )  # fmt: skip


def _send(actor: User, row: BrReturn) -> BrReturn:
    rulebook.ask(
        actor, row.organization, "unused_return", row.office, row.pk, written_by=_writers(row), own_scope=False
    )
    return row


def _asked_with(actor: User, organization: Organization, client_key: str) -> BrReturn | None:
    if not client_key:
        return None
    return BrReturn.objects.filter(organization=organization, created_by=actor, client_key=client_key).first()


@transaction.atomic
def _write(actor: User, organization: Organization, source: Source, qty: Any, reason: str, client_key: str) -> BrReturn:
    row = BrReturn.objects.create(
        organization=organization, office=source.office, requisition=source.requisition, line=source.line,
        issue=source.issue, item=source.item if source.issue else None, stage=ReturnStage.WAITING,
        reason=reason.strip()[:300], client_key=client_key[:40], created_by=actor, updated_by=actor,
        **_take(organization, source, qty),
    )  # fmt: skip
    _record(actor, "return_requested", row, qty=str(row.qty))
    return _send(actor, row)


def return_line(
    actor: User, organization: Organization, pk: uuid.UUID, line_no: int, qty: Any, reason: str = "",
    client_key: str = "", *, own: bool = False,
) -> BrReturn:  # fmt: skip
    """Items of a requisition line. `own`: asked by the person who has them (the phone); else written by the store.
    One paper per `client_key`: a second press after a lost answer gives back the first."""
    if (before := _asked_with(actor, organization, client_key)) is not None:
        return before
    info = services_req.visible(actor, organization, pk)
    if own and not _is_own(actor, info):
        raise PermissionDeniedError()
    if not own and not _of_store(actor, organization, info.office):
        raise NotFoundError()
    try:
        with transaction.atomic():
            row = _write(actor, organization, _of_line(info, line_no), qty, reason, client_key)
    except IntegrityError:
        if (before := _asked_with(actor, organization, client_key)) is None:
            raise
        return before
    if own:
        _tell_store(row, info, actor)
    return row


@transaction.atomic
def return_issue(
    actor: User, organization: Organization, document_id: uuid.UUID, item_id: Any, qty: Any, reason: str = ""
) -> BrReturn:
    """Items of a direct stock out, named by its challan (D-BR-054)."""
    source = _of_issue(organization, document_id, item_id)
    if not _of_store(actor, organization, source.office):
        raise NotFoundError()
    return _write(actor, organization, source, qty, reason, "")


def _row(organization: Organization, pk: uuid.UUID) -> BrReturn:
    row = (
        BrReturn.objects.select_for_update(of=("self",))
        .select_related("organization", "office", "requisition", "line__item__base_uom", "issue__document", "item__base_uom")
        .filter(organization=organization, pk=pk)
        .first()
    )  # fmt: skip
    if row is None:
        raise NotFoundError()
    return row


def _my_row(actor: User, organization: Organization, pk: uuid.UUID) -> BrReturn:
    """A paper is corrected and withdrawn by who wrote it. Nobody else learns that it exists, but its store."""
    row = _row(organization, pk)
    if row.created_by_id != actor.pk and not actor.is_super_admin:
        if _of_store(actor, organization, row.office):
            raise PermissionDeniedError()
        raise NotFoundError()
    return row


@transaction.atomic
def correct(actor: User, organization: Organization, pk: uuid.UUID, qty: Any, reason: str = "") -> BrReturn:
    row = _my_row(actor, organization, pk)
    if row.stage != ReturnStage.SENT_BACK:
        raise InvalidState()
    if row.requisition_id is not None and row.line is not None:
        source = _of_line(BrReqInfo.objects.select_related("office").get(requisition=row.requisition_id), row.line.line_no)  # fmt: skip
    else:
        assert row.issue is not None
        source = _of_issue(organization, row.issue.document_id, row.item_id)
    took = _take(organization, source, qty, but=row)
    row.qty, row.parts, row.reason = took["qty"], took["parts"], reason.strip()[:300] or row.reason
    row.stage, row.note, row.updated_by = ReturnStage.WAITING, "", actor
    row.save()
    _record(actor, "return_corrected", row, qty=str(row.qty))
    return _send(actor, row)


@transaction.atomic
def cancel(actor: User, organization: Organization, pk: uuid.UUID) -> BrReturn:
    row = _my_row(actor, organization, pk)
    if row.stage not in OPEN:
        raise InvalidState()
    engine.withdraw(actor, organization, APPROVAL_TYPE, pk)
    row.stage, row.updated_by = ReturnStage.CANCELLED, actor
    row.save()
    _record(actor, "return_cancelled", row)
    return row


# ---------------------------------------------------------------- messages
def _words(row: BrReturn) -> dict[str, Any]:
    item = row.what
    return {
        "qty": row.qty, "uom": item.base_uom.code, **unit_words(item.base_uom), "item_name_bn": item.name_bn,
        "item_name_en": item.name_en or item.name_bn,
    }  # fmt: skip


def _tell_store(row: BrReturn, info: BrReqInfo, actor: User) -> None:
    """The keeper hears that somebody brings items; the In-Charge has it under Approvals."""
    services_req._tell("br.req.return_requested", info, actor, **_words(row))


def _tell_requester(code: str, row: BrReturn, actor: Any) -> None:
    """The store wrote it down: the person who had the items hears the answer too. Who asked it on the phone gets the
    answer to their own paper (`approval_notices`)."""
    if row.requisition_id is None:
        return
    info = BrReqInfo.objects.select_related("office", "requisition", "requester_employee").get(requisition=row.requisition_id)  # fmt: skip
    if row.created_by is None or not _is_own(row.created_by, info):
        services_req._tell(code, info, actor, **_words(row))


# ---------------------------------------------------------------- the answers
def _writers(row: BrReturn) -> frozenset[uuid.UUID]:
    return rulebook.writers(row.created_by_id, row.updated_by_id)


def _on_approved(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
    row = _row(organization, pk)
    if row.stage != ReturnStage.WAITING:
        return
    owner = rulebook.posts_as(row.created_by, row.office, RECEIVE)
    if row.requisition is not None:
        who = row.requisition.employee or row.requisition.requester
        party: Any = masterdata_services.party_for(who, organization=organization, actor=owner).pk
    else:
        assert row.issue is not None
        party = row.issue.document.counterparty_id
    document = drafts.create(
        KIND, owner, organization, row.office.warehouse_id,  # type: ignore[arg-type]
        {"counterparty_id": party, "reference_no": row.number, "remarks": row.reason[:500]},
        [
            drafts.DocumentLine(item_id=row.what.pk, qty=Decimal(p["qty"]), pool_id=uuid.UUID(p["pool"]), grade_id=uuid.UUID(p["grade"]), remarks=row.reason[:500])
            for p in row.parts
        ],
    )  # fmt: skip
    document, _ = drafts.post(
        KIND, owner, organization, document.pk, str(document.version), f"br-return-{document.pk.hex}"
    )
    row.document, row.stage, row.note = document, ReturnStage.POSTED, comment[:500]
    row.save()
    _record(actor, "returned", row, qty=str(row.qty))
    _tell_requester("br.req.return_accepted", row, actor)


def _answered(stage: str, action: str) -> Any:
    def done(actor: Any, organization: Organization, pk: uuid.UUID, comment: str) -> None:
        row = _row(organization, pk)
        if row.stage != ReturnStage.WAITING:
            return
        row.stage, row.note = stage, comment[:500]
        row.save()
        _record(actor, action, row, comment=comment)
        if stage == ReturnStage.REJECTED:
            _tell_requester("br.req.return_refused", row, actor)

    return done


def _load(organization: Organization, pk: uuid.UUID) -> workflow_registry.DocumentInfo | None:
    row = (
        BrReturn.objects.select_for_update(of=("self",))
        .select_related("office", "requisition", "issue")
        .filter(organization=organization, pk=pk)
        .first()
    )
    if row is None:
        return None
    return workflow_registry.DocumentInfo(
        number=row.number, title=f"Unused items {row.office.display_code} {row.number}", version=1,
        open_for_approval=row.stage == ReturnStage.WAITING, warehouse_id=row.office.warehouse_id,  # type: ignore[arg-type]
        requester_id=row.created_by_id, authors=_writers(row),
    )  # fmt: skip


def register() -> None:
    workflow_registry.register(
        workflow_registry.DocumentType(
            code=APPROVAL_TYPE, name_en="Unused items returned", name_bn="অব্যবহৃত মাল ফেরত", approve_permission=APPROVE,
            submit_permission=ASK, load=_load, on_approved=_on_approved,
            on_rejected=_answered(ReturnStage.REJECTED, "return_refused"),
            on_returned=_answered(ReturnStage.SENT_BACK, "return_sent_back"),
            link=lambda pk: f"/br/approvals?id={pk}", announces_outcome=False,
        )
    )  # fmt: skip
