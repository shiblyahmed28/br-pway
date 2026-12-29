# ruff: noqa: E501
"""br_purchase: what a store should ask for (13.8). Items below their reorder level with stock, level, monthly use, what is
asked already and a suggestion: three months of use, plus the level, less the stock, less what is asked already."""

from __future__ import annotations

import uuid
from datetime import timedelta
from decimal import ROUND_CEILING, Decimal
from typing import Any

from django.db.models import F, Q, QuerySet, Sum
from django.utils import timezone

from apps.br_items import selectors as item_selectors
from apps.br_items.models import ReorderLevel
from apps.br_org.models import Office
from apps.inventory.models import InventoryBalance, InventoryMovement
from apps.masterdata import selectors as masterdata_selectors
from apps.masterdata.models import Item, Tracking
from core.organizations.models import Organization

from .models import OPEN_FOR_SUPPLY, PrLine, PrStatus

MONTHS, DAYS = 3, 90
ZERO = Decimal(0)
UNUSABLE = "US"  # U/S material is on hand, but nobody can work with it
Key = tuple[uuid.UUID, uuid.UUID]  # item, category


def _sums(rows: QuerySet[Any], what: Any) -> dict[Key, Decimal]:
    grouped = rows.order_by().values("item_id", "pool_id").annotate(total=Sum(what))
    return {(x["item_id"], x["pool_id"]): x["total"] or ZERO for x in grouped}


def _used(organization: Organization, office: Office) -> dict[Key, Decimal]:
    """What left the store for work in the last three months, less what came back unused. Transfers are not use."""
    moved = _sums(
        InventoryMovement.objects.filter(
            organization=organization, warehouse=office.warehouse, txn__reversed_by__isnull=True,
            txn__txn_type__in=("ISSUE", "RETURN"), counts_on__gt=timezone.localdate() - timedelta(days=DAYS),
        ),
        "qty_delta",
    )  # fmt: skip
    return {k: max(-q, ZERO) for k, q in moved.items()}


def _asked(organization: Organization, office: Office) -> dict[Key, Decimal]:
    """What waits for an answer or for supply. A draft asks nobody yet."""
    lines = PrLine.objects.filter(organization=organization, pr__office=office)
    out = _sums(lines.filter(pr__status=PrStatus.IN_APPROVAL, approved_qty__isnull=True), "qty")
    for rows, what in (
        (lines.filter(pr__status=PrStatus.IN_APPROVAL, approved_qty__isnull=False), F("approved_qty")),
        (
            lines.filter(pr__status__in=OPEN_FOR_SUPPLY, approved_qty__gt=F("qty_received")),
            F("approved_qty") - F("qty_received"),
        ),
    ):
        for key, qty in _sums(rows, what).items():
            out[key] = out.get(key, ZERO) + qty
    return out


def _last_rates(organization: Organization, items: set[uuid.UUID]) -> dict[uuid.UUID, Decimal]:
    """The rate of the last receipt that had one, in any store. No receipt with a rate: no rate is offered."""
    rows = (
        InventoryMovement.objects.filter(
            organization=organization, item_id__in=items, txn__txn_type="RECEIPT", unit_cost__gt=0, qty_delta__gt=0,
            txn__reversed_by__isnull=True,
        )
        .exclude(grade__code__in=("SH", UNUSABLE))
        .order_by("item_id", "-counts_on", "-posted_at")
        .distinct("item_id")
        .values_list("item_id", "unit_cost")
    )  # fmt: skip
    return {item: rate.quantize(Decimal("0.01")) for item, rate in rows if rate}


def low_items(organization: Organization, office: Office) -> list[dict[str, Any]]:
    """The items of this store below their reorder level, the emptiest first."""
    balances = InventoryBalance.objects.filter(organization=organization, warehouse=office.warehouse)
    stock = _sums(balances.filter(status__code="AVAILABLE").exclude(grade__code=UNUSABLE), F("on_hand") - F("reserved"))
    known: set[Key] = set(balances.values_list("item_id", "pool_id"))  # it has held them once
    levels = ReorderLevel.objects.filter(item__organization=organization, item__is_active=True)
    known |= set(levels.filter(office=office).values_list("item_id", "pool_id"))
    level_of = item_selectors.level_lookup({item for item, _ in known})
    low: dict[Key, Decimal] = {}
    for item, pool in known:
        level = level_of(item, pool, office.pk)
        if level is not None and stock.get((item, pool), ZERO) < level:
            low[item, pool] = level
    if not low:
        return []
    ids = {item for item, _ in low}
    items = {
        x.pk: x
        for x in Item.objects.filter(Q(pk__in=ids), is_active=True, tracking_mode=Tracking.BULK).select_related(
            "base_uom"
        )
    }
    pools = dict(ReorderLevel.objects.filter(item_id__in=ids).values_list("pool_id", "pool__code"))
    ft_in = set(masterdata_selectors.ft_in_unit_codes(organization))
    used, asked, rates = _used(organization, office), _asked(organization, office), _last_rates(organization, ids)
    out = []
    for key, level in low.items():
        article = items.get(key[0])
        if article is None:
            continue
        have, use, waits = stock.get(key, ZERO), used.get(key, ZERO), asked.get(key, ZERO)
        wanted = max((use + level - have - waits).to_integral_value(ROUND_CEILING), ZERO)
        out.append({
            "item": str(article.pk), "item_code": article.code, "item_name_bn": article.name_bn, "item_name_en": article.name_en,
            "uom": article.base_uom.code, "ft_in": article.base_uom.code in ft_in, "pool": pools[key[1]],
            "stock": have, "reorder_level": level, "monthly_use": (use / MONTHS).quantize(Decimal("0.1")),
            "asked": waits, "suggested": wanted, "last_rate": rates.get(article.pk),
        })  # fmt: skip
    return sorted(out, key=lambda x: (x["stock"] / x["reorder_level"], x["item_code"]))
