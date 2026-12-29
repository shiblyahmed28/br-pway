# ruff: noqa: E501
"""br_store: read-only queries of the requisition screens (4.5). Visibility is core's (`workflow.selectors.requisitions`:
own, waiting for me, the store's for those who issue); the office is checked again by the caller."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db.models import Count, Q, QuerySet, prefetch_related_objects

from apps.br_items import selectors as item_selectors
from apps.br_org import selectors as org_selectors
from apps.br_org.models import Office
from apps.br_org.rules import setting
from apps.inventory.models import ReservationState, StockGrade, StockPool, StockReservation
from apps.masterdata import selectors as masterdata_selectors
from apps.workflow import selectors as workflow_selectors
from apps.workflow.models import ApprovalInstance, InstanceStatus, RequisitionState
from core.accounts.models import User
from core.audit.models import AuditLog
from core.organizations.models import Organization

from .models import BrReqInfo, BrReqIssue, BrReturn
from .selectors_reverse import with_reversals

_OPEN = (RequisitionState.APPROVED, RequisitionState.PARTIALLY_ISSUED)
TABS = {
    # the phone app: still going on for the requester, and finished
    "active": Q(
        requisition__state__in=(
            RequisitionState.DRAFT,  # sent back: the person has to change it
            RequisitionState.PENDING_APPROVAL,
            RequisitionState.APPROVED,
            RequisitionState.PARTIALLY_ISSUED,
        )
    ),
    "finished": Q(requisition__state=RequisitionState.COMPLETED),
    "ready": Q(requisition__state__in=_OPEN, ready_at__isnull=False),  # waits for the code and the person
    "pending": Q(requisition__state=RequisitionState.PENDING_APPROVAL),
    "to_issue": Q(requisition__state__in=(RequisitionState.APPROVED, RequisitionState.PARTIALLY_ISSUED)),
    "done": Q(requisition__state=RequisitionState.COMPLETED),
    "issued": Q(requisition__state__in=(RequisitionState.PARTIALLY_ISSUED, RequisitionState.COMPLETED)),
    "closed": Q(
        requisition__state__in=(RequisitionState.REJECTED, RequisitionState.CANCELLED, RequisitionState.EXPIRED)
    ),
    "draft": Q(requisition__state=RequisitionState.DRAFT),
}


def requisitions(actor: User, organization: Organization) -> QuerySet[BrReqInfo]:
    """Core's scope, and the person a requisition was written for or who collects it (never a draft)."""
    seen = workflow_selectors.requisitions(actor, organization).values("pk")
    about_me = (Q(requester_employee__user=actor) | Q(collector__user=actor)) & ~Q(
        requisition__state=RequisitionState.DRAFT
    )
    return BrReqInfo.objects.filter(Q(requisition__in=seen) | about_me, organization=organization).select_related(
        "requisition", "office", "gang", "work_type", "collector", "requester_employee", "requisition__requester"
    )


def item_match(organization: Organization, text: str) -> Q:
    """Items by code or either name, or by a label: the phone's camera types a scanned barcode into the search box."""
    from apps.inventory import selectors as inventory_selectors

    labelled = inventory_selectors.identifiers(organization).filter(
        value=text, is_active=True, technology__in=("BARCODE", "QR"), target_type="ITEM"
    )
    return (
        Q(code__icontains=text)
        | Q(name_en__icontains=text)
        | Q(name_bn__icontains=text)
        | Q(pk__in=labelled.values("target_id"))
    )


def own(actor: User, organization: Organization) -> QuerySet[BrReqInfo]:
    """Written by the person, written for them, or to be collected by them."""
    return requisitions(actor, organization).filter(
        Q(requisition__requester=actor) | Q(requester_employee__user=actor) | Q(collector__user=actor)
    )


def counts(rows: QuerySet[BrReqInfo]) -> dict[str, int]:
    return rows.aggregate(**{name: Count("pk", filter=cond) for name, cond in TABS.items()})


def _who(info: BrReqInfo) -> dict[str, str]:
    person = info.requester_employee or info.requisition.employee
    return {
        "requester_bn": person.name_bn if person else info.requisition.requester.display_name,
        "requester_en": person.name_en if person else info.requisition.requester.display_name,
    }


def rows(page: list[BrReqInfo]) -> list[dict[str, Any]]:
    """The list rows with the first items and how far the handing out is, in two queries for the page."""
    prefetch_related_objects(page, "requisition__lines__item")
    handed: dict[Any, list[BrReqIssue]] = {}
    for made in BrReqIssue.objects.filter(
        requisition__in=[x.requisition_id for x in page], issue__reversed_at__isnull=True
    ):
        handed.setdefault(made.requisition_id, []).append(made)
    return [row(x, handed.get(x.requisition_id, [])) for x in page]


