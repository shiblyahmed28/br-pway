# ruff: noqa: E501
"""br_store: read-only queries for the store settings screen. Office scope comes from br_org.selectors."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from django.db.models import QuerySet

from apps.br_org.models import Office
from apps.inventory.models import StockPool
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import policy
from .models import IssueLimit, IssueStage, OfficeEnforcement, WorkType
from .settings_defs import TXN_TYPES


def stores(offices: QuerySet[Office]) -> list[Office]:
    """The store offices (SSAE/WAY) of a scope, in key order."""
    return list(offices.filter(warehouse__isnull=False).exclude(status="INACTIVE").order_by("key"))


def defaults(organization: Organization) -> dict[str, Any]:
    return {
        "incharge": {
            txn: {
                "on": bool(settings_selectors.get(f"br.enforce.incharge_{txn}", org=organization)),
                "name_en": names[0], "name_bn": names[1],
            }
            for txn, names in TXN_TYPES.items()
        },
        "inspection_transfer": bool(settings_selectors.get("br.enforce.inspection_transfer", org=organization)),
        "inspection_min_value": int(settings_selectors.get("br.inspection.min_value", org=organization)),
    }  # fmt: skip


def overrides(organization: Organization, offices: list[Office]) -> list[dict[str, Any]]:
    keys = {o.pk: o for o in offices}
    rows = OfficeEnforcement.objects.filter(organization=organization, office_id__in=list(keys)).order_by(
        "office__key", "txn_type"
    )
    return [
        {"office": keys[r.office_id].key, "txn_type": r.txn_type, "incharge_required": r.incharge_required,
         "inspection_required": r.inspection_required, "reason": r.reason}
        for r in rows
    ]  # fmt: skip


def chains(organization: Organization) -> list[dict[str, Any]]:
    names = {
        "opening": ("Opening stock", "প্রারম্ভিক মজুদ"), "damage": ("Damage write-off", "ক্ষতিগ্রস্ত মাল বাদ"),
        "audit_adj": ("Audit adjustment", "মজুদ যাচাই সমন্বয়"), "over_limit": ("Over-limit issue", "ঊর্ধ্ব সীমার ইস্যু"),
    }  # fmt: skip
    out = []
    for doc, (key, txn) in policy.CHAINS.items():
        raw = str(settings_selectors.get(key, org=organization))
        out.append(
            {"doc_type": doc, "name_en": names[doc][0], "name_bn": names[doc][1], "setting": key,
             "chain": [c for c in raw.split(",") if c], "incharge_txn": txn}
        )  # fmt: skip
    return out


def limit_rows(organization: Organization, office: Office) -> list[dict[str, Any]]:
    rows = (
        IssueLimit.objects.filter(organization=organization, office=office, is_active=True)
        .select_related("item", "pool")
        .order_by("pool__code", "item__code")
    )
    return [
        {
            "id": r.pk, "item": r.item_id, "item_code": r.item.code if r.item else "",
            "item_name_bn": r.item.name_bn if r.item else "", "pool": r.pool_id, "pool_code": r.pool.code if r.pool else "",
            "per_issue_qty": None if r.per_issue_qty is None else str(r.per_issue_qty),
            "per_issue_value": None if r.per_issue_value is None else str(r.per_issue_value),
            "per_month_qty": None if r.per_month_qty is None else str(r.per_month_qty),
            "per_month_value": None if r.per_month_value is None else str(r.per_month_value),
            "tiers": r.tiers,
        }
        for r in rows
    ]  # fmt: skip


def work_types(organization: Organization) -> list[dict[str, Any]]:
    return [
        {"id": w.pk, "code": w.code, "name_bn": w.name_bn, "name_en": w.name_en, "sort": w.sort, "is_active": w.is_active}
        for w in WorkType.objects.filter(organization=organization).order_by("sort", "code")
    ]  # fmt: skip


def pools(organization: Organization) -> list[dict[str, Any]]:
    return [
        {"id": p.pk, "code": p.code, "name_bn": p.name_bn, "name_en": p.name_en}
        for p in StockPool.objects.for_org(organization).filter(is_active=True).order_by("sort", "code")
    ]


def overview(organization: Organization, offices: QuerySet[Office]) -> dict[str, Any]:
    """Everything the settings screen shows except one office's limits."""
    store_list = stores(offices)
    return {
        "enforcement": {"defaults": defaults(organization), "overrides": overrides(organization, store_list)},
        "approver_subdiv": str(settings_selectors.get("br.approver.subdiv", org=organization)),
        "chains": chains(organization),
        "work_types": work_types(organization),
        "pools": pools(organization),
        "offices": [{"key": o.key, "name_bn": o.name_bn, "name_en": o.name_en} for o in store_list],
    }


