# ruff: noqa: E501
"""br_store: read-only queries of the requisition screens (4.5). Visibility is core's (`workflow.selectors.requisitions`:
own, waiting for me, the store's for those who issue); the office is checked again by the caller."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db.models import Count, Q, QuerySet

from apps.workflow import selectors as workflow_selectors
from apps.workflow.models import ApprovalInstance, InstanceStatus, RequisitionState
from core.accounts.models import User
from core.audit.models import AuditLog
from core.organizations.models import Organization

from .models import BrReqInfo, BrReqIssue, BrReturn

TABS = {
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
    seen = workflow_selectors.requisitions(actor, organization).values("pk")
    return BrReqInfo.objects.filter(organization=organization, requisition__in=seen).select_related(
        "requisition", "office", "gang", "work_type", "collector", "requester_employee", "requisition__requester"
    )


def counts(rows: QuerySet[BrReqInfo]) -> dict[str, int]:
    return rows.aggregate(**{name: Count("pk", filter=cond) for name, cond in TABS.items()})


def _who(info: BrReqInfo) -> dict[str, str]:
    person = info.requester_employee or info.requisition.employee
    return {
        "requester_bn": person.name_bn if person else info.requisition.requester.display_name,
        "requester_en": person.name_en if person else info.requisition.requester.display_name,
    }


def row(info: BrReqInfo) -> dict[str, Any]:
    r = info.requisition
    return {
        "id": str(r.pk), "number": r.number, "state": r.state, "office": info.office.key, "via": info.via,
        "gang": info.gang.number if info.gang else "", "lines": r.lines.count(), "submitted_at": r.submitted_at,
        "created_at": r.created_at, "priority": r.priority, **_who(info),
    }  # fmt: skip


def detail(actor: User, organization: Organization, info: BrReqInfo) -> dict[str, Any]:
    from apps.inventory import selectors as inventory

    from . import services_req

    r = info.requisition
    lines = list(r.lines.select_related("item__base_uom").order_by("line_no"))
    free: dict[Any, Any] = {x.item_id: Decimal(0) for x in lines}
    for balance in inventory.free_stock(organization, r.warehouse_id, list(free)):
        free[balance.item_id] += balance.qty
    pending = (
        ApprovalInstance.objects.for_org(organization)
        .filter(document_type="requisition", document_id=r.pk, status=InstanceStatus.PENDING)
        .first()
    )
    issues = [
        {
            "id": str(x.pk),
            "challan_no": x.challan_no,
            "ready_at": x.ready_at,
            "collected_at": x.collected_at,
            "reversed": x.issue.reversed_at is not None,
            "at": x.created_at,
        }
        for x in BrReqIssue.objects.filter(requisition=r).select_related("issue").order_by("created_at")
    ]
    trail = (
        AuditLog.objects.for_org(organization)
        # core writes its own row for most steps under the same object: only BR's are the steps people know
        .filter(object_type__endswith="requisition", object_id=r.pk, action__startswith="br_store.req.").order_by("at")
    )
    return {
        **row(info),
        "version": r.version, "purpose": r.purpose, "decision_comment": r.decision_comment, "required_by": r.required_by,
        "collector": {"id": str(info.collector_id), "name_bn": info.collector.name_bn, "name_en": info.collector.name_en} if info.collector else None,
        "work": {"work_type": str(info.work_type_id) if info.work_type_id else None, "work_type_en": info.work_type.name_en if info.work_type else "", "work_type_bn": info.work_type.name_bn if info.work_type else "", "line_side": info.line_side, "km_from": info.km_from, "km_to": info.km_to, "description": info.work_desc_bn},
        "lines": [
            {
                "line_no": x.line_no, "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn, "item_name_en": x.item.name_en,
                "uom": x.item.base_uom.code, "asked": x.base_qty, "approved": x.approved_base_qty, "issued": x.issued_base_qty,
                "returned": services_req.returned_qty(x), "free": free[x.item_id], "short": free[x.item_id] < (x.approved_base_qty if r.state != RequisitionState.DRAFT else x.base_qty) - x.issued_base_qty,
                "entitlement": x.entitlement,
            }
            for x in lines
        ],
        "issues": issues,
        "can_approve": bool(pending and workflow_selectors.waits_for(actor, organization, r.pk)),
        "waiting_on": [str(u) for u in pending.waiting_on] if pending else [],
        "returns": [{"line_no": x.line.line_no, "qty": x.qty, "grade": x.grade.code, "reason": x.reason, "at": x.created_at} for x in BrReturn.objects.filter(requisition=r, line__isnull=False).select_related("line", "grade").order_by("created_at")],
        "timeline": [{"at": x.at, "action": x.action.rsplit(".", 1)[-1], "actor": str(x.actor_id) if x.actor_id else None} for x in trail],
    }  # fmt: skip