def _handing(info: BrReqInfo, issues: list[BrReqIssue]) -> str:
    """READY: something can be collected now. COLLECTED: something was handed out, and nothing lies ready."""
    if info.ready_at is not None and info.requisition.state in _OPEN:
        return "READY"
    return "COLLECTED" if issues else ""


def stock_levels(organization: Organization, office: Office, items: list[Any]) -> dict[Any, tuple[Decimal, str]]:
    """What a requisition could be served from now, and the word for it: IN, LOW (below the reorder level) or OUT."""
    from apps.inventory import selectors as inventory

    free: dict[Any, dict[Any, Decimal]] = {item: {} for item in items}
    assert office.warehouse_id is not None
    for balance in inventory.free_stock(organization, office.warehouse_id, items):
        pools = free[balance.item_id]
        pools[balance.pool_id] = pools.get(balance.pool_id, Decimal(0)) + balance.qty
    level_of = item_selectors.level_lookup(set(items))
    out = {}
    for item, pools in free.items():
        total = sum(pools.values(), Decimal(0))
        low = any(
            qty > 0 and (level := level_of(item, pool, office.pk)) is not None and qty < level
            for pool, qty in pools.items()
        )
        out[item] = (total, "OUT" if total <= 0 else "LOW" if low else "IN")
    return out


def row(info: BrReqInfo, issues: list[BrReqIssue] | None = None) -> dict[str, Any]:
    r = info.requisition
    if issues is None:
        issues = list(BrReqIssue.objects.filter(requisition=r, issue__reversed_at__isnull=True))
    lines = sorted(r.lines.all(), key=lambda x: x.line_no)
    return {
        "id": str(r.pk), "number": r.number, "state": r.state, "office": info.office.key, "via": info.via,
        "gang": info.gang.number if info.gang else "", "lines": len(lines), "submitted_at": r.submitted_at,
        "created_at": r.created_at, "priority": r.priority, "handing": _handing(info, issues),
        "items_bn": [x.item.name_bn or x.item.name_en for x in lines[:3]],
        "items_en": [x.item.name_en or x.item.name_bn for x in lines[:3]], **_who(info),
    }  # fmt: skip


def return_rows(
    organization: Organization, returns: QuerySet[BrReturn], actor: User | None = None
) -> list[dict[str, Any]]:
    """Unused items that come back: how far each paper is. One that was reversed stays in the list and says so.
    `mine`: the person who looks wrote it, so only they may correct or withdraw it."""
    found = list(
        returns.select_related("line__item__base_uom", "item__base_uom", "requisition", "issue__employee", "office")
        .order_by("created_at")
    )  # fmt: skip
    grades = {str(g.pk): g.code for g in StockGrade.objects.for_org(organization)}
    pools = {str(p.pk): p.code for p in StockPool.objects.for_org(organization)}
    return with_reversals(
        organization,
        "return",
        [
            {"id": str(x.pk), "stage": x.stage, "note": x.note, "office": x.office.key, "number": x.number,
             "line_no": x.line.line_no if x.line else None, "item_code": x.what.code, "item_name_bn": x.what.name_bn,
             "item_name_en": x.what.name_en, "uom": x.what.base_uom.code, "qty": x.qty,
             "pool": pools.get(x.parts[0]["pool"], "") if x.parts else "", "grade": grades.get(x.parts[0]["grade"], "") if x.parts else "",
             "reason": x.reason, "at": x.created_at, "mine": actor is not None and x.created_by_id == actor.pk}
            for x in found
        ],
    )  # fmt: skip


