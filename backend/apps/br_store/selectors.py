# ruff: noqa: E501
"""br_store: read-only queries for the store settings screen. Office scope comes from br_org.selectors."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any, cast

from django.db.models import Q, QuerySet

from apps.br_org.models import Office
from apps.inventory.models import StockPool
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors
from core.settings_registry.models import SettingChange, SettingValue
from core.settings_registry.registry import Level

from . import policy
from .models import BrIssueInfo, BrReturn, IssueLimit, IssueStage, WorkType
from .settings_defs import TXN_TYPES


def stores(offices: QuerySet[Office]) -> list[Office]:
    """The store offices (SSAE/WAY) of a scope, in key order."""
    return list(offices.filter(warehouse__isnull=False).exclude(status="CLOSED").order_by("key"))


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
    """The stores that differ from the general rule, with the reason of their last change."""
    keys = {f"br.enforce.incharge_{txn}": txn for txn in TXN_TYPES}
    keys["br.enforce.inspection_transfer"] = policy.INSPECTION_TXN
    stores_by_warehouse = {o.warehouse_id: o for o in offices}
    rows = SettingValue.objects.filter(
        organization=organization, level=Level.WAREHOUSE.value, key__in=list(keys),
        warehouse_id__in=[w for w in stores_by_warehouse if w is not None],
    )  # fmt: skip
    reasons: dict[Any, str] = {}
    for change in SettingChange.objects.filter(
        organization=organization, key__in=list(keys), warehouse_id__isnull=False
    ).order_by("created_at", "id"):
        reasons[(change.key, change.warehouse_id)] = change.reason
    out = [
        {
            "office": stores_by_warehouse[r.warehouse_id].key, "txn_type": keys[r.key],
            "incharge_required": None if keys[r.key] == policy.INSPECTION_TXN else r.value,
            "inspection_required": r.value if keys[r.key] == policy.INSPECTION_TXN else None,
            "reason": reasons.get((r.key, r.warehouse_id), ""),
        }
        for r in rows
    ]  # fmt: skip
    return sorted(out, key=lambda x: (str(x["office"]), str(x["txn_type"])))


def chains(organization: Organization) -> list[dict[str, Any]]:
    names = {
        "opening": ("Opening stock", "প্রারম্ভিক মজুদ"), "damage": ("Damage write-off", "ক্ষতিগ্রস্ত মাল বাদ"),
        "stock_in": ("Stock in", "স্টক ইন"), "pool_move": ("Category move", "ক্যাটাগরি স্থানান্তর"),
        "reversal": ("Reversal", "রিভার্সাল"), "audit_adj": ("Audit adjustment", "মজুদ যাচাই সমন্বয়"), "over_limit": ("Over-limit issue", "ঊর্ধ্ব সীমার ইস্যু"),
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


OPEN_STAGES = ("WAITING_INCHARGE", "WAITING_TIER", "READY")


def month_used(
    organization: Organization, office: Office, row: Any, day: Any = None, exclude_document: Any = None
) -> Any:
    """What this store has issued this calendar month under the limit `row` (item or pool) (D-BR-048 (7)): posted
    direct outs, posted issues against requisitions, and the quantity of documents still open (waiting for approval or
    ready to post), apart from `exclude_document`. Transfers out are not counted. Open documents add quantity only:
    a value is known when the lines are posted."""
    from datetime import datetime

    from django.db.models import Sum
    from django.utils import timezone

    from apps.inventory.models import InventoryMovement, StockDocumentLine
    from apps.workflow.models import RequisitionIssue

    today = day or timezone.localdate()
    start = timezone.make_aware(datetime(today.year, today.month, 1))
    lines = StockDocumentLine.objects.filter(
        organization=organization, document__br_issue__office=office, document__state="POSTED",
        document__transaction__posted_at__gte=start, document__transaction__reversed_by__isnull=True,
    )  # fmt: skip
    moves = InventoryMovement.objects.filter(
        organization=organization, txn__document__br_issue__office=office, posted_at__gte=start,
        txn__reversed_by__isnull=True,
    )  # fmt: skip
    open_lines = StockDocumentLine.objects.filter(
        organization=organization, document__br_issue__office=office,
        document__br_issue__stage__in=OPEN_STAGES, document__created_at__gte=start,
    )  # fmt: skip
    if exclude_document is not None:
        open_lines = open_lines.exclude(document_id=exclude_document)
    req_txns = RequisitionIssue.objects.filter(
        organization=organization, requisition__br_req__office=office, reversed_at__isnull=True
    ).values("transaction_id")
    req_moves = InventoryMovement.objects.filter(
        organization=organization, txn_id__in=req_txns, posted_at__gte=start, qty_delta__lt=0
    )
    key = {"item_id": row.item_id} if row.item_id else {"pool_id": row.pool_id}
    lines, open_lines = lines.filter(**key), open_lines.filter(**key)
    moves, req_moves = moves.filter(**key), req_moves.filter(**key)
    qty = (lines.aggregate(t=Sum("qty"))["t"] or 0) + (open_lines.aggregate(t=Sum("qty"))["t"] or 0)
    qty += -(req_moves.aggregate(t=Sum("qty_delta"))["t"] or 0)
    value = -(moves.aggregate(t=Sum("value_delta"))["t"] or 0) - (req_moves.aggregate(t=Sum("value_delta"))["t"] or 0)
    return policy.Used(Decimal(qty), Decimal(value))


# ---------------------------------------------------------------- direct out (4.2)
def direct_outs(
    organization: Organization, offices: QuerySet[Office], stages: list[str] | None = None
) -> QuerySet[Any]:
    """The direct outs of the stores in reach, newest first."""
    from .models import BrIssueInfo

    rows = (
        BrIssueInfo.objects.filter(organization=organization, office__in=offices)
        .select_related("document", "office", "employee", "work_type", "split_parent")
        .prefetch_related("document__lines__item", "document__lines__uom")
    )
    return rows.filter(stage__in=stages) if stages else rows


def direct_out_row(info: Any) -> dict[str, Any]:
    employee = info.employee
    return {
        "id": str(info.document_id), "stage": info.stage, "office": info.office.key, "challan_no": info.challan_no,
        "receiver_kind": info.receiver_kind, "receiver_name_bn": employee.name_bn if employee else "",
        "receiver_name_en": employee.name_en if employee else "", "work_type": info.work_type.code,
        "split_parent": str(info.split_parent.document_id) if info.split_parent_id else None,
        "created_at": info.created_at, "note": info.note,
        "items": [
            {"code": x.item.code, "name_bn": x.item.name_bn, "name_en": x.item.name_en, "qty": x.qty, "uom": x.uom.code}
            for x in info.document.lines.all()
        ],
    }  # fmt: skip


def direct_out_detail(organization: Organization, info: Any) -> dict[str, Any]:
    """One document with its lines, the limit check of each item, its children and its timeline."""
    from core.audit.models import AuditLog

    from . import services_out
    from .selectors_req import return_rows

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
            {"item": str(c["item"].pk), "pool": c["pool"].code, "qty": c["qty"], "status": c["status"], "factor": c["factor"], "tier_resolvers": c["tier_resolvers"], "reason": c["reason"]}
            for c in services_out.line_checks(organization, info.office, document)
        ]  # fmt: skip
    trail = (
        AuditLog.objects.for_org(organization)
        .filter(object_type__endswith="stockdocument", object_id=document.pk, action__startswith="br_store.direct_out.")
        .order_by("at", "id")
    )
    return {
        **direct_out_row(info),
        "request_via": info.request_via, "employee": str(info.employee_id) if info.employee_id else None,
        "gang": str(info.gang_id) if info.gang_id else None, "line_side": info.line_side,
        "km_from": info.km_from, "km_to": info.km_to, "work_desc_bn": info.work_desc_bn,
        "expects_recovery": info.expects_recovery, "expected_recovery_qty": info.expected_recovery_qty,
        "note": info.note, "version": document.version, "number": document.number, "lines": lines, "checks": checks,
        "children": [str(x.document_id) for x in info.children.all()],
        "recovery": recovery_dict(info), "returns": return_rows(organization, BrReturn.objects.filter(issue=info)),
        "timeline": [{"at": x.at, "action": x.action.removeprefix("br_store.direct_out."), "actor": str(x.actor_id) if x.actor_id else None} for x in trail],
    }  # fmt: skip


# ---------------------------------------------------------------- lookups for the direct out wizard (4.3)
def receiver_lookup(organization: Organization, office: Office) -> dict[str, Any]:
    """Who can receive at this store: its gangs with their members, and the other people of the store."""
    from apps.br_org.models import Employee, Gang

    people = Employee.objects.filter(organization=organization, office=office, is_active=True).select_related(
        "gang", "designation"
    )

    def row(e: Any) -> dict[str, Any]:
        return {
            "id": str(e.pk), "name_bn": e.name_bn, "name_en": e.name_en, "mobile": e.mobile or "",
            "designation_bn": e.designation.name_bn, "designation_en": e.designation.name_en,
        }  # fmt: skip

    gangs = (
        Gang.objects.filter(organization=organization, office=office, is_active=True)
        .select_related("section")
        .order_by("number")
    )
    return {
        "gangs": [
            {
                "id": str(g.pk),
                "number": g.number,
                "section_bn": g.section.name_bn,
                "section_en": g.section.name_en,
                "km_from": g.km_from,
                "km_to": g.km_to,
                "members": [row(e) for e in people.filter(gang=g).order_by("name_en")],
            }
            for g in gangs
        ],
        "employees": [row(e) for e in people.order_by("name_en")],
    }


def stock_lookup(organization: Organization, office: Office, q: str = "", limit: int = 20) -> list[dict[str, Any]]:
    """Items this store may issue, with what can be issued now per category and grade (on hand less held), and the
    item's limit with what the month has used. Searches code and both names. Only items with stock are listed."""
    from django.db.models import F

    from apps.br_items.models import ItemOfficeSetting
    from apps.inventory.models import InventoryBalance
    from apps.masterdata import selectors as masterdata_selectors
    from apps.masterdata.models import Item

    free = (
        InventoryBalance.objects.filter(
            organization=organization, warehouse_id=cast(Any, office.warehouse_id), status__code="AVAILABLE", lot__isnull=True,
            unit__isnull=True, on_hand__gt=F("reserved"),
        ).select_related("pool", "grade").order_by("pool__code", "grade__code")
    )  # fmt: skip
    text = q.strip()
    items = Item.objects.filter(organization=organization, pk__in=free.values("item_id")).select_related("base_uom")
    items = items.exclude(pk__in=ItemOfficeSetting.objects.filter(office=office, is_enabled=False).values("item_id"))
    if text:
        from .selectors_req import item_match

        items = items.filter(item_match(organization, text))
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    out = []
    for item in items.order_by("name_en")[:limit]:
        places: dict[tuple[str, str], Any] = {}
        pool_ids: dict[str, Any] = {}
        unpriced: set[tuple[str, str]] = set()  # stock with no cost: a value limit cannot be checked (D-BR-078)
        for b in free.filter(item=item):
            key = (b.pool.code, b.grade.code)
            places[key] = places.get(key, 0) + (b.on_hand - b.reserved)
            pool_ids[b.pool.code] = b.pool_id
            if b.value <= 0:
                unpriced.add(key)
        limits = []
        for pool_code, pool_id in pool_ids.items():
            row = policy.limit_row(office, item.pk, pool_id)
            if row is not None:
                used = month_used(organization, office, row)
                limits.append(
                    {
                        "pool": pool_code,
                        "per_issue_qty": row.per_issue_qty,
                        "per_month_qty": row.per_month_qty,
                        "used_qty": used.qty,
                        "cost_unknown_grades": (
                            sorted(g for p, g in unpriced if p == pool_code)
                            if row.per_issue_value is not None or row.per_month_value is not None
                            else []
                        ),
                    }
                )
        out.append({
            "id": str(item.pk), "code": item.code, "name_bn": item.name_bn, "name_en": item.name_en,
            "uom": item.base_uom.code, "ft_in": item.base_uom.code in ft_in,
            "stock": [{"pool": p, "grade": g, "available": qty} for (p, g), qty in places.items()],
            "limits": limits,
        })  # fmt: skip
    return out


