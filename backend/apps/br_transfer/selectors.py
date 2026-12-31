# ruff: noqa: E501
"""br_transfer: read side. Every query starts from the offices the caller reaches (a record outside is a 404)."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Q, QuerySet

from apps.br_items.selectors import unit_bn
from apps.br_org import selectors as org_selectors
from apps.br_org.approvals import ancestor
from apps.br_org.models import Office, OfficeStatus
from apps.br_store import selectors as store_selectors
from apps.br_store import services_code
from core.accounts.models import User
from core.common.exceptions import NotFoundError
from core.organizations.models import Organization

from .models import RequestStatus, TransferInspection, TransferOrderInfo, TransferOrderLine, TransferRequest
from .services import ORDER_PERM, VIEW_PERMS, _reach, next_office
from .services_arrival import holds_approver_post, may_recount
from .services_send import closes_by_paper
from .services_who import Orderer, post_held, posts_of, who_orders


def requests_qs(actor: User, organization: Organization) -> QuerySet[TransferRequest]:
    """The requests of the stores in reach, and those passed on to an office in reach (the CE of the other zone)."""
    reach = _reach(actor, organization, *VIEW_PERMS)
    orders = _reach(actor, organization, ORDER_PERM)
    return (
        TransferRequest.objects.filter(organization=organization)
        .filter(Q(office_id__in=reach) | Q(passed_to_id__in=orders))
        .select_related("office__level", "passed_to__level")
    )


def orders_qs(actor: User, organization: Organization) -> QuerySet[TransferOrderInfo]:
    reach = _reach(actor, organization, *VIEW_PERMS)
    return (
        TransferOrderInfo.objects.filter(organization=organization)
        .filter(Q(source_id__in=reach) | Q(destination_id__in=reach))
        .select_related("source", "destination", "carrier", "resolver_office", "request", "transfer")
        .prefetch_related("lines__item__base_uom", "lines__pool", "lines__grade")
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


def ask_store_row(office: Office) -> dict[str, Any]:
    return {**_names(office), "live": office.status == OfficeStatus.LIVE}


def request_row(r: TransferRequest, *, actor: User | None = None, detail: bool = False) -> dict[str, Any]:
    now = r.passed_to or ancestor(r.office, "SUBDIV")
    waits = r.status in (RequestStatus.OPEN, RequestStatus.PARTLY_ORDERED)
    target = next_office(r) if waits else None
    row: dict[str, Any] = {
        "id": str(r.pk), "no": r.no, "office": _names(r.office), "status": r.status, "reason": r.reason,
        "needed_by": r.needed_by, "requisition_ref": r.requisition_ref, "note": r.note, "created_at": r.created_at,
        "asked": {**_names(now), "posts": list(posts_of(now))} if now and waits else None,
        # only the officer it waits for now passes it on, and only when somebody is left to ask
        "next": _names(target) if target and now and actor and post_held(actor, Orderer(now, posts_of(now))) else None,
    }  # fmt: skip
    lines = r.lines.select_related("item__base_uom", "pool", "grade").order_by("created_at", "pk")
    row["lines"] = [
        {"id": str(x.pk), "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en,
         "uom": x.item.base_uom.code, "uom_bn": unit_bn(x.item.base_uom), "pool": x.pool.code if x.pool else "", "grade": x.grade.code, "qty_needed": x.qty_needed,
         "qty_ordered": x.qty_ordered}
        for x in lines
    ]  # fmt: skip
    if detail:
        row["orders"] = [str(pk) for pk in r.orders.values_list("pk", flat=True)]
    return row


def line_row(x: TransferOrderLine) -> dict[str, Any]:
    return {
        "id": str(x.pk), "line_no": x.line_no, "item": str(x.item_id), "item_code": x.item.code,
        "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en, "uom": x.item.base_uom.code,
        "pool": x.pool.code, "grade": x.grade.code, "qty": x.qty, "accepted_qty": x.accepted_qty,
        "qty_received": x.qty_received, "qty_damaged": x.qty_damaged, "qty_short": x.qty_short,
        "qty_returned": x.qty_returned, "reason": x.reason,
    }  # fmt: skip


def order_row(o: TransferOrderInfo, *, detail: bool = False) -> dict[str, Any]:
    row: dict[str, Any] = {
        "id": str(o.pk), "number": o.transfer.number, "stage": o.stage, "source": _names(o.source), "destination": _names(o.destination),
        "lines": [line_row(x) for x in o.lines.all()],
        "order_no": o.order_no, "challan_no": o.challan_no, "gate_pass_no": o.gate_pass_no, "inspection_required": o.inspection_required,
        "carrier": {"id": str(o.carrier_id), "name_bn": o.carrier.name_bn, "name_en": o.carrier.name_en} if o.carrier else None,
        "ordered_by_role": o.ordered_by_role, "resolver_office": _names(o.resolver_office), "created_at": o.created_at,
        "dispatched_at": o.dispatched_at, "received_at": o.received_at, "closed_by_paper": o.closed_by_paper,
        "request": str(o.request_id) if o.request_id else None,
    }  # fmt: skip
    if detail:
        inspection = TransferInspection.objects.filter(order=o).first()
        papers = store_selectors.papers_of(o.organization, o.pk)  # of the report, or the signed challan
        row.update(
            order_text_bn=o.order_text_bn, officers_bn=o.officers_bn, note=o.note,
            closes_by_paper=closes_by_paper(o), papers=papers,
            inspection=None if inspection is None else {
                "status": inspection.status, "result": inspection.result, "report": inspection.report_bn,
                "reported_by": str(inspection.reported_by_id or ""), "team": [str(x) for x in inspection.team], "papers": papers,
            },
        )  # fmt: skip
    return row


# What a person may do with an order: the permission has to reach the store that does the step, not just any store.
_ACTIONS = (
    ("dispatch", "br.transfer.dispatch", "source_id"),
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
    if post_held(actor, who_orders(found.source, found.destination)):
        row["actions"].append("cancel")
    if actor.pk in {x.pk for x in services_code.in_charge(found.source)}:
        row["actions"].append("deny")
    if "receive" in row["actions"] and may_recount(found):
        row["actions"].append("recount")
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
        {
            "id": str(i.pk),
            "code": i.code,
            "name_bn": i.name_bn,
            "name_en": i.name_en,
            "uom": i.base_uom.code,
            "uom_bn": unit_bn(i.base_uom),
        }
        for i in rows.order_by("code")[:30]
    ] + [
        {
            "id": str(i.pk),
            "code": i.code,
            "name_bn": i.name_bn,
            "name_en": i.name_en,
            "uom": i.base_uom.code,
            "uom_bn": unit_bn(i.base_uom),
        }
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