def detail(actor: User, organization: Organization, info: BrReqInfo) -> dict[str, Any]:
    from apps.inventory import selectors as inventory

    from . import services_code, services_limits, services_req
    from .selectors_status import status_line

    r = info.requisition
    lines = list(r.lines.select_related("item__base_uom").order_by("line_no"))
    free: dict[Any, Any] = {x.item_id: Decimal(0) for x in lines}
    for balance in inventory.free_stock(organization, r.warehouse_id, list(free)):
        free[balance.item_id] += balance.qty
    held: dict[Any, Any] = {}  # what the approval keeps for this requisition is not free, but it is here for it
    for hold in StockReservation.objects.filter(
        organization=organization,
        state=ReservationState.ACTIVE,
        source_doc_type="workflow.requisition",
        source_doc_id=r.pk,
    ).values("item_id", "qty", "used"):
        held[hold["item_id"]] = held.get(hold["item_id"], Decimal(0)) + hold["qty"] - hold["used"]
    is_open = r.state in (
        RequisitionState.DRAFT, RequisitionState.PENDING_APPROVAL, RequisitionState.APPROVED, RequisitionState.PARTIALLY_ISSUED
    )  # fmt: skip

    lacking: dict[Any, Decimal] = {}  # per line: asked, and neither handed out nor in the store
    here = {item: qty + held.get(item, Decimal(0)) for item, qty in free.items()}
    for x in lines:  # two lines of one item share what there is
        wanted = max(x.base_qty - x.issued_base_qty, Decimal(0)) if is_open else Decimal(0)
        got = min(wanted, max(here[x.item_id], Decimal(0)))
        here[x.item_id] -= got
        lacking[x.pk] = wanted - got

    # how much the store holds is for those who work with it (docs/modules/br_mobile.md, rule 1)
    hands_out, approves = (
        org_selectors.office_qs(actor, organization, code).filter(pk=info.office_id).exists()
        for code in (services_req.ISSUE, services_req.APPROVE)
    )
    works = hands_out or approves
    see_qty = works or bool(setting("br.mobile.show_qty", info.office))
    pending = (
        ApprovalInstance.objects.for_org(organization)
        .filter(document_type="requisition", document_id=r.pk, status=InstanceStatus.PENDING)
        .first()
    )
    # while somebody still decides: where the person stands against their limit, per line
    undecided = r.state in (RequisitionState.DRAFT, RequisitionState.PENDING_APPROVAL)
    limits = services_limits.check_requisition(info) if undecided else {}
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    made = list(BrReqIssue.objects.filter(requisition=r).select_related("issue").order_by("created_at"))
    issues = [
        {
            "id": str(x.pk),
            "challan_no": x.challan_no,
            "ready_at": x.ready_at,
            "collected_at": x.collected_at,
            "reversed": x.issue.reversed_at is not None,
            "at": x.created_at,
        }
        for x in made
    ]
    issues = with_reversals(organization, "requisition_issue", issues)
    standing = [x for x in made if x.issue.reversed_at is None]
    levels = stock_levels(organization, info.office, list(free)) if undecided else {}
    trail = list(
        AuditLog.objects.for_org(organization)
        # core writes its own row for most steps under the same object: only BR's are the steps people know
        .filter(object_type__endswith="requisition", object_id=r.pk, action__startswith="br_store.req.").order_by(
            "at", "id"
        )
    )
    return {
        **row(info, standing),
        "status": status_line(info, trail, standing),
        # what lies ready for the code of the In-Charge
        "ready": {"at": info.ready_at, "quantities": info.ready_qty} if info.ready_at and r.state in _OPEN else None,
        "can_hand_out": hands_out, "in_charge": actor in services_code.in_charge(info.office),
        # the lines within the limit left the others behind: the other half, both ways
        "split": [
            {"id": str(x.requisition_id), "number": x.requisition.number, "state": x.requisition.state}
            for x in BrReqInfo.objects.filter(Q(pk=info.split_from_id) | Q(split_from=info)).select_related("requisition")
        ],
        "office_name_bn": info.office.name_bn, "office_name_en": info.office.name_en, "office_phone": info.office.phone,
        "version": r.version, "purpose": r.purpose, "decision_comment": r.decision_comment, "required_by": r.required_by,
        "collector": {"id": str(info.collector_id), "name_bn": info.collector.name_bn, "name_en": info.collector.name_en} if info.collector else None,
        "work": {"work_type": str(info.work_type_id) if info.work_type_id else None, "work_type_en": info.work_type.name_en if info.work_type else "", "work_type_bn": info.work_type.name_bn if info.work_type else "", "line_side": info.line_side, "km_from": info.km_from, "km_to": info.km_to, "description": info.work_desc_bn},
        "lines": [
            {
                "line_no": x.line_no, "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en,
                "uom": x.item.base_uom.code, "asked": x.base_qty, "approved": x.approved_base_qty, "issued": x.issued_base_qty,
                "returned": services_req.returned_qty(x), "can_return": services_req.can_return(x), "ft_in": x.item.base_uom.code in ft_in,
                "free": free[x.item_id] if see_qty else None, "level": levels[x.item_id][1] if undecided else "",
                # said only with the quantity: asking with different numbers would tell how much there is
                "short": see_qty and lacking[x.pk] > 0, "short_qty": lacking[x.pk] if see_qty else None,
                "entitlement": x.entitlement, "limit": limits[x.line_no].shown() if x.line_no in limits else None,
            }
            for x in lines
        ],
        "issues": issues,
        # the writer may change or withdraw it; who only follows or collects may not
        "is_writer": r.requester_id == actor.pk,
        "can_approve": bool(pending and workflow_selectors.waits_for(actor, organization, r.pk)),
        "waiting_on": [str(u) for u in pending.waiting_on] if pending else [],
        "returns": return_rows(organization, BrReturn.objects.filter(requisition=r, line__isnull=False), actor),
        "timeline": [{"at": x.at, "action": x.action.rsplit(".", 1)[-1], "actor": str(x.actor_id) if x.actor_id else None} for x in trail],
    }  # fmt: skip
