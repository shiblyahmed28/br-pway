# ruff: noqa: E501
"""br_transfer: read side. Every query starts from the offices the caller reaches (a record outside is a 404)."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Q, QuerySet

from apps.br_org import selectors as org_selectors
from apps.br_store import selectors as store_selectors
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.models import Organization

from .models import TransferInspection, TransferOrderInfo, TransferRequest
from .services import VIEW_PERMS, _reach, holds_approver_post


def requests_qs(actor: User, organization: Organization) -> QuerySet[TransferRequest]:
    reach = _reach(actor, organization, *VIEW_PERMS)
    return TransferRequest.objects.filter(organization=organization, office_id__in=reach).select_related("office")


def orders_qs(actor: User, organization: Organization) -> QuerySet[TransferOrderInfo]:
    reach = _reach(actor, organization, *VIEW_PERMS)
    return (
        TransferOrderInfo.objects.filter(organization=organization)
        .filter(Q(source_id__in=reach) | Q(destination_id__in=reach))
        .select_related(
            "source", "destination", "item", "pool", "grade", "carrier", "resolver_office", "item__base_uom"
        )
    )


def request_or_404(actor: User, organization: Organization, pk: uuid.UUID) -> TransferRequest:
    found = requests_qs(actor, organization).filter(pk=pk).first()
    if found is None:
        raise NotFoundError()
    return found


def order_or_404(actor: User, organization: Organization, pk: uuid.UUID) -> TransferOrderInfo:
    found = orders_qs(actor, organization).filter(pk=pk).first()
    if found is None:
        raise NotFoundError()
    return found


def _names(office: Any) -> dict[str, str]:
    return {"key": office.key, "name_bn": office.name_bn, "name_en": office.name_en}


def request_row(r: TransferRequest, *, detail: bool = False) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": str(r.pk), "no": r.no, "office": _names(r.office), "status": r.status, "reason": r.reason,
        "needed_by": r.needed_by, "requisition_ref": r.requisition_ref, "note": r.note, "created_at": r.created_at,
    }  # fmt: skip
    lines = r.lines.select_related("item__base_uom", "pool", "grade").order_by("created_at")
    row["lines"] = [
        {"id": str(x.pk), "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en,
         "uom": x.item.base_uom.code, "pool": x.pool.code if x.pool else "", "grade": x.grade.code, "qty_needed": x.qty_needed,
         "qty_ordered": x.qty_ordered}
        for x in lines
    ]  # fmt: skip
    if detail:
        row["orders"] = [
            str(pk) for pk in TransferOrderInfo.objects.filter(request_line__request=r).values_list("pk", flat=True)
        ]
    return row


def order_row(o: TransferOrderInfo, *, detail: bool = False) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": str(o.pk), "stage": o.stage, "source": _names(o.source), "destination": _names(o.destination), "item": str(o.item_id),
        "item_code": o.item.code, "item_name_bn": o.item.name_bn, "item_name_en": o.item.name_en, "uom": o.item.base_uom.code,
        "pool": o.pool.code, "grade": o.grade.code, "qty": o.qty, "qty_received": o.qty_received, "shortage_qty": o.shortage_qty, "qty_returned": o.qty_returned,
        "challan_no": o.challan_no, "gate_pass_no": o.gate_pass_no, "inspection_required": o.inspection_required,
        "carrier": {"id": str(o.carrier_id), "name_bn": o.carrier.name_bn, "name_en": o.carrier.name_en} if o.carrier else None,
        "ordered_by_role": o.ordered_by_role, "resolver_office": _names(o.resolver_office), "created_at": o.created_at,
        "dispatched_at": o.dispatched_at, "received_at": o.received_at, "request_line": str(o.request_line_id) if o.request_line_id else None,
    }  # fmt: skip
    if detail:
        inspection = TransferInspection.objects.filter(order=o).first()
        row.update(
            order_text_bn=o.order_text_bn, shortage_reason=o.shortage_reason, note=o.note, number=o.transfer.number,
            inspection=None if inspection is None else {"status": inspection.status, "result": inspection.result, "report": inspection.report_bn,
                                                        "accepted_qty": inspection.accepted_qty, "reported_by": str(inspection.reported_by_id or ""), "team": [str(x) for x in inspection.team],
                                                        "papers": store_selectors.papers_of(o.organization, o.pk)},
        )  # fmt: skip
    return row


_ = org_selectors


# What a person may do with an order: the permission has to reach the store that does the step, not just any store.
_ACTIONS = (
    ("dispatch", "br.transfer.dispatch", "source_id"),
    ("cancel", "br.transfer.order", "destination_id"),
    ("inspect", "br.transfer.inspect", "destination_id"),
    ("inspect_approve", "br.transfer.inspect_approve", "destination_id"),
    ("receive", "br.transfer.receive", "destination_id"),
)


def order_detail(actor: User, organization: Organization, pk: uuid.UUID) -> dict[str, Any]:
    """One order with `actions`, so the page of the sending store shows no form of the receiving one."""
    found = order_or_404(actor, organization, pk)
    row = order_row(found, detail=True)
    row["actions"] = [
        name
        for name, perm, side in _ACTIONS
        if org_selectors.office_qs(actor, organization, perm).filter(pk=getattr(found, side)).exists()
    ]
    # master settings also say which posts approve a report
    if "inspect_approve" in row["actions"] and not holds_approver_post(actor, organization):
        row["actions"].remove("inspect_approve")
    return row


def items_for(organization: Organization, q: str, ids: list[str] | None = None) -> list[dict[str, Any]]:
    """Bulk items to pick in the finder and the request form (code or name contains `q`; at most 30). `ids` adds those
    items, so a prefilled choice outside the first 30 shows its name and not its id."""
    from apps.masterdata.models import Item, Tracking

    rows = Item.objects.filter(organization=organization, is_active=True, tracking_mode=Tracking.BULK).select_related(
        "base_uom"
    )
    if q.strip():
        rows = rows.filter(
            Q(code__icontains=q.strip()) | Q(name_en__icontains=q.strip()) | Q(name_bn__icontains=q.strip())
        )
    return [
        {"id": str(i.pk), "code": i.code, "name_bn": i.name_bn, "name_en": i.name_en, "uom": i.base_uom.code}
        for i in rows.order_by("code")[:30]
    ] + [
        {"id": str(i.pk), "code": i.code, "name_bn": i.name_bn, "name_en": i.name_en, "uom": i.base_uom.code}
        for i in Item.objects.filter(organization=organization, pk__in=[x for x in (ids or []) if _is_uuid(x)])
        .exclude(pk__in=[i.pk for i in rows.order_by("code")[:30]])
        .select_related("base_uom")
    ]


def people_of(actor: User, organization: Organization, key: str) -> list[dict[str, Any]]:
    """The staff of one store in the caller's transfer reach: carriers and inspection teams are picked from them."""
    from apps.br_org.models import Employee

    reach = _reach(actor, organization, *VIEW_PERMS)
    rows = Employee.objects.filter(organization=organization, is_active=True, office__key=key, office_id__in=reach)
    return [{"id": str(e.pk), "name_bn": e.name_bn, "name_en": e.name_en} for e in rows.order_by("name_en")[:200]]


def _is_uuid(value: str) -> bool:
    import uuid

    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True
