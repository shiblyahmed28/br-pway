# ruff: noqa: E501
"""br_store: read-only queries for the store settings screen. Office scope comes from br_org.selectors."""

from __future__ import annotations

from typing import Any

from django.db.models import QuerySet

from apps.br_org.models import Office
from apps.inventory.models import StockPool
from core.organizations.models import Organization
from core.settings_registry import selectors as settings_selectors

from . import policy
from .models import IssueLimit, OfficeEnforcement, WorkType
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