# ---------------------------------------------------------------- stock in (4.4)
def recovery_dict(info: Any) -> dict[str, Any] | None:
    from . import services_in

    return services_in.recovery_state(info)


def receipts(organization: Organization, offices: QuerySet[Office], stage: str | None = None) -> QuerySet[Any]:
    from .models import BrReceiptInfo

    rows = BrReceiptInfo.objects.filter(organization=organization, office__in=offices).select_related(
        "document", "office", "source_batch", "issue"
    )
    return rows.filter(stage=stage) if stage else rows


def receipt_row(info: Any) -> dict[str, Any]:
    return {
        "id": str(info.document_id), "stage": info.stage, "kind": info.kind, "office": info.office.key,
        "number": info.document.number, "received_on": info.received_on, "from_whom": info.from_whom,
        "voucher_no": info.voucher_no, "created_at": info.created_at, "note": info.note,
    }  # fmt: skip


def papers_of(organization: Organization, document_id: uuid.UUID) -> list[dict[str, Any]]:
    """The papers attached to a document, newest first. Core checks the right to open one (`download-url`)."""
    from core.files.models import Attachment

    rows = Attachment.objects.filter(organization=organization, owner_id=document_id, is_active=True).order_by("-id")
    return [{"id": str(a.pk), "name": a.original_name, "size": a.size} for a in rows]