def month_used(organization: Organization, office: Office, row: Any, day: Any = None) -> Any:
    """What this store has already issued this calendar month under the limit `row` (item or pool): the quantity and the
    value of its posted direct outs. Posted lines only; a draft holds stock but has issued nothing."""
    from datetime import datetime

    from django.db.models import Sum
    from django.utils import timezone

    from apps.inventory.models import InventoryMovement, StockDocumentLine

    today = day or timezone.localdate()
    start = timezone.make_aware(datetime(today.year, today.month, 1))
    lines = StockDocumentLine.objects.filter(
        organization=organization, document__br_issue__office=office, document__state="POSTED",
        document__transaction__posted_at__gte=start,
    )  # fmt: skip
    moves = InventoryMovement.objects.filter(
        organization=organization, txn__document__br_issue__office=office, posted_at__gte=start
    )
    if row.item_id:
        lines, moves = lines.filter(item_id=row.item_id), moves.filter(item_id=row.item_id)
    else:
        lines, moves = lines.filter(pool_id=row.pool_id), moves.filter(pool_id=row.pool_id)
    qty = lines.aggregate(t=Sum("qty"))["t"] or 0
    value = -(moves.aggregate(t=Sum("value_delta"))["t"] or 0)
    return policy.Used(Decimal(qty), Decimal(value))


# ---------------------------------------------------------------- direct out (4.2)
def direct_outs(organization: Organization, offices: QuerySet[Office], stage: str | None = None) -> QuerySet[Any]:
    """The direct outs of the stores in reach, newest first."""
    from .models import BrIssueInfo

    rows = BrIssueInfo.objects.filter(organization=organization, office__in=offices).select_related(
        "document", "office", "employee", "work_type"
    )
    return rows.filter(stage=stage) if stage else rows


def direct_out_row(info: Any) -> dict[str, Any]:
    employee = info.employee
    return {
        "id": str(info.document_id), "stage": info.stage, "office": info.office.key, "challan_no": info.challan_no,
        "receiver_kind": info.receiver_kind, "receiver_name_bn": employee.name_bn if employee else "",
        "receiver_name_en": employee.name_en if employee else "", "work_type": info.work_type.code,
        "split_parent": str(info.split_parent.document_id) if info.split_parent_id else None,
        "created_at": info.created_at,
    }  # fmt: skip


def direct_out_detail(organization: Organization, info: Any) -> dict[str, Any]:
    """One document with its lines, the limit check of each item, its children and its timeline."""
    from core.audit.models import AuditLog

    from . import services_out

    document = info.document
    lines = [
        {
            "line_no": x.line_no, "item": str(x.item_id), "item_code": x.item.code, "item_name_en": x.item.name_en, "item_name_bn": x.item.name_bn,
            "pool": x.pool.code, "grade": x.grade.code, "location": x.location.code if x.location_id else "",
            "qty": x.qty, "uom": x.uom.code,
        }
        for x in document.lines.select_related("item", "pool", "grade", "location", "uom").order_by("line_no")
    ]  # fmt: skip
    checks = []
    if info.stage in (IssueStage.DRAFT, IssueStage.WAITING_INCHARGE, IssueStage.WAITING_TIER, IssueStage.READY):
        checks = [
            {"item": str(c["item"].pk), "pool": c["pool"].code, "qty": c["qty"], "status": c["status"], "factor": c["factor"], "tier_resolvers": c["tier_resolvers"]}
            for c in services_out.line_checks(organization, info.office, document)
        ]  # fmt: skip
    trail = (
        AuditLog.objects.for_org(organization)
        .filter(object_type__endswith="stockdocument", object_id=document.pk, action__startswith="br_store.direct_out.")
        .order_by("at")
    )
    return {
        **direct_out_row(info),
        "request_via": info.request_via, "employee": str(info.employee_id) if info.employee_id else None,
        "gang": str(info.gang_id) if info.gang_id else None, "line_side": info.line_side,
        "km_from": info.km_from, "km_to": info.km_to, "work_desc_bn": info.work_desc_bn,
        "expects_recovery": info.expects_recovery, "expected_recovery_qty": info.expected_recovery_qty,
        "note": info.note, "version": document.version, "number": document.number, "lines": lines, "checks": checks,
        "children": [str(x.document_id) for x in info.children.all()],
        "timeline": [{"at": x.at, "action": x.action.removeprefix("br_store.direct_out."), "actor": str(x.actor_id) if x.actor_id else None} for x in trail],
    }  # fmt: skip
