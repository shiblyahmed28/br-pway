"""A requester asks from the phone to bring unused items back (9.2). Asking moves no stock: the store takes the items,
judges their condition and accepts, which books the return of 4.5."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.db.models import Sum

from apps.br_org import selectors as org_selectors
from apps.workflow.models import Requisition, RequisitionLine
from core.accounts.models import User
from core.common.exceptions import InvalidState, NotFoundError, PermissionDeniedError, ValidationFailed
from core.organizations.models import Organization

from . import selectors, services_req
from .models import BrReqInfo, BrReqIssue, BrReturn, BrReturnRequest, ReturnRequestState
from .services_out import _invalid, _quantity

ZERO = Decimal(0)


def collected_qty(requisition_ids: Any) -> dict[str, Decimal]:
    """Per requisition line: what was really collected (an issue that still lies at the store does not count)."""
    out: dict[str, Decimal] = {}
    for made in BrReqIssue.objects.filter(
        requisition__in=requisition_ids, collected_at__isnull=False, issue__reversed_at__isnull=True
    ).select_related("issue"):
        for pick in made.issue.picks:
            out[pick["line"]] = out.get(pick["line"], ZERO) + Decimal(pick["qty"])
    return out


def gone_back(requisition_ids: Any) -> dict[Any, Decimal]:
    """Per requisition line: what came back already and what waits for the store's answer (two queries for all)."""
    out: dict[Any, Decimal] = {}
    waiting = BrReturnRequest.objects.filter(state=ReturnRequestState.WAITING)
    for rows in (selectors.standing(BrReturn.objects.all()), waiting):
        for row in rows.filter(line__requisition__in=requisition_ids).values("line").annotate(t=Sum("qty")).order_by():
            out[row["line"]] = out.get(row["line"], ZERO) + row["t"]
    return out


def room(line: RequisitionLine, collected: dict[str, Decimal]) -> Decimal:
    """What may still be asked back: collected, less returned, less what already waits for the store."""
    if not (had := collected.get(str(line.pk), ZERO)):
        return ZERO
    return max(had - services_req.returned_qty(line) - services_req.asked_back_qty(line), ZERO)


def _is_own(actor: User, info: BrReqInfo) -> bool:
    people = (info.requester_employee, info.collector)
    return info.requisition.requester_id == actor.pk or any(p is not None and p.user_id == actor.pk for p in people)


def _asked_with(actor: User, organization: Organization, client_key: str) -> BrReturnRequest | None:
    if not client_key:
        return None
    return BrReturnRequest.objects.filter(organization=organization, created_by=actor, client_key=client_key).first()


def ask(
    actor: User, organization: Organization, pk: uuid.UUID, line_no: int, qty: Any, reason: str = "",
    client_key: str = "",
) -> BrReturnRequest:  # fmt: skip
    """Ask once per `client_key`: a second try after a lost answer gives back the request that was made."""
    if (before := _asked_with(actor, organization, client_key)) is not None:
        return before
    try:
        return _ask(actor, organization, pk, line_no, qty, reason, client_key)
    except IntegrityError:
        if (before := _asked_with(actor, organization, client_key)) is None:
            raise
        return before


@transaction.atomic
def _ask(
    actor: User, organization: Organization, pk: uuid.UUID, line_no: int, qty: Any, reason: str, client_key: str
) -> BrReturnRequest:
    info = services_req.visible(actor, organization, pk)
    if not _is_own(actor, info):
        raise PermissionDeniedError()
    requisition = Requisition.objects.select_for_update().get(pk=pk)
    line = requisition.lines.select_related("item__base_uom").filter(line_no=line_no).first()
    if line is None:
        raise NotFoundError()
    collected = collected_qty([pk])
    if not collected:
        raise InvalidState()
    try:
        quantity = _quantity(line.item, qty, services_req._ft_in(organization))
    except ValueError as error:
        raise _invalid("qty", "The quantity is not valid.", "পরিমাণ সঠিক নয়।", str(error)) from None
    left = room(line, collected)
    if quantity > left:
        raise ValidationFailed(
            "This is more than can still be returned.", message_bn="এর বেশি ফেরত দেওয়া যাবে না।",
            details=[{"field": "qty", "code": "over_returned", "message": f"At most {left}."}],
        )  # fmt: skip
    made = BrReturnRequest.objects.create(
        organization=organization, requisition=requisition, line=line, qty=quantity, reason=reason[:300],
        client_key=client_key, created_by=actor, updated_by=actor,
    )  # fmt: skip
    services_req._record(actor, "return_requested", requisition, organization, line=line.line_no, qty=str(quantity))
    _tell("br.req.return_requested", info, actor, line, quantity)
    return made


def _tell(code: str, info: BrReqInfo, actor: User, line: RequisitionLine, qty: Decimal) -> None:
    item = line.item
    services_req._tell(
        code, info, actor, qty=qty, uom=item.base_uom.code,
        item_name_bn=item.name_bn, item_name_en=item.name_en or item.name_bn,
    )  # fmt: skip


def _waiting(actor: User, organization: Organization, request_id: uuid.UUID) -> tuple[BrReturnRequest, BrReqInfo]:
    row = (
        BrReturnRequest.objects.select_for_update(of=("self",))
        .filter(organization=organization, pk=request_id)
        .select_related("line__item__base_uom")
        .first()
    )
    if row is None:
        raise NotFoundError()
    info = services_req.visible(actor, organization, row.requisition_id)
    if not org_selectors.office_qs(actor, organization, services_req.RECEIVE).filter(pk=info.office_id).exists():
        raise NotFoundError()
    if row.state != ReturnRequestState.WAITING:
        raise InvalidState()
    return row, info


@transaction.atomic
def accept(actor: User, organization: Organization, request_id: uuid.UUID, grade: str) -> BrReturnRequest:
    """The store has the items in hand: book the return with the condition the keeper saw."""
    row, info = _waiting(actor, organization, request_id)
    # the request itself no longer waits, so it does not count against its own room
    row.state, row.updated_by = ReturnRequestState.ACCEPTED, actor
    row.save()
    row.made = services_req.create_return(
        actor, organization, row.requisition_id, row.line.line_no, row.qty, grade, row.reason
    )
    row.save(update_fields=["made", "updated_at"])
    _tell("br.req.return_accepted", info, actor, row.line, row.qty)
    return row


@transaction.atomic
def refuse(actor: User, organization: Organization, request_id: uuid.UUID, comment: str) -> BrReturnRequest:
    if not comment.strip():
        raise _invalid("comment", "Say why.", "কারণ লিখুন।", "required")
    row, info = _waiting(actor, organization, request_id)
    row.state, row.comment, row.updated_by = ReturnRequestState.REFUSED, comment.strip()[:300], actor
    row.save()
    services_req._record(actor, "return_refused", info.requisition, organization, line=row.line.line_no)
    _tell("br.req.return_refused", info, actor, row.line, row.qty)
    return row