def receipt_detail(organization: Organization, info: Any) -> dict[str, Any]:
    from core.audit.models import AuditLog

    from . import services_in

    lines = []
    total = Decimal(0)
    for x in info.document.lines.select_related("item", "pool", "grade", "uom").order_by("line_no"):
        value = (x.unit_cost or Decimal(0)) * x.qty
        total += value
        lines.append({
            "line_no": x.line_no, "item": str(x.item_id), "item_code": x.item.code, "item_name_bn": x.item.name_bn,
            "item_name_en": x.item.name_en, "pool": x.pool.code, "grade": x.grade.code, "qty": x.qty,
            "uom": x.uom.code, "rate": x.unit_cost, "value": value,
        })  # fmt: skip
    trail = (
        AuditLog.objects.for_org(organization)
        .filter(
            object_type__endswith="stockdocument", object_id=info.document_id, action__startswith="br_store.stock_in."
        )
        .order_by("at", "id")
    )
    return {
        **receipt_row(info),
        "pr_ref": info.pr_ref, "version": info.document.version,
        "source": {"id": str(info.source_batch_id), "kind": info.source_batch.kind, "title_bn": info.source_batch.title_bn, "reference_no": info.source_batch.reference_no} if info.source_batch_id else None,
        "issue": {"id": str(info.issue.document_id), "challan_no": info.issue.challan_no} if info.issue_id else None,
        "lines": lines, "total": total,
        "attachments": papers_of(organization, info.document_id),
        "papers_required": info.kind in services_in.PAPER_KINDS,
        "timeline": [{"at": x.at, "action": x.action.removeprefix("br_store.stock_in."), "actor": str(x.actor_id) if x.actor_id else None} for x in trail],
    }  # fmt: skip


