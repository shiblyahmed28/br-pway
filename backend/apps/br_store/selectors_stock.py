# ruff: noqa: E501
"""br_store: the current-stock view (4.8). Free stock, reserved and the other four states per store, item, category and
condition, with the sanction scale, the reorder level and the value. Scope: only stores the caller reaches with
`br.stock.view`; an office key outside that reach just adds nothing to the result."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from django.db.models import DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce

from apps.br_items import selectors as item_selectors
from apps.br_items.models import BrItemProfile
from apps.br_org import selectors as org_selectors
from apps.inventory.models import InventoryBalance, StockState
from apps.masterdata.models import Item
from core.accounts.models import User
from core.organizations.models import Organization

PERMISSION = "br.stock.view"
ZERO = Decimal("0")
STATES = (
    ("unrestricted", StockState.UNRESTRICTED),
    ("quality", StockState.QUALITY_INSPECTION),
    ("blocked", StockState.BLOCKED),
    ("returns", StockState.RETURNS),
    ("in_transfer", StockState.IN_TRANSFER),
)
_DEC = DecimalField(max_digits=24, decimal_places=6)


@dataclass
class StockFilters:
    offices: list[str] = field(default_factory=list)
    pool: str = ""
    grade: str = ""
    gauge: str = ""
    below_reorder: bool = False
    out_of_stock: bool = False
    q: str = ""


def stores_in_reach(user: User, organization: Organization) -> Any:
    return org_selectors.office_qs(user, organization, PERMISSION).filter(warehouse__isnull=False)


def _total(state: str | None = None, field_name: str = "on_hand") -> Any:
    cond = Q(status__stock_state=state) if state else Q()
    return Coalesce(Sum(field_name, filter=cond), Value(ZERO), output_field=_DEC)


def grade_factor(organization: Organization, grade: Any, table: dict[str, Decimal] | None = None) -> Decimal:
    """The value factor of a grade: the master setting `br.value.grade_factor` rules, the grade's own `value_factor`
    is the fallback when the setting does not name the grade (D-BR-048 (16))."""
    rules = table if table is not None else grade_factor_table(organization)
    return rules.get(grade.code, grade.value_factor)


def grade_factor_table(organization: Organization) -> dict[str, Decimal]:
    import json

    from core.settings_registry import selectors as settings_selectors

    try:
        raw = json.loads(str(settings_selectors.get("br.value.grade_factor", org=organization)))
        return {str(k): Decimal(str(v)) for k, v in raw.items() if Decimal(str(v)) >= 0}
    except (ValueError, TypeError, ArithmeticError, AttributeError):
        return {}


def stock_view(user: User, organization: Organization, filters: StockFilters) -> list[dict[str, Any]]:
    """The rows, ordered by store, item code, category and condition."""
    offices = stores_in_reach(user, organization)
    if filters.offices:
        offices = offices.filter(key__in=filters.offices)
    by_warehouse = {o.warehouse_id: o for o in offices}
    rows = InventoryBalance.objects.filter(
        organization=organization, warehouse_id__in=list(by_warehouse), status__counts_as_stock=True
    )
    if filters.pool:
        rows = rows.filter(pool__code=filters.pool.upper())
    if filters.grade:
        rows = rows.filter(grade__code=filters.grade.upper())
    if filters.gauge:
        rows = rows.filter(item__br_profile__gauge=filters.gauge.upper())
    if filters.q.strip():
        term = filters.q.strip()
        rows = rows.filter(
            Q(item__code__icontains=term) | Q(item__name_en__icontains=term) | Q(item__name_bn__icontains=term)
        )
    grouped = (
        rows.values("warehouse_id", "item_id", "pool_id", "grade_id")
        .annotate(
            s_on_hand=_total(),
            s_reserved=_total(None, "reserved"),
            s_value=Coalesce(Sum("value"), Value(ZERO), output_field=_DEC),
            **{f"s_{name}": _total(state) for name, state in STATES},
        )
        .order_by("warehouse_id", "item__code", "pool__code", "grade__code")
    )
    items = {}
    pools = {}
    grades = {}
    data: list[dict[str, Any]] = [dict(x) for x in grouped]
    if not data:
        return []
    items = {i.pk: i for i in Item.objects.filter(pk__in={r["item_id"] for r in data}).select_related("base_uom")}
    from apps.inventory.models import StockGrade, StockPool

    pools = {p.pk: p for p in StockPool.objects.filter(pk__in={r["pool_id"] for r in data})}
    grades = {g.pk: g for g in StockGrade.objects.filter(pk__in={r["grade_id"] for r in data})}
    gauges = dict(BrItemProfile.objects.filter(item_id__in=list(items)).values_list("item_id", "gauge"))
    factors = grade_factor_table(organization)
    from core.settings_registry import selectors as settings_selectors

    warn_over = bool(settings_selectors.get("br.stock.over_sanction_warn", org=organization))
    scale_of = item_selectors.scale_lookup(set(items), {o.pk for o in by_warehouse.values()})
    level_of = item_selectors.level_lookup(set(items))
    out: list[dict[str, Any]] = []
    for r in data:
        office = by_warehouse[r["warehouse_id"]]
        item, pool, grade = items[r["item_id"]], pools[r["pool_id"]], grades[r["grade_id"]]
        free = r["s_unrestricted"] - r["s_reserved"]
        scale = scale_of(item.pk, office.pk)
        level = level_of(item.pk, pool.pk, office.pk)
        row = {
            "office": office.key, "office_name_bn": office.name_bn, "office_name_en": office.name_en,
            "item": str(item.pk), "item_code": item.code, "item_name_bn": item.name_bn, "item_name_en": item.name_en, "uom": item.base_uom.code,
            "pool": pool.code, "grade": grade.code, "gauge": gauges.get(item.pk, "NA"),
            "unrestricted": free, "reserved": r["s_reserved"], "quality": r["s_quality"], "blocked": r["s_blocked"], "returns": r["s_returns"],
            "in_transfer": r["s_in_transfer"], "on_hand": r["s_on_hand"],
            "sanction_scale": scale, "reorder_level": level,
            "value": (r["s_value"] * grade_factor(organization, grade, factors)).quantize(Decimal("0.01")),
            "below_reorder": level is not None and free < level, "out_of_stock": free <= 0,
            "over_sanction": warn_over and scale is not None and r["s_on_hand"] > scale,
        }  # fmt: skip
        out.append(row)
    if filters.below_reorder:
        out = [x for x in out if x["below_reorder"]]
    if filters.out_of_stock:
        out = [x for x in out if x["out_of_stock"]]
    return out


def totals(rows: list[dict[str, Any]]) -> dict[str, Decimal]:
    keys = ("unrestricted", "reserved", "quality", "blocked", "returns", "in_transfer", "on_hand", "value")
    return {k: sum((r[k] for r in rows), ZERO) for k in keys}


_ = (F, uuid)