def batch_dict(batch: Any) -> dict[str, Any]:
    return {
        "id": str(batch.pk), "kind": batch.kind, "title_bn": batch.title_bn, "reference_no": batch.reference_no,
        "date": batch.date, "is_active": batch.is_active,
    }  # fmt: skip


def source_batches(organization: Organization, office: Office) -> list[dict[str, Any]]:
    """Every source of one store, the finished ones last, with how many receipts name it."""
    from django.db.models import Count

    from .models import BrReceiptInfo, SourceBatch

    used = dict(
        BrReceiptInfo.objects.filter(organization=organization, office=office, source_batch__isnull=False)
        .values_list("source_batch")
        .annotate(n=Count("pk"))
    )
    rows = SourceBatch.objects.filter(organization=organization, office=office).order_by(
        "-is_active", "-date", "title_bn"
    )
    return [{**batch_dict(b), "receipts": used.get(b.pk, 0)} for b in rows]


def stock_in_lookup(organization: Organization, office: Office) -> dict[str, Any]:
    """What the receipt form offers for one store: its source batches and the issues still waiting for recovered
    material."""
    from core.settings_registry import selectors as settings_selectors

    from . import services_in
    from .models import BrIssueInfo, IssueStage, SourceBatch

    batches = SourceBatch.objects.filter(organization=organization, office=office, is_active=True).order_by(
        "-date", "title_bn"
    )[:100]
    issues = []
    for info in (
        BrIssueInfo.objects.filter(
            organization=organization,
            office=office,
            stage=IssueStage.POSTED,
            expects_recovery=True,
            recovery_closed_at__isnull=True,
        )
        .select_related("employee", "document")
        .order_by("-created_at")[:100]
    ):
        state = services_in.recovery_state(info)
        if state and state["due"]:
            issues.append(
                {
                    "id": str(info.document_id),
                    "challan_no": info.challan_no,
                    "receiver_name_bn": info.employee.name_bn if info.employee else "",
                    "receiver_name_en": info.employee.name_en if info.employee else "",
                    **state,
                }
            )
    return {
        "batches": [{"id": str(b.pk), "kind": b.kind, "title_bn": b.title_bn, "reference_no": b.reference_no, "date": b.date} for b in batches],
        "issues": issues,
        "rate_required": bool(settings_selectors.get("br.stock_in.rate_required", org=organization)),
    }  # fmt: skip


def receivable_items(organization: Organization, office: Office, q: str = "", limit: int = 20) -> list[dict[str, Any]]:
    """Items this store may receive (enabled for the office), found by code or either name. For the stock in form."""
    from apps.br_items.models import ItemOfficeSetting
    from apps.masterdata import selectors as masterdata_selectors
    from apps.masterdata.models import Item

    from .selectors_req import item_match

    items = Item.objects.filter(organization=organization, is_active=True).select_related("base_uom")
    items = items.exclude(pk__in=ItemOfficeSetting.objects.filter(office=office, is_enabled=False).values("item_id"))
    if text := q.strip():
        items = items.filter(item_match(organization, text))
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    return [
        {"id": str(i.pk), "code": i.code, "name_bn": i.name_bn, "name_en": i.name_en, "uom": i.base_uom.code, "ft_in": i.base_uom.code in ft_in}
        for i in items.order_by("name_en")[:limit]
    ]  # fmt: skip


def filter_direct_outs(
    rows: QuerySet[BrIssueInfo], *, q: str = "", day_from: str = "", day_to: str = ""
) -> QuerySet[BrIssueInfo]:
    """The list search: part of the challan or document number, the receiver's name or the work; and a date range
    (`YYYY-MM-DD`, on the day the document was written). A date that does not parse is ignored."""
    q = q.strip()
    if q:
        rows = rows.filter(
            Q(challan_no__icontains=q) | Q(document__number__icontains=q) | Q(employee__name_bn__icontains=q)
            | Q(employee__name_en__icontains=q) | Q(work_desc_bn__icontains=q)
        )  # fmt: skip
    for value, lookup in ((day_from, "created_at__date__gte"), (day_to, "created_at__date__lte")):
        try:
            rows = rows.filter(**{lookup: date.fromisoformat(value)}) if value else rows
        except ValueError:
            continue
    return rows


def standing(returns: Any) -> Any:
    """Of these returns, the ones that were not reversed."""
    return returns.filter(document__transaction__reversed_by__isnull=True)
